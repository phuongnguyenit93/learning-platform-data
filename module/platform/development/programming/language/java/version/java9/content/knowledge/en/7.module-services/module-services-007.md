# Selecting a Provider When Multiple Implementations Exist in JPMS

In a modular application, a service often has multiple implementations. For example, a payment application might support a card provider, a bank transfer provider, or an external payment gateway. Business logic should depend on the **service interface** and select an implementation according to application policy, rather than hardcoding a concrete class.

Java provides `ServiceLoader` to discover service providers. In JPMS, the consuming module declares `uses`, while each providing module declares `provides ... with ...`. When multiple providers exist, the application can inspect their metadata and apply selection rules such as priority, supported capabilities, region, configuration, or user preference.

Key point: `ServiceLoader` is responsible for locating providers; **the application itself defines which provider is selected**. Provider discovery order should not be treated as a business policy.

## 1. Separating the Service Interface from Implementations

Suppose the application needs a `PaymentProvider` service:

```java
package com.acme.payment.api;

public interface PaymentProvider {
    String id();
    String charge(String invoiceId);
}
```

The module containing the interface serves as the shared contract. Implementations can reside in independent modules and be deployed, replaced, or added without modifying the calling code.

For example:

- `com.acme.payment.card` provides card payment processing.
- `com.acme.payment.bank` provides bank transfer payment processing.
- `com.acme.payment.app` is the application consuming the service.

This structure avoids writing direct dependency branches in the application such as `new CardProvider()` or `new BankProvider()`. The application knows only the `PaymentProvider` interface.

## 2. Declaring the Service in Module Descriptors

The API module exports the package containing the interface so other modules can read and use it:

**`src/com.acme.payment.api/module-info.java`:**

```java
module com.acme.payment.api {
    exports com.acme.payment.api;
}
```

The card implementation module declares a dependency on the API and registers its provider:

**`src/com.acme.payment.card/module-info.java`:**

```java
module com.acme.payment.card {
    requires com.acme.payment.api;

    provides com.acme.payment.api.PaymentProvider
        with com.acme.payment.card.CardProvider;
}
```

The bank implementation module registers another provider:

**`src/com.acme.payment.bank/module-info.java`:**

```java
module com.acme.payment.bank {
    requires com.acme.payment.api;

    provides com.acme.payment.api.PaymentProvider
        with com.acme.payment.bank.BankProvider;
}
```

The application module declares that it uses the service:

**`src/com.acme.payment.app/module-info.java`:**

```java
module com.acme.payment.app {
    requires com.acme.payment.api;

    uses com.acme.payment.api.PaymentProvider;
}
```

The two directives have distinct roles:

- `provides S with P;` registers class `P` as a provider of service `S`.
- `uses S;` declares that the current module will locate and use service `S`.

The application module does not need to declare `requires com.acme.payment.card` or `requires com.acme.payment.bank` just to invoke the service via `ServiceLoader`. Provider modules can be linked into the module graph via service binding when a resolved module declares `uses` for that service and providers are present on the module path.

## 3. Writing Independent Providers

Each provider implements the same interface. For example, the card provider:

**`src/com.acme.payment.card/com/acme/payment/card/CardProvider.java`:**

```java
package com.acme.payment.card;

import com.acme.payment.api.PaymentProvider;
import com.acme.payment.api.Priority;

@Priority(100)
public final class CardProvider implements PaymentProvider {
    public CardProvider() {}

    @Override
    public String id() {
        return "card";
    }

    @Override
    public String charge(String invoiceId) {
        return "card charged " + invoiceId;
    }
}
```

The bank provider:

**`src/com.acme.payment.bank/com/acme/payment/bank/BankProvider.java`:**

```java
package com.acme.payment.bank;

import com.acme.payment.api.PaymentProvider;
import com.acme.payment.api.Priority;

@Priority(50)
public final class BankProvider implements PaymentProvider {
    public BankProvider() {}

    @Override
    public String id() {
        return "bank";
    }

    @Override
    public String charge(String invoiceId) {
        return "bank charged " + invoiceId;
    }
}
```

In this example, `@Priority` is an application-defined annotation describing priority order. Higher values indicate higher priority. The annotation is not a priority rule understood automatically by `ServiceLoader`; it is metadata that the application will read and use in a comparator.

Define the annotation in the API module:

**`src/com.acme.payment.api/com/acme/payment/api/Priority.java`:**

```java
package com.acme.payment.api;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Priority {
    int value();
}
```

`RetentionPolicy.RUNTIME` allows reading the annotation via reflection while the application runs. The package containing the annotation is exported by the API module, so the application module can reference the `Priority` type.

Provider implementations can reside in unexported packages. Consumers only need to know the interface and public metadata; they do not need to import implementation classes directly. The provider classes in the example have public no-argument constructors so `ServiceLoader` can instantiate them via the provider constructor mechanism.

## 4. Discovering and Selecting Providers with `ServiceLoader`

Since Java 9, `ServiceLoader` has a `stream()` method returning `ServiceLoader.Provider<S>` elements. Each provider object lets you:

- `type()`: retrieve the provider class to inspect metadata before creating an instance.
- `get()`: instantiate and return the service instance.

This is useful when multiple implementations exist. The application can inspect each provider's annotations or metadata, rank them, and call `get()` only for the selected provider.

**`src/com.acme.payment.app/com/acme/payment/app/Main.java`:**

```java
package com.acme.payment.app;

import com.acme.payment.api.PaymentProvider;
import com.acme.payment.api.Priority;
import java.util.Comparator;
import java.util.ServiceLoader;

public final class Main {
    private static int priorityOf(
            ServiceLoader.Provider<PaymentProvider> provider) {
        Priority priority =
            provider.type().getAnnotation(Priority.class);

        return priority == null ? 0 : priority.value();
    }

    public static void main(String[] args) {
        PaymentProvider selected = ServiceLoader
            .load(PaymentProvider.class)
            .stream()
            .min(Comparator.comparingInt(Main::priorityOf)
                .reversed()
                .thenComparing(provider -> provider.type().getName()))
            .orElseThrow(() -> new IllegalStateException(
                "No PaymentProvider is available"))
            .get();

        System.out.println("Selected: " + selected.id());
        System.out.println(selected.charge("INV-85"));
    }
}
```

Selection rule in the example:

1. `ServiceLoader.load(PaymentProvider.class)` creates a loader for the service.
2. `stream()` obtains a stream of provider descriptors.
3. `provider.type()` allows reading the `@Priority` annotation on the implementation class without instantiating the provider.
4. `Comparator.comparingInt(...).reversed()` orders higher priority values first.
5. `thenComparing(provider -> provider.type().getName())` uses the fully qualified class name as a secondary criterion if two providers share the same score.
6. `min(...)` takes the first element according to the reversed comparator.
7. `get()` instantiates only the chosen provider.

Because `CardProvider` has priority 100 and `BankProvider` has priority 50, the application selects the card provider. The secondary tie-breaker by class name keeps the outcome deterministic when providers have equal priority.

## 5. Compiling and Running the Multi-Module Example

Source layout:

```text
src/
├── com.acme.payment.api/
│   ├── module-info.java
│   └── com/acme/payment/api/
│       ├── PaymentProvider.java
│       └── Priority.java
├── com.acme.payment.card/
│   ├── module-info.java
│   └── com/acme/payment/card/CardProvider.java
├── com.acme.payment.bank/
│   ├── module-info.java
│   └── com/acme/payment/bank/BankProvider.java
└── com.acme.payment.app/
    ├── module-info.java
    └── com/acme/payment/app/Main.java
```

From the root directory containing `src/`, create the output directory and compile the modules:

**PowerShell:**

```powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --module-source-path src -d out -m com.acme.payment.api,com.acme.payment.card,com.acme.payment.bank,com.acme.payment.app
```

**Bash:**

```bash
mkdir -p out
javac --module-source-path src -d out -m com.acme.payment.api,com.acme.payment.card,com.acme.payment.bank,com.acme.payment.app
```

Run the application:

```bash
java --module-path out -m com.acme.payment.app/com.acme.payment.app.Main
```

Output:

```text
Selected: card
card charged INV-85
```

You can add `--show-module-resolution` to observe the resolution process. In this example, the output includes lines indicating that `com.acme.payment.app` binds both `com.acme.payment.card` and `com.acme.payment.bank`. As a result, both provider modules are present on the module path and located through service binding.

## 6. Selecting Providers According to Real-World Policies

Priority is just one example. In real-world applications, selection policies should reflect business requirements:

- **Configuration preference:** select the provider enabled in deployment configuration.
- **Supported capabilities:** select only providers supporting the current transaction type, currency, or region.
- **Service health:** exclude providers that are currently down or failing readiness checks.
- **User preference:** use the provider selected by the user if it still satisfies the requirements.
- **Fallback:** try a backup provider when the preferred provider is unavailable.

When selection relies on multiple attributes, extract the policy into a testable function, for example:

```text
candidate providers
        |
        v
filter by capability and availability
        |
        v
rank by business priority
        |
        v
apply deterministic tie-break
        |
        v
instantiate the selected provider
        |
        v
invoke the service
```

Some applications need to try multiple providers in order rather than picking a single provider upfront. In that case, build a sorted list of candidates, instantiate them one by one, and apply an appropriate retry/fallback policy. Distinguish between provider instantiation errors and business errors when calling `charge()`; the two cases require different handling.

Do not assume the first provider discovered by `ServiceLoader` is the best one. Discovery order does not convey priority, availability, or user preference. If results must be deterministic, always apply application-defined ranking and tie-breaking criteria.

## 7. Lookup Scope and ServiceLoader Lifecycle

Common invocation:

```java
ServiceLoader<PaymentProvider> loader =
    ServiceLoader.load(PaymentProvider.class);
```

This uses the current thread's context class loader to locate providers. For applications using multiple module layers or wanting to restrict discovery to a specific layer, you can use the overload:

```java
ServiceLoader<PaymentProvider> loader =
    ServiceLoader.load(layer, PaymentProvider.class);
```

The overload taking `ModuleLayer` lets the application specify the scope of modules in which to search for services. This is useful when an application creates dedicated layers to load plugins or independent module groups.

Key points to remember about lifecycle:

- Providers are discovered and instantiated on demand; creating a loader does not mean all providers have been instantiated.
- `stream()` allows inspecting provider descriptors and metadata before calling `get()`.
- `get()` creates an instance of the requested provider; avoid calling `get()` for all providers if only one needs to be selected.
- `reload()` clears the loader's provider cache so the next traversal rediscovers providers under the current loader/layer. It does not add new modules to an existing module layer.
- When the application creates a new module layer, use a loader bound to that layer to discover providers within the desired scope.

In a named module, the module calling `ServiceLoader` must declare `uses` for the service. If this declaration is missing, using the service can fail at runtime with `ServiceConfigurationError`.

## 8. Common Errors and How to Handle Them

**Implementations exist, but no provider is found**

Check whether the provider's module descriptor has `provides Service with Implementation;`. Verify that the provider module is on the module path and resolved in the runtime configuration.

**Consuming module forgot `uses`**

The module invoking `ServiceLoader` must declare `uses` for the exact service interface. Having only `requires` on the API module is insufficient.

**Provider cannot be instantiated**

Check whether the provider class satisfies the declared provider style, such as a public class with a public no-argument constructor in this example. If the constructor or initialization throws an exception, obtaining the provider can raise `ServiceConfigurationError`.

**Wrong provider chosen when multiple implementations exist**

Do not use `findFirst()` as a priority policy. Read metadata, filter by business conditions, rank, and specify a clear tie-breaker.

**Instantiating all providers prematurely**

If you call `.map(ServiceLoader.Provider::get)` before filtering or sorting, the application will instantiate multiple providers. Use `Provider.type()` to inspect metadata first and call `get()` only after selecting a candidate.

**Provider missing priority metadata**

Define a clear default value, such as priority 0, or reject providers missing metadata if policy requires it. The example above uses 0 and ties broken by class name.

**Confusing `uses` with `requires`**

`requires` establishes readability on a specific module. `uses` declares the need to consume a service. A consumer typically needs `requires` on the API module to reference the interface and `uses` on that interface to discover implementations.

## 9. Provider Selection Design Checklist

Before shipping a service in an application, verify:

1. The service interface resides in an API module with an exported package.
2. The consuming module declares `uses` for the service.
3. Each provider module declares `provides ... with ...` and depends on the API module.
4. Provider classes or provider methods satisfy `ServiceLoader` rules.
5. Required providers are present on the module path and resolved into the appropriate layer.
6. The provider selection policy has explicit criteria: capability, availability, priority, and fallback.
7. A deterministic tie-breaker exists when providers share the same priority level.
8. Metadata is inspected via `Provider.type()`; only the needed provider is instantiated with `Provider.get()`.
9. Cases with no providers, providers failing instantiation, and providers failing during business execution have been tested.

`ServiceLoader` keeps consuming modules free from direct dependencies on implementation classes. When multiple providers exist, treat discovery and selection as two distinct steps: JPMS and `ServiceLoader` find the candidates, while application policy decides which candidate fits runtime requirements.