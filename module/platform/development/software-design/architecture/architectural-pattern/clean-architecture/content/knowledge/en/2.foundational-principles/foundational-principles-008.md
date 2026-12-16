# Avoiding Speculative Abstraction and Creating Only Boundaries with Practical Value

## 1. The Problem: Must Good Architecture Have Many Layers and Interfaces?

A team is building a shipping quote feature. In the first version, the confirmed rule is very simple: orders of **500,000 VND** or more get free shipping; all other orders incur a **30,000 VND** fee. There are no external carriers yet, no regional rate tables, and no plans to deploy a separate shipping service independently.

The team can choose one of two directions:

- **Right-sized design:** a pure business policy, a use case calling that policy, and an HTTP adapter receiving/returning data.
- **Speculative design:** creating `IShippingPolicy`, `AbstractShippingPolicy`, `ShippingPolicyFactory`, `ShippingPolicyRegistry`, `ShippingStrategyResolver`, and multiple pass-through classes just in case there are dozens of carriers later.

The second direction looks flexible, yet introduces extra names, configuration state, branches, and contracts with **no real usage yet**. Maintainers must trace multiple files to understand a simple formula. When real requirements arrive, the pre-guessed abstraction set may not even fit the new demand.

In Clean Architecture, the goal is not maximizing the number of interfaces, packages, or concentric circles on a diagram. The goal is to **keep business policies independent of UI, database, and framework via the Dependency Rule**, while placing boundaries where they reduce change cost, improve testability, or protect critical rules.

> **Core principle:** Abstract only variations, dependencies, and boundaries with proven value. Simple design does not mean letting the domain depend directly on ORM, HTTP, or external SDKs.

## 2. Distinguishing Abstraction from Architectural Boundary

Two related concepts that are not identical:

**Abstraction** is representing a capability or concept through a contract, data type, or model, hiding certain details. For instance, a `ShippingRateProvider` interface can describe the capability of fetching shipping rates without mentioning a carrier's SDK.

**Boundary** is where ownership of responsibilities, data, and dependency direction are established. A boundary can sit between domain and application, between a use case and a database adapter, between two business modules, or between two processes. It does not necessarily require an interface or running on separate machines.

When there is only a pure formula, a `calculateShippingFee` function may suffice. When the use case genuinely needs to call an external carrier, the `ShippingRateProvider` port becomes valuable: it keeps SDK/network details out of application and enables swapping the adapter for a fake in tests.

### 2.1. YAGNI and the Dependency Rule Complement Each Other

**YAGNI — You Aren't Gonna Need It** advises against implementing capabilities, extension points, and abstractions solely for unconfirmed future scenarios. It does not advise mixing everything into one class.

Clean Architecture's **Dependency Rule** requires source-code dependencies to point inward, toward higher-stability policies. Accordingly:

- Domain does not import HTTP frameworks, ORMs, payment SDKs, or email libraries.
- Application orchestrates use cases and knows only contracts needed to satisfy current demands.
- Adapters translate data/protocols at the system edge; the composition root wires implementations.
- Create ports only where there is a **cross-boundary dependency needing inversion or isolation**, not one interface per class.

If the application already persists orders to SQL, defining an outbound port owned by the use case can be worthwhile **even with only one database implementation**: that is a real external dependency, and SQL details must be kept out of policies. By contrast, creating six interfaces for six pure functions with one fixed implementation rarely brings comparable value.

### 2.2. "Might Change" Does Not Mean "Should Build a Substitution Layer"

All source code *might* change in the future. Saying "maybe we'll need it later" is insufficient evidence. Ask:

1. Currently, **which parts change independently**, who decides changes, and how frequently?
2. Which part is **business policy**, and which is external technology or protocol?
3. Will a new boundary significantly simplify **testing, swapping implementations, editing rules, or managing errors**?
4. What is the immediate cost: extra contracts, data mapping, configuration, bugs, latency, and maintenance effort?

Answering "no evidence yet" to questions 1–3 is usually a reason to keep the solution lean, while still obeying existing dependency rules.

## 3. Signs of Speculative Abstraction

| Sign | Example | Why review it? |
| --- | --- | --- |
| Interface with one implementation and hiding no external dependency | `ICalculateTax` just forwards to pure `CalculateTax` | May add indirection without separating any reason to change. |
| Factory or registry for nonexistent variants | `ShippingStrategyFactory` with only `FlatShippingStrategy` | Introduces selection machinery before any choice is needed. |
| Premature generalization | `IRepository<T, TKey, TFilter, TOptions>` for one simple query | Broad contract leaks query details and forces use cases to know unused CRUD. |
| Multiple pass-through layers with no distinct rules | `Controller → Facade → Manager → Handler → Service → Calculator` | Hard to trace behavior; each layer just delegates to the next. |
| Building infrastructure for assumed future scale | Splitting a simple price calculation into a separate microservice | Adds network calls, observability, retries, and latency. |
| Putting technology flags in core code | `calculateFee(useCarrierA, useCarrierB, enableFuturePricing)` | Policy must know implementation mechanisms and speculative variants. |
| Designing APIs for imaginary consumers | A port with 20 methods because "tomorrow we'll have reports, batch, events..." | Hard to stabilize contracts; changing one need can affect unrelated parties. |

**Note:** "An interface with one implementation" is **not automatically bad design**. A single interface preventing application from importing an external database/SDK is an abstraction with a clear job. Evaluate **which dependencies are removed and which changes are isolated**, not the current count of implementations.

## 4. Example Evolving with Real Needs: Calculating Shipping Fees

We will keep the initial business goal and then add a real requirement. Examples are in TypeScript using integer VND. All snippets depict only what is needed to focus on design; a production system also requires HTTP validation, standardized error handling, observability, and integration tests.

### 4.1. Version 1: Fixed-Fee Rule Only

Confirmed requirements:

- Cart has at least one item; unit price is non-negative, quantity is a positive integer.
- Subtotal of 500,000 VND or more gets free shipping.
- Below that threshold, shipping fee is 30,000 VND.
- No database or carrier lookup is needed yet to compute the quote.

We place **invariants and rules** in the domain:

```ts
// domain/shipping.ts
export type CartItem = Readonly<{
  unitPriceVnd: number;
  quantity: number;
}>;

export function subtotalVnd(items: readonly CartItem[]): number {
  if (
    items.length === 0 ||
    items.some(
      ({ unitPriceVnd, quantity }) =>
        !Number.isSafeInteger(unitPriceVnd) ||
        unitPriceVnd < 0 ||
        !Number.isSafeInteger(quantity) ||
        quantity <= 0
    )
  ) {
    throw new Error("Invalid cart items");
  }

  const total = items.reduce(
    (sum, item) => sum + item.unitPriceVnd * item.quantity,
    0
  );
  if (!Number.isSafeInteger(total)) {
    throw new Error("Amount is out of range");
  }
  return total;
}

export function shippingFeeVnd(subtotal: number): number {
  return subtotal >= 500_000 ? 0 : 30_000;
}
```

Application defines just one clearly named use case:

```ts
// application/quote-shipping.ts
import {
  subtotalVnd,
  shippingFeeVnd,
  type CartItem
} from "../domain/shipping";

export type ShippingQuote = Readonly<{
  subtotalVnd: number;
  shippingFeeVnd: number;
  totalVnd: number;
}>;

export function quoteShipping(items: readonly CartItem[]): ShippingQuote {
  const subtotal = subtotalVnd(items);
  const fee = shippingFeeVnd(subtotal);
  const total = subtotal + fee;
  if (!Number.isSafeInteger(total)) {
    throw new Error("Amount is out of range");
  }
  return {
    subtotalVnd: subtotal,
    shippingFeeVnd: fee,
    totalVnd: total
  };
}
```

For a cart with two items at 100,000 VND each, the result is subtotal 200,000 VND, fee 30,000 VND, and total 230,000 VND. For a 500,000 VND cart, the fee is 0.

At this stage, there is no need for `IShippingPolicy`, factories, or a dependency injection container. An inbound HTTP adapter can validate JSON, map to `CartItem[]`, and call `quoteShipping`. It depends on application; application depends on domain; domain knows no framework:

```mermaid
flowchart LR
    HTTP["HTTP adapter"] --> APP["quoteShipping<br/>(use case)"]
    APP --> DOMAIN["shippingFeeVnd<br/>subtotalVnd (domain)"]
```

A **valuable boundary** already exists: the HTTP protocol stays outside pricing code; rules can be tested without starting a server. Yet no external dependency here requires a port.

### 4.2. A Real New Requirement Arrives

Later, the product team confirms a new requirement: for carts below the free-shipping threshold, the shipping fee varies by **postal code** and must be fetched from a carrier's quoting system. The 500,000 VND free-shipping policy remains unchanged.

Now a real external dependency appears: **calling an external system**. Embedding the carrier SDK directly in the use case or domain would leak API changes, network failures, and response shapes into policy. This is the right moment to add an outbound port.

First, clearly extract the free-shipping threshold policy in domain; the old fixed-fee function no longer applies:

```ts
// domain/shipping.ts (changed part in version 2)
export function isFreeShipping(subtotalVnd: number): boolean {
  return subtotalVnd >= 500_000;
}
```

`subtotalVnd` and `CartItem` stay as in version 1. Application defines **the capability the use case needs**, not named after the SDK:

```ts
// application/quote-shipping.ts (version 2)
import {
  subtotalVnd,
  isFreeShipping,
  type CartItem
} from "../domain/shipping";

export interface ShippingRateProvider {
  getBaseFeeVnd(postalCode: string): Promise<number>;
}

export type QuoteShippingInput = Readonly<{
  postalCode: string;
  items: readonly CartItem[];
}>;

export type ShippingQuote = Readonly<{
  subtotalVnd: number;
  shippingFeeVnd: number;
  totalVnd: number;
}>;

export class QuoteShipping {
  constructor(private readonly rates: ShippingRateProvider) {}

  async execute(input: QuoteShippingInput): Promise<ShippingQuote> {
    const subtotal = subtotalVnd(input.items);

    // Threshold met: business policy decides, no network call.
    const fee = isFreeShipping(subtotal)
      ? 0
      : await this.rates.getBaseFeeVnd(input.postalCode);

    const total = subtotal + fee;
    if (
      !Number.isSafeInteger(fee) ||
      fee < 0 ||
      !Number.isSafeInteger(total)
    ) {
      throw new Error("Invalid shipping amount");
    }

    return {
      subtotalVnd: subtotal,
      shippingFeeVnd: fee,
      totalVnd: total
    };
  }
}
```

The port has **one method**, because the use case genuinely needs only the base fee by postal code. It exposes neither `HttpResponse`, tokens, URLs, retry policies, nor the carrier's name.

The adapter implements the port and translates external data into units/semantics accepted by application:

```ts
// infrastructure/carrier-rate-adapter.ts
import {
  type ShippingRateProvider
} from "../application/quote-shipping";

type CarrierClient = {
  fetchRate(postalCode: string): Promise<{
    amount: number;
    currency: string;
  }>;
};

export class CarrierRateAdapter implements ShippingRateProvider {
  constructor(private readonly client: CarrierClient) {}

  async getBaseFeeVnd(postalCode: string): Promise<number> {
    const result = await this.client.fetchRate(postalCode);
    if (
      result.currency !== "VND" ||
      !Number.isSafeInteger(result.amount) ||
      result.amount < 0
    ) {
      throw new Error("Unsupported carrier quote");
    }
    return result.amount;
  }
}
```

`CarrierClient` is a minimal interface illustrating the call to the SDK/API. Implementing timeouts, authentication, bounded retries, and error mapping belongs to the adapter or related infrastructure; the free-shipping policy needs none of those details. The inbound adapter handles validating inputs such as postal code format before calling the use case.

The composition root is where concrete objects are connected:

```ts
// bootstrap/main.ts (illustrative wiring snippet)
const provider = new CarrierRateAdapter(carrierClient);
const quoteShipping = new QuoteShipping(provider);
const controller = new ShippingHttpController(quoteShipping);
```

Here `carrierClient` and `ShippingHttpController` are configured/defined at the system boundary; the snippet does not replace full application startup.

The diagram below depicts **source-code dependency direction**, not runtime call order:

```mermaid
flowchart LR
    HTTP["HTTP adapter"] --> APP["Application<br/>QuoteShipping + ShippingRateProvider"]
    CARRIER["CarrierRateAdapter"] --> APP
    APP --> DOMAIN["Domain<br/>subtotalVnd + isFreeShipping"]
    ROOT["Composition root"] --> HTTP
    ROOT --> APP
    ROOT --> CARRIER
```

At runtime, the use case invokes the `CarrierRateAdapter` instance via `ShippingRateProvider`. At the source-code level, the adapter imports the application port; application does not import the adapter. This **dependency inversion** has value even with only one carrier, because it isolates a real existing external dependency.

### 4.3. Tests Proving the Port's Value

The use case can test both main branches with just a fake port, requiring no server or carrier connection:

```ts
// test/quote-shipping.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  QuoteShipping,
  type ShippingRateProvider
} from "../application/quote-shipping";

test("threshold met gives free shipping without calling carrier", async () => {
  let calls = 0;
  const rates: ShippingRateProvider = {
    getBaseFeeVnd: async () => {
      calls++;
      return 42_000;
    }
  };
  const useCase = new QuoteShipping(rates);
  const quote = await useCase.execute({
    postalCode: "700000",
    items: [{ unitPriceVnd: 250_000, quantity: 2 }]
  });

  assert.deepEqual(quote, {
    subtotalVnd: 500_000,
    shippingFeeVnd: 0,
    totalVnd: 500_000
  });
  assert.equal(calls, 0);
});

test("below threshold uses rate from port", async () => {
  const rates: ShippingRateProvider = {
    getBaseFeeVnd: async (postalCode) => {
      assert.equal(postalCode, "700000");
      return 42_000;
    }
  };
  const quote = await new QuoteShipping(rates).execute({
    postalCode: "700000",
    items: [{ unitPriceVnd: 100_000, quantity: 2 }]
  });

  assert.deepEqual(quote, {
    subtotalVnd: 200_000,
    shippingFeeVnd: 42_000,
    totalVnd: 242_000
  });
});
```

These two tests protect **business rules and the port interface**. Separate adapter tests are needed for currency mapping, postal codes, network errors, and invalid response payloads; those are concerns of the infrastructure boundary. Do not use a fake port to claim external API integration is verified.

### 4.4. Lessons from the Evolution

Version 1 already had a boundary between application and domain because they represent different responsibilities, yet **needed no external port**. Version 2 brought a confirmed external communication requirement, so **exactly one sufficient port was added**.

Having to update code from version 1 to version 2 is not a failure. Changing code to meet new requirements is normal. Good design concentrates those changes in domain policy, use case, adapter, and composition root with clear dependency direction, instead of forcing everyone to predict every future variant upfront.

## 5. When Is a Boundary Worth Creating from the Start?

Do not apply YAGNI mechanically as a rule saying "there must be two implementations before creating an interface". Some boundaries have value on the very first implementation.

| Current situation | Appropriate decision | Concrete value |
| --- | --- | --- |
| Pure scoring rule, one clear formula | Function or direct entity/domain service; no strategy/factory yet | Easy to read, easy to test, few extra concepts. |
| Use case genuinely needs to persist data in SQL | Small persistence port owned by application and outer SQL adapter | Domain/use case stay unaware of ORM/schema, testable with fakes. |
| Use case needs to call a third-party payment gateway | Port reflecting actual payment behavior | Keeps SDK, credentials, HTTP errors, and mapping in adapter. |
| REST is the only interface right now | Thin inbound HTTP adapter calling use case | Policy stays framework-independent; no multi-protocol registry yet. |
| Two modules have different change cycles and owners, with a genuinely shared contract | Clear module contract, dependency and version management if needed | Limits mutual impact and reduces unintended coordination. |
| Only *predicting* 5 tax algorithms in the future | Implement only current tax policy; keep tests simple | Avoid locking in shapes of unknown variants early. |
| Only *predicting* heavy load so splitting into microservices | Keep logical modules with boundaries; measure load and ops needs before splitting deployment | Avoid premature network coupling, distributed data, and operational cost. |

Beyond dependencies, **invariants and data safety** are also reasons to establish boundaries early. For example, an entity guarding valid order states may be necessary from day one so no entry point can bypass rules; that is not speculative abstraction. Conversely, having many packages or an interface for every entity usually does not increase invariant protection.

## 6. How to Evaluate a Boundary's Practical Value

Before introducing a new abstraction, walk through a concrete set of questions:

### 6.1. Are there two genuinely different reasons to change?

If one file holds both pricing rules and HTTP mapping, policy changes and protocol changes have two different owners. Separating policy and HTTP adapter is usually worthwhile, even before a second UI exists.

If two functions are merely two steps of the same invariant, splitting them across a network or stacks of interfaces may increase cost rather than reduce it.

### 6.2. Which dependency is being removed from inner layers?

An outbound port has value when it removes an `application → vendor SDK` or `domain → ORM` edge. If an interface only wraps a pure function and all sides still change together, the benefit is usually weak.

### 6.3. Does the contract speak business language?

Compare:

```ts
// Contract tied to storage technology:
interface GenericDbGateway {
  query(table: string, filter: unknown): Promise<unknown[]>;
}

// Contract expressing use case need:
interface EnrollmentEligibilityReader {
  hasCompletedPrerequisite(studentId: string, courseId: string): Promise<boolean>;
}
```

The second contract asks only for the **required business capability**. It avoids forcing the use case to know tables, filters, and data-tool return shapes. Still, a business name is meaningful only when it reflects a real current requirement; do not create a "port" for every tiny operation that never crosses a boundary.

### 6.4. Does the boundary truly help test changes or verify behavior?

Try concrete scenarios: swap SQL for an API; add a CLI UI; change a discount formula; simulate carrier failure. Observe which modules require edits and which tests must boot infrastructure. If the new abstraction neither narrows change scope, establishes a contract-protection point, nor improves testability, reconsider its value.

### 6.5. Is the added cost proportional?

Cost is not just line count. It includes:

- New concepts every team member must learn.
- Files and pass-through layers, data mapping, dependency injection config.
- Public contracts needing compatibility or versioning.
- Risks from splitting transactions, data, and workflows across networks.
- Debugging time from deep stack traces or scattered logs.

If a boundary keeps the domain free of an ORM, that cost usually has clear justification. If it merely creates `AbstractPricePolicyFactory` around a single price function, the benefit may be considerably lower.

## 7. Process for Introducing Abstractions at the Right Time

### Step 1. Start from confirmed behaviors and rules

State actors, inputs, outputs, invariants, and current error conditions clearly. Distinguish **existing requirements** from "maybe later". Write tests for the genuinely desired behavior, especially edge cases.

### Step 2. Identify points where external factors meet

Mark where data enters/leaves the use case: HTTP, SQL, queues, filesystem, SDKs, system clock, or external systems. For each dependency, ask whether calling it directly makes the policy layer aware of external details. If yes, define the necessary port or adapter right away.

### Step 3. Keep the first solution in the simplest understandable form

Prefer pure functions, clearly named entities or use cases, and explicit parameters. Do not add strategies, factories, registries, or distributed boundaries just because multiple implementations are anticipated.

### Step 4. When a real change arrives, inspect the point of variation

For instance, rates change from fixed fee to an external API. The question to answer is not "how do we turn everything into plugins?", but "which part is stable, which part actually changes, and who owns the contract?". Keep the free-shipping threshold in policy; move dynamic rate lookups to an outbound port.

### Step 5. Refactor incrementally and re-run tests

A safe sequence:

1. Write tests protecting current behavior and new rules.
2. Extract policy if currently coupled to an adapter; keep business input/output clear.
3. Define a small port on the side needing the data/capability, typically application.
4. Move SDK/database calls into an adapter implementing the port.
5. Wire the adapter at the composition root and update matching integration tests.
6. Remove unused interfaces, factories, and old branches, and verify the dependency graph.

Refactoring may require an input/output change on the use case when a new feature needs new data. That is an intentional business change; there is no need to freeze every function signature forever.

### Step 6. Use operational signals and change history

Observe how often multiple modules are edited together, difficulty writing unit tests, time to swap implementations, integration bug counts, and release or cross-team coordination costs. These signals verify whether a boundary actually reduces friction or merely shifts complexity elsewhere.

There is no universal quantitative threshold for every team. Signals must be weighed against change goals, operational cost, and system correctness.

## 8. Common Misconceptions

### "Clean Architecture requires an interface for every class"

No. The Dependency Rule governs **source-code dependency direction**. A pure domain function can be called directly by application; there is no need to prefix class names with `I`. Interfaces/ports are a useful technique to invert external dependencies, not a ritual to perform on every object.

### "There's only one database, so let the use case import the ORM for speed"

This locks application logic into schemas, ORM APIs, and query styles. A database is already a real external dependency, not a speculative need. A right-sized port and matching adapter protect inner layers, even if the database is never swapped.

### "Without two implementations, you cannot create a port"

Implementation count does not measure architectural value. Ports for reading config, system clock, payments, repositories, or external APIs can be valuable with a single implementation, if they allow policies to be tested and evolved independently of external technology.

### "Refactoring later is always costlier, so design for every variant upfront"

It is impossible to foresee every variant and change pattern. Sometimes deferring an abstraction lets you learn the right interface from real requirements; sometimes hard-to-reverse dependencies or high data risks require an early boundary. Weigh **cost of change if deferred** against **cost of abstraction today**, rather than absolutizing either side.

### "Splitting into microservices is better modularization"

Logical boundaries can live inside a monolith. Splitting deployments adds network contracts, timeouts, retries, observability, partial-failure modes, and distributed consistency. Choose it only when deployment, scaling, organizational, or operational needs deliver real benefits. Before then, internal modules with clear APIs usually suffice.

### "Many pass-through layers prove the system is extensible"

A pass-through layer that merely delegates to the next layer does not make new variants easier to add if every layer must be edited together. Look for each layer's real responsibility: protocol translation, use case orchestration, invariant protection, data mapping, or connection management. Without a distinct role, that layer may just be obscuring simplicity.

### "YAGNI means never designing upfront"

Known constraints must be designed early: data ownership, transaction correctness, security, external I/O boundaries, and dependency direction. YAGNI targets extensions **without evidence**, not ignoring existing risks.

## 9. Practice Exercise: Choosing Boundaries for Certificate Issuance

A learning platform has current requirements:

- After a learner completes all required lessons, the system issues a PDF certificate.
- There is only one certificate template, with no multi-language or multi-template requirement.
- Completed lesson lists are fetched from SQL.
- Certificates are generated by a PDF library and saved to object storage.
- There are predictions that later five storage providers, three digital-signing systems, and a customizable template engine will be needed, though no requirements are confirmed.

**Questions:**

1. What is the core business policy to keep away from database and framework?
2. Which outbound ports have value right in version 1? Why?
3. Should a `CertificateTemplateStrategyFactory` with five empty implementations be created?
4. How can the use case be tested without SQL, the PDF library, and object storage?
5. If a real digital-signing requirement arrives later, where would you add the boundary?

**Solution hints:**

- Domain owns certificate eligibility (completing required modules) and the invariant "do not issue a certificate if ineligible". Use case `IssueCertificate` orchestrates checking, generating the certificate, and persisting the result.
- Because real data access exists, application may need concrete ports like `LearningCompletionReader` and `CertificateStore`. An additional `CertificateDocumentRenderer` port can be defined if isolating the PDF library from the use case and faking rendering in tests is needed. Contracts should rely on certificate data, not expose ORM models or PDF-SDK-specific types.
- Without evidence for a multi-variant template engine or multiple providers, one concrete renderer/adapter for the current template suffices; do not build factories/registries just to anticipate assumptions.
- Unit tests use fake completion reader, renderer, and store: verify eligible learners get issued/saved; ineligible learners do not trigger renderer or store. Separate integration tests verify real PDF output, SQL queries, and object storage write permissions.
- When digital signing is confirmed, determine who owns the signing workflow, when signing occurs, signature format, data to protect, and error handling. Then add a signing port if the use case genuinely needs that external capability; wire at the composition root and keep provider details inside the adapter.

One crucial decision to clarify is **when a certificate is considered successfully issued** if the PDF is generated but storage fails. This is a real consistency and error-handling requirement, so it must be designed from the start; it is not a speculative extension.

## 10. Checklist Before Creating an Interface, Layer, or Service

For each proposed abstraction, ask the proposer to answer:

- **Confirmed need:** What behavior is needed right now, who uses it, and where is the evidence?
- **Reason to change:** Which two responsibilities can change independently?
- **Dependency direction:** Which dependency from domain/use case to external technology does the new boundary eliminate?
- **Contract owner:** Does the contract express inner needs or mirror an outer implementation's structure?
- **Testability:** Can business rules be proven independently via more readable tests?
- **Cost:** Does it add mapping, configuration, runtime overhead, distributed failures, or operational burden?
- **Deferrability:** If not created now, what is genuinely expensive or risky about adding it later?
- **Exit path:** If the abstraction loses value, can it be removed without breaking public contracts and data?

If a concrete reason is lacking, prefer clear business models and functions, boundaries honoring the Dependency Rule, and tests protecting current behavior. When new requirements appear, introduce abstractions deliberately, on the side owning the need.

## 11. Conclusion

Clean Architecture design is valuable when developers **place the right boundaries**: entities hold invariants, use cases orchestrate policies, adapters handle UI/database/framework responsibilities, and the composition root wires dependencies. Those boundaries serve change and testing, not class counts or diagram complexity.

Avoiding speculative abstraction means not building machinery for unverified variants, while still shielding existing external dependencies and business rules. The guiding question is: **"What real change cost or dependency does this boundary solve, and does that benefit outweigh the complexity it adds?"**