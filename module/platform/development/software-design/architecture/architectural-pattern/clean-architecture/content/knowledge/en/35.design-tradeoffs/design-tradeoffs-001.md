# Balancing Initial Delivery Speed with Future Change Cost

## Learning Objectives

After this lesson, you will be able to:

- Identify when direct implementation delivers faster and when it creates costly coupling.
- Estimate change cost based on volatility, blast radius, and the consequence of mistakes.
- Choose boundaries, ports, and adapters at points with real likelihood of change.
- Avoid both extremes: an overly simplistic architecture where changes ripple widely and an overly abstracted architecture that slows down every change.
- Refactor incrementally and use tests to preserve behavior as the structure improves.

Clean Architecture does not require every feature to have many layers or dedicated interfaces. Its goal is to protect business policies from volatile details such as frameworks, databases, providers, and protocols. Good design balances the cost of shipping today with the cost of modifying, testing, and operating the system over its lifecycle.

## 1. Look at Total Cost Instead of Only Initial Coding Time

A solution with few lines of code may be fast at first but expensive when requirements change. Conversely, creating many ports, adapters, and abstractions for a stable rule can make a simple feature take much longer without meaningfully reducing risk.

You can think about total lifecycle cost as follows:

\[
C_{\text{total}} =
C_{\text{initial}} +
C_{\text{change}} +
C_{\text{test}} +
C_{\text{operation}}
\]

This is a mental model, not an exact forecasting formula. When evaluating a decision, ask:

- **Frequency of change:** does this rule or technology change often?
- **Blast radius:** how many modules, adapters, tests, and deployment units will a single change touch?
- **Cost of mistakes:** can a bug cause financial loss, data corruption, contract violations, or service downtime?
- **Reversibility:** can this be changed later in a small step, or will it require data migration and multi-service coordination?
- **Uncertainty:** does the team already understand the requirements and technology well, or is it still experimenting?

An infrequent change with high consequences may still be worth protecting with boundaries and tests. Conversely, a frequent change with a small scope that is easy to reverse may not need complex abstraction.

## 2. Choose Where to Invest in Boundaries Based on Volatility

A boundary is most useful when it prevents one kind of change from leaking into inner policies. Some areas are typically more volatile than others:

| Component | Typical likelihood of change | Appropriate investment |
|---|---|---|
| Fee calculation, refund, and access-control rules | Changes with business policies and product rules | Clear domain model/policy, unit tests |
| Payment, shipping, identity providers | Changes with vendors and external contracts | Output port, adapter mapping, contract tests |
| HTTP framework or database | May change with platform/operations | Keep dependencies in adapters; no need to abstract every API |
| Low-churn internal screens | Usually changes together with the product | Keep presentation simple, avoid adding layers with no distinct responsibility |
| Unstable experimental workflows | Requirements still change rapidly | Design to be disposable or replaceable, document assumptions and scope limits |

You do not need an interface for every class. A boundary earns its keep when it expresses a capability the application needs, hides a replaceable technology, or enables testing a business decision independently.

For example, `ShippingQuotePort` makes sense because the use case needs to fetch shipping quotes. An interface `StringFormatter` that merely wraps a formatting function with no independent reason to change usually does not create commensurate value.

## 3. Example: Fast Implementation with a Single Provider

Suppose the first version of checkout uses only one shipping provider. A direct implementation might look like this:

~~~java
public final class CheckoutService {
    private final VendorShippingClient shippingClient;

    public CheckoutService(VendorShippingClient shippingClient) {
        this.shippingClient = shippingClient;
    }

    public CheckoutResult checkout(CheckoutCommand command) {
        VendorQuote quote = shippingClient.quote(
            command.postalCode(),
            command.totalWeight()
        );

        if (quote.amount().compareTo(command.maxShippingFee()) > 0) {
            throw new ShippingFeeTooHigh();
        }

        return new CheckoutResult(
            quote.amount(),
            quote.currency(),
            quote.estimatedDays()
        );
    }
}
~~~

This approach has low initial cost and fits a short-lived prototype or a narrowly scoped internal flow. However, `CheckoutService` currently knows:

- The provider's specific response type.
- The field names and units used by the SDK.
- How to invoke the external API.
- The shipping fee limit policy.

When the provider changes its SDK or a second provider is added, the change touches the use case. Use case tests also have to construct vendor objects or mock the SDK. If multiple use cases do the same thing, each place may end up mapping responses and handling errors differently.

## 4. Isolate Volatile Parts While Keeping the Design Small

When the shipping integration becomes an important dependency, define the port in the application's language. Only the necessary internal types cross the boundary:

~~~java
package com.acme.shop.checkout.application.port.out;

public interface ShippingQuotePort {
    ShippingQuote quote(ShippingRequest request);
}
~~~

~~~java
package com.acme.shop.checkout.application.port.out;

import java.math.BigDecimal;

public record ShippingRequest(String postalCode, BigDecimal weightKg) {}
~~~

~~~java
package com.acme.shop.checkout.application.port.out;

import java.math.BigDecimal;
import java.util.Currency;

public record ShippingQuote(
    BigDecimal amount,
    Currency currency,
    int estimatedDays
) {}
~~~

The use case depends on the port and keeps checkout policy inside application/domain:

~~~java
package com.acme.shop.checkout.application.service;

import com.acme.shop.checkout.application.CheckoutCommand;
import com.acme.shop.checkout.application.CheckoutResult;
import com.acme.shop.checkout.application.ShippingFeeTooHigh;
import com.acme.shop.checkout.application.port.out.ShippingQuote;
import com.acme.shop.checkout.application.port.out.ShippingQuotePort;
import com.acme.shop.checkout.application.port.out.ShippingRequest;

public final class CheckoutService {
    private final ShippingQuotePort shipping;

    public CheckoutService(ShippingQuotePort shipping) {
        this.shipping = shipping;
    }

    public CheckoutResult checkout(CheckoutCommand command) {
        ShippingQuote quote = shipping.quote(
            new ShippingRequest(
                command.postalCode(),
                command.totalWeight()
            )
        );

        // Example assumes the quote and fee limit use the same currency.
        if (quote.amount().compareTo(command.maxShippingFee()) > 0) {
            throw new ShippingFeeTooHigh();
        }

        return new CheckoutResult(
            quote.amount(),
            quote.currency(),
            quote.estimatedDays()
        );
    }
}
~~~

In the example, `command.maxShippingFee()` is an amount in the same currency as the quote. If checkout supports multiple currencies, use a `Money` type containing both amount and currency, then verify matching currencies or convert through an exchange-rate policy/port before comparing.

The outer adapter translates the vendor's schema:

~~~java
package com.acme.shop.checkout.adapter.out.shipping;

import com.acme.shop.checkout.application.port.out.ShippingQuote;
import com.acme.shop.checkout.application.port.out.ShippingQuotePort;
import com.acme.shop.checkout.application.port.out.ShippingRequest;
import com.vendor.shipping.VendorQuote;
import com.vendor.shipping.VendorShippingClient;
import java.util.Currency;

final class VendorShippingAdapter implements ShippingQuotePort {
    private final VendorShippingClient client;

    VendorShippingAdapter(VendorShippingClient client) {
        this.client = client;
    }

    @Override
    public ShippingQuote quote(ShippingRequest request) {
        VendorQuote response = client.getQuote(
            request.postalCode(),
            request.weightKg()
        );

        return new ShippingQuote(
            response.totalFee(),
            Currency.getInstance(response.currencyCode()),
            response.etaInDays()
        );
    }
}
~~~

When a second provider arrives, create a new adapter implementing the same port. When a provider renames fields or updates its SDK, only the corresponding adapter needs to change if the business meaning remains the same. If a new provider uses a fundamentally different pricing model, revisit the policy and contract; do not hide a business difference behind a simple mapper.

This is a deliberate boundary. It has a cost: an interface, internal models, a mapper, wiring, and tests. The investment is justified when the likelihood of changing providers or controlling the contract outweighs the cost of extra indirection.

## 5. Do Not Abstract Too Early

Abstraction also has costs:

- Having to maintain extra interfaces, implementations, mappers, and configuration.
- New team members having to trace through multiple layers to understand simple behavior.
- An overly generic abstraction potentially hiding differences between providers.
- Having to update many files for every change even when there is only one implementation.
- Over-mocking, causing tests to verify call structure rather than important behavior.

If there is only one provider, requirements are stable, and replacement is easy, you can start with a concrete adapter placed in an outer package. There is no need to design a plugin system or multiple factory layers yet. However, do not let vendor DTOs leak into domain/application; a package boundary and minimal mapping can already reduce coupling.

When you need to test the use case independently, a small interface at the output port is usually enough. There is no need to create `ShippingQuoteServiceFactory`, `ShippingQuoteManager`, or `ShippingQuoteProviderRegistry` when there is not yet a need to select providers or manage separate lifecycles.

## 6. Use Tests to Measure the Value of a Boundary

A good boundary lets you test the use case with internal data, without starting the vendor SDK or making network calls. Tests should focus on policy and outcomes:

~~~java
package com.acme.shop.checkout.application.service;

import com.acme.shop.checkout.application.CheckoutFixtures;
import com.acme.shop.checkout.application.ShippingFeeTooHigh;
import com.acme.shop.checkout.application.port.out.ShippingQuote;
import com.acme.shop.checkout.application.port.out.ShippingQuotePort;
import org.junit.jupiter.api.Test;
import java.math.BigDecimal;
import java.util.Currency;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsCheckoutWhenShippingFeeExceedsLimit() {
    ShippingQuotePort shipping = request ->
        new ShippingQuote(
            new BigDecimal("90000"),
            Currency.getInstance("VND"),
            3
        );

    var service = new CheckoutService(shipping);
    var command = CheckoutFixtures.commandWithMaxShippingFee(
        new BigDecimal("70000")
    );

    assertThrows(
        ShippingFeeTooHigh.class,
        () -> service.checkout(command)
    );
}
~~~

Adapter tests verify mapping separately, for example ensuring the vendor response is converted accurately into internal units and currency. If the provider publishes an OpenAPI spec or sandbox, add contract/integration tests to verify that the adapter matches the real contract.

A balanced test suite typically consists of:

| Test | What to protect | Real framework needed? |
|---|---|---|
| Domain policy test | Fee rules, limits, states | No |
| Use case test | Port orchestration and business outcomes | No |
| Adapter test | Request/response mapping and provider errors | HTTP mock or sandbox |
| Persistence integration test | Transactions, constraints, and data mapping | Yes, test database |
| End-to-end smoke test | Wiring and a few critical flows | Yes, but in limited numbers |

If use case tests must mock too many SDK details, that is a sign the boundary is misplaced or the use case is taking on too many responsibilities. If tests only verify that `repository.save()` was called without asserting business outcomes, add more meaningful assertions.

## 7. Evaluate Trade-Offs with a Concrete Decision

Before adding an abstraction, briefly record the decision and assumptions:

| Question | Example evaluation for shipping integration |
|---|---|
| What might change? | Provider, response schema, fee policy |
| Expected frequency? | Provider may change; fee policy changes quarterly |
| Blast radius without a boundary? | Checkout, admin quote, and order review all depend on the SDK |
| Consequence of mistakes? | Wrong fee quoted, checkout failure, or incorrect charge |
| Cost of the boundary? | One port, internal models, adapter mapping, and contract tests |
| Decision | Isolate provider behind a port; keep one concrete adapter initially |
| When to revisit? | Adding a provider, adding a checkout channel, or changing the fee contract |

You do not need to predict the exact number of changes. The goal is to clarify why the investment is being made and what conditions should trigger a review of the decision. A short decision record helps the team understand why an abstraction exists and avoid keeping it merely because the architecture was originally designed that way.

## 8. Incremental Roadmap Instead of Upfront Full Architecture

A system can evolve step by step:

1. **Start with the smallest flow:** implement the use case and adapter needed to validate product value.
2. **Keep technology at the edges:** do not let entities/use cases import framework types or provider DTOs.
3. **Extract a port when there is a reason:** a dependency is hard to replace, needs independent testing, has multiple implementations, or has an external contract.
4. **Add tests at the boundary:** unit tests for policies/use cases, contract tests for adapters.
5. **Monitor actual pain points:** frequent changes, regressions, build/test times, deployment coordination, and production incidents.
6. **Refactor where there is evidence:** extract ports, consolidate modules, or add adapters once current costs are clear.
7. **Review decisions periodically:** remove abstractions that no longer provide value or invest more when risk increases.

You can use a modular monolith to keep module boundaries clear without paying the operational cost of a distributed system. Split into microservices only when deployment, ownership, scaling, or fault-isolation needs are strong enough to offset network, distributed-data, and operational costs.

## 9. Signs the Design Is Tilting Toward One Extreme

| Sign | Likely underlying issue | Action |
|---|---|---|
| Changing an SDK requires editing multiple use cases | Vendor coupling is leaking inward | Create or fix output ports and adapters |
| A business rule is duplicated in controller and job | Policy has no clear owner | Move the rule into domain/application |
| A simple feature requires editing dozens of files | Overly granular abstraction or mechanical layering | Merge parts that lack independent responsibilities |
| Tests require a database/network for every change | Boundary is hard to substitute | Create test fakes/adapters as needed |
| An interface has only one stable implementation with no reason to change | Abstraction may not be delivering value | Consider keeping a concrete implementation in the adapter |
| External schema changes cause regressions in many places | Anti-corruption mapping is not centralized | Standardize DTOs/mapping inside the adapter |
| Splitting services increases operational and coordination errors | Distributed boundary does not yet pay for itself | Consider a modular monolith |

Do not use the number of interfaces or layers as a measure of quality. Measure changeability instead: how many unrelated parts must be edited for a new requirement, whether tests can run independently, and how safely changes can be deployed.

## 10. Review Checklist

- [ ] Architecture decisions clearly state the change problem being protected against.
- [ ] Boundaries are placed at volatile points or where changes carry high consequences.
- [ ] Domain/application do not depend on frameworks, SDKs, or external DTOs.
- [ ] Ports describe business capabilities, not copies of vendor APIs.
- [ ] Abstractions are not created merely to wrap a simple call with no reason to change.
- [ ] Use case tests run independently of network/database where appropriate.
- [ ] Adapters have mapping and contract tests for external dependencies.
- [ ] The cost of adding layers is weighed against expected change cost.
- [ ] Concrete criteria exist for revisiting the decision.
- [ ] Modular monolith is preferred before splitting services when operational need is not yet clear.

## 11. Practice Exercise

An e-commerce application initially uses only one shipping provider. Checkout calls the SDK directly to fetch quotes. Now the business plans to add a second provider, vary fee-limit rules by region, and run unit tests without making network calls. The team has a tight delivery deadline and does not want to build a general-purpose plugin framework.

Propose a balanced Clean Architecture design.

In your solution:

1. Identify which parts can stay simple and which parts need boundaries.
2. Design `ShippingQuotePort` along with minimal internal models.
3. Specify the responsibilities of each provider adapter and where the fee-limit rule should live.
4. Write a unit test for the use case when the fee exceeds the limit and outline a contract test for the adapter.
5. Compare the cost of adding the port/mapper/tests with the risk of keeping the SDK in the use case.
6. Propose signals that should prompt the team to revisit the architecture, such as a third provider or multiple use cases needing quotes.

A good design ships features early, keeps business policies independent of providers, and pays the abstraction cost only at boundaries with a clear reason to change.
