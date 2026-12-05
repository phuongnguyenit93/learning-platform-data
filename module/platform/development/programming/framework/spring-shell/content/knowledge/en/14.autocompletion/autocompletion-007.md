# Command-Scoped CompletionProvider in 4.x

Spring Shell 4 moves autocompletion from per-option declarations to a command-scoped `CompletionProvider`. The provider receives the entire context of the current command line and returns a list of suggestions. As a result, a single provider can suggest option names, option values, arguments, or proposals dependent on options the user entered earlier.

For example, when an operator runs `stock show`, the list of SKUs to suggest can depend on the selected warehouse. If the user has already typed `--warehouse HCM`, pressing Tab at `--sku` should only suggest SKUs belonging to warehouse HCM. This is a case that command-scoped completion solves more naturally than isolated per-option providers.

This lesson uses the Spring Shell 4.0.4 API in package `org.springframework.shell.core.command.completion`. Examples use the new `@Command`/`@Option` annotation model; the final section compares it with per-option completion in Spring Shell 3.x.

## 1. What Is Command-Scoped CompletionProvider?

`CompletionProvider` is a functional interface taking `CompletionContext` and returning `List<CompletionProposal>`:

```java
@FunctionalInterface
public interface CompletionProvider
        extends Function<CompletionContext, List<CompletionProposal>> {
}
```

When a user presses Tab in a JLine-based interactive shell, Spring Shell invokes the provider attached to the current command. The provider reads the context and decides on matching proposals.

In Spring Shell 4, declare the provider via the `completionProvider` attribute of `@Command`. The attribute value is a bean name in the Spring `ApplicationContext`. If using the Java command registration model, you can set the provider directly via `Command.Builder.completionProvider(...)`.

The key difference from the old approach is that the provider receives context at the command level rather than just a single option's context. Consequently, it can inspect previously entered options to produce interdependent suggestions.

## 2. Main API Components

### 2.1. CompletionContext

`CompletionContext` describes the position and contents of the command line when completion is requested. In Spring Shell 4.0.4, useful members include:

| API | Meaning |
|---|---|
| `getCommand()` | Current command being completed |
| `getCommandOption()` | Current option associated with the completion position; may be `null` |
| `getWords()` | Tokens in the buffer, excluding the command name |
| `getWordIndex()` | Index of the token containing the cursor |
| `getPosition()` | Cursor position inside the current token |
| `currentWord()` | Entire token at the cursor position; `null` if the cursor is after the last token |
| `currentWordUpToCursor()` | Portion of the token from the start up to the cursor position |
| `upToCursor()` | Buffer content up to the cursor position |
| `drop(n)` | Creates a new context after skipping the first `n` tokens |

`getWords()` is especially useful when suggestions depend on another option. For example, the provider can look for `--warehouse HCM` or `--warehouse=HCM` among preceding tokens and use that warehouse code to query matching SKUs.

### 2.2. CompletionProposal

Each `CompletionProposal` describes a proposal for a Tab completion. The constructor accepts the string to be inserted into the command line:

```java
new CompletionProposal("--sku=SKU-123")
```

You can add metadata to help users understand the choice:

```java
new CompletionProposal("--sku=SKU-123")
        .displayText("SKU-123")
        .description("Product in warehouse HCM")
        .category("Product");
```

| Property | Purpose |
|---|---|
| `value` | Text inserted when the proposal is selected |
| `displayText` | Label displayed in the suggestion list |
| `description` | Additional description for the proposal |
| `category` | Display group for the proposal |
| `complete` | Indicates whether the proposal completes the current input |
| `dontQuote` | Controls whether the parser should quote the proposal value |

If a value contains spaces or special characters, let the parser handle appropriate quoting rules. Enable `dontQuote(true)` only when you are sure the proposal string must be inserted verbatim.

## 3. Attaching a Provider to a Command via Annotations

A 4.x command must be a method on a Spring-managed bean, such as a `@Component` class. `@Command` declares the command name and provider bean name:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class StockCommands {

    private final InventoryService inventoryService;

    public StockCommands(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @Command(
        name = "stock show",
        description = "Look up inventory by product code.",
        completionProvider = "stockCompletionProvider"
    )
    public String show(
            @Option(longName = "warehouse", defaultValue = "HN") String warehouse,
            @Option(longName = "sku") String sku) {
        return inventoryService.showStock(warehouse, sku);
    }
}
```

The provider is declared as a bean named `stockCompletionProvider`. This name must match the `completionProvider` value in `@Command`.

## 4. Practical Example: Suggesting SKUs by Selected Warehouse

Suppose the application has an `InventoryCatalog` with a method `findSkuCodes(warehouse, prefix)` returning SKU codes matching the warehouse and the code prefix the user is typing.

The provider needs to perform three tasks:

1. Determine the option currently being completed via `CompletionContext.getCommandOption()`.
2. If the current option is `sku`, read the previously entered `warehouse` value.
3. Query matching SKUs and return `CompletionProposal` instances.

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.CommandOption;
import org.springframework.shell.core.command.completion.CompletionContext;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompletionProvider;

@Configuration
public class StockCompletionConfiguration {

    @Bean
    CompletionProvider stockCompletionProvider(InventoryCatalog inventoryCatalog) {
        return context -> {
            CommandOption currentOption = context.getCommandOption();

            if (currentOption == null || !"sku".equals(currentOption.longName())) {
                return List.of();
            }

            String selectedWarehouse = optionValue(
                    context.getWords(), "--warehouse");
            String warehouse = selectedWarehouse == null
                    ? "HN"
                    : selectedWarehouse;

            String prefix = currentValuePrefix(context, "--sku");

            return inventoryCatalog.findSkuCodes(warehouse, prefix).stream()
                    .map(sku -> new CompletionProposal("--sku=" + sku)
                            .displayText(sku)
                            .description("Product in warehouse " + warehouse)
                            .category("SKU"))
                    .toList();
        };
    }

    private static String optionValue(List<String> words, String optionName) {
        for (int i = 0; i < words.size(); i++) {
            String word = words.get(i);

            if (word.equals(optionName)
                    && i + 1 < words.size()
                    && !words.get(i + 1).startsWith("-")) {
                return words.get(i + 1);
            }

            String prefix = optionName + "=";
            if (word.startsWith(prefix)) {
                return word.substring(prefix.length());
            }
        }
        return null;
    }

    private static String currentValuePrefix(
            CompletionContext context, String optionName) {
        String current = context.currentWordUpToCursor();
        if (current == null) {
            return "";
        }

        String prefix = optionName + "=";
        if (current.equals(optionName)) {
            return "";
        }
        return current.startsWith(prefix)
                ? current.substring(prefix.length())
                : current;
    }
}
```

Suppose warehouse data is as follows:

| Warehouse | Available SKUs |
|---|---|
| `HN` | `SKU-100`, `SKU-101`, `SKU-120` |
| `HCM` | `SKU-200`, `SKU-201`, `SKU-220` |
| `DN` | `SKU-300`, `SKU-310` |

When typing:

```text
shell:>stock show --warehouse HCM --sku <Tab>
```

the provider reads `--warehouse HCM` from `getWords()` and asks the catalog only for SKUs in warehouse HCM. Suggestions might be:

```text
SKU-200    Product in warehouse HCM
SKU-201    Product in warehouse HCM
SKU-220    Product in warehouse HCM
```

If the user omits `--warehouse`, relying on the default value `HN`, the provider also uses warehouse HN. Because the provider is attached at the command level, the same function can handle completion for multiple options if needed.

`optionValue(...)` illustrates reading both `--warehouse HCM` and `--warehouse=HCM` forms. In a real application, account for option aliases, quoted values, and the parser conventions used by your app. If an option has a short name, also add recognition for that short name.

## 5. Using CompletionProvider with Enums and Files

Spring Shell 4 provides built-in providers to avoid rewriting common logic.

### 5.1. EnumCompletionProvider

`EnumCompletionProvider` suggests enum constants. You can pass a prefix to generate proposals in `key=value` option format:

```java
public enum StockStatus {
    AVAILABLE,
    RESERVED,
    OUT_OF_STOCK
}

CompletionProvider statusProvider =
        new EnumCompletionProvider(StockStatus.class, "--status=");
```

### 5.2. FileNameCompletionProvider

`FileNameCompletionProvider` suggests local file and directory names, using either absolute paths or paths relative to the current working directory:

```java
CompletionProvider fileProvider = new FileNameCompletionProvider();
```

This provider is suitable for commands accepting paths such as `--file` or `--output`.

### 5.3. DefaultCompletionProvider

`DefaultCompletionProvider` has been available since Spring Shell 4.0.1. It supports completion for enum-typed options and builds prefixes for option names based on the current input context.

If a command has a custom provider, you can combine the default provider with your custom provider to retain standard enum and option suggestions.

### 5.4. CompositeCompletionProvider

`CompositeCompletionProvider` combines multiple providers and collects proposals from all of them. For example:

```java
@Bean
CompletionProvider stockCompletionProvider(InventoryCatalog catalog) {
    CompletionProvider defaults = new DefaultCompletionProvider();
    CompletionProvider skuProvider = context -> {
        // Generate SKU suggestions based on the warehouse and current option.
        return List.of(new CompletionProposal("--sku=SKU-100"));
    };

    return new CompositeCompletionProvider(defaults, skuProvider);
}
```

In this condensed example, the default provider handles option and enum suggestions, while the custom provider handles SKUs. For a dynamic list, replace `List.of(...)` with the service query result as shown in the previous section.

## 6. CompletionProvider in the Java Registration Model

Spring Shell 4 allows defining commands via `Command.Builder`. You can attach a provider directly to a command with `.completionProvider(...)`:

```java
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandOption;

@Bean
Command stockShowCommand(CompletionProvider stockCompletionProvider) {
    return Command.builder()
            .name("stock show")
            .description("Look up inventory by product code.")
            .options(
                    CommandOption.with()
                            .longName("warehouse")
                            .type(String.class)
                            .defaultValue("HN")
                            .build(),
                    CommandOption.with()
                            .longName("sku")
                            .type(String.class)
                            .build())
            .completionProvider(stockCompletionProvider)
            .execute(context -> "Looked up inventory.");
}
```

In this example, `CommandOption.with()` creates metadata for each option, and `.options(...)` attaches them to the command. Notably, the completion provider is attached directly to the `Command` object; no bean name lookup from an annotation attribute is needed.

## 7. Why Did Spring Shell 4 Move Completion to the Command Level?

In Spring Shell 3, option value completion was defined separately per option. The legacy annotation model used `ValueProvider` on `@ShellOption`; the builder registration model could declare completion on each `OptionSpec`.

The old approach worked well for independent suggestions, such as `--status` suggesting `AVAILABLE` or `OUT_OF_STOCK`. However, a provider for one option could not easily use information from another option to decide its suggestion list. When multiple options depended on one another, applications often ended up creating multiple providers with duplicated logic.

Spring Shell 4 centralizes completion at the command level:

| Item | Spring Shell 3.x | Spring Shell 4.x |
|---|---|---|
| Provider scope | Usually bound per option | Bound at the command level |
| Context | Option completion context | Command, option, and current tokens context |
| Cross-option suggestions | Difficult because providers are isolated | Can read `getWords()` and inspect other options |
| Annotations | `ValueProvider` and `@ShellOption(valueProvider = ...)` in legacy model | `@Command(completionProvider = "...")` |
| Programmatic | Completion attachable per option registration | `.completionProvider(...)` on `Command.Builder` |
| `@OptionValues` | Could appear in old/new models depending on version | Removed in 4.x |

This change also means a provider must branch on `context.getCommandOption()` when a command has multiple kinds of values to complete.

## 8. Using Context for Interdependent Suggestions

A command-level provider can handle multiple cases inside one function:

```java
@Bean
CompletionProvider orderCompletionProvider(OrderCatalog catalog) {
    return context -> {
        CommandOption option = context.getCommandOption();
        if (option == null || option.longName() == null) {
            return List.of();
        }

        return switch (option.longName()) {
            case "customer" -> catalog.findCustomerNames().stream()
                    .map(name -> new CompletionProposal("--customer=" + name))
                    .toList();
            case "order" -> {
                String customer = optionValue(context.getWords(), "--customer");
                yield catalog.findOrdersFor(customer).stream()
                        .map(id -> new CompletionProposal("--order=" + id))
                        .toList();
            }
            default -> List.of();
        };
    };
}
```

When completing `--customer`, the provider suggests customers. When completing `--order`, the provider reads the entered `--customer` and suggests only orders for that customer. This is a classic illustration of the benefit of command-level completion.

In a real application, handle cases where `customer` has not been entered, was omitted, or is invalid. The provider should return an empty list or general suggestion list when context is insufficient, instead of throwing an exception that interrupts Tab completion.

## 9. Implementation Considerations

**Run completion only in an appropriate interactive context.** Spring Shell documentation describes Tab handling in a JLine-based shell. `SystemShellRunner` uses standard Java Console and lacks advanced features such as history, Tab completion, and rich text. If you need a full completion experience in Spring Shell 4, use the JLine shell runner and the `spring-shell-jline` dependency.

**Keep providers fast.** Completion is called while the user is typing. Avoid querying thousands of records, calling slow network services, or running long synchronous tasks. Filter by prefix, limit results, and query only the fields needed for display.

**Do not treat completion as validation.** A value appearing in the suggestion list may already be invalid by the time the command runs. The parser and service must still re-validate input; completion only helps users discover values.

**Do not expose sensitive data.** A provider should only suggest data the current user is permitted to view. If SKU, customer, or resource lists depend on permissions, enforce the same authorization scope in completion queries.

**Return values the parser can insert cleanly.** Use `CompletionProposal.value(...)` for inserted text, `displayText(...)` for friendly labels, and `description(...)` for explanations. For strings with spaces, verify quoting/escaping against the parser in use.

**Handle incomplete contexts.** Users may press Tab after an option with no value yet, in the middle of a token, or after typing part of an option name. Check `getCommandOption()`, `currentWord()`, and `currentWordUpToCursor()` before reading data.

**Avoid returning duplicate proposals.** When combining multiple providers with `CompositeCompletionProvider`, ensure sources do not emit excessive duplicate or noisy proposals.

## 10. Testing CompletionProvider

A provider can be tested like a regular Java function: build a `CompletionContext`, call `apply(context)`, and assert the `CompletionProposal` list. Cases to test include:

1. Completing `sku` with warehouse HN: only HN SKUs appear.
2. Completing `sku` with warehouse HCM: only HCM SKUs appear.
3. Without `--warehouse`: falls back to default or general suggestions per design.
4. Completing an option other than `sku`: the SKU provider returns no proposals.
5. Prefix matching no SKUs: returns an empty list.
6. Incomplete context or `getCommandOption()` is `null`: throws no exception.
7. User lacks permission to view certain SKUs: the provider excludes those codes from the list.

Example testing option-reading logic:

```java
@Test
void readsWarehouseInSeparatedOptionForm() {
    List<String> words = List.of("--warehouse", "HCM", "--sku", "SKU-");

    String warehouse = optionValue(words, "--warehouse");

    assertThat(warehouse).isEqualTo("HCM");
}

@Test
void readsWarehouseInEqualsForm() {
    List<String> words = List.of("--warehouse=HN", "--sku=SKU-");

    String warehouse = optionValue(words, "--warehouse");

    assertThat(warehouse).isEqualTo("HN");
}
```

Besides unit tests, test directly in the JLine shell: type a command, press Tab at each position, observe inserted values, and test previously entered options. Provider unit tests alone do not prove the parser and terminal display completion as intended.

## 11. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| No suggestions when pressing Tab | Using a runner without advanced completion or JLine not enabled | Use the JLine-based shell runner and appropriate dependency |
| Provider is not invoked | Bean name in `completionProvider` mismatches or bean is not registered | Check bean name and Spring component/configuration scan |
| Suggestions appear for only one option | Provider does not check `context.getCommandOption()` or returns empty for other options | Branch on the current option inside the command-level provider |
| Not filtered by selected warehouse | Provider reads only the current option and ignores `getWords()` | Read previously entered options and pass context into the query |
| Suggestions inserted with wrong format | `CompletionProposal.value()` mismatches the command's option syntax | Return proposals in `--option=value` format or whichever format the parser expects |
| Tab slows down the shell | Provider runs expensive queries or service calls | Filter by prefix, cap results, optimize queries, and cache safely |
| Suggestions include data user may not view | Provider does not enforce access permissions | Filter data using the same security context as the command |
| Enum suggestions disappear after adding custom provider | Custom provider does not include the default provider | Use `CompositeCompletionProvider` with `DefaultCompletionProvider` or `EnumCompletionProvider` |
| Old code using `@OptionValues` does not compile | Annotation was removed in Spring Shell 4 | Move logic to a command-level `CompletionProvider` |

## 12. Migration Workflow from 3.x to 4.x

When upgrading an application, review each command with custom completion:

1. Locate `ValueProvider`, `valueProvider` in `@ShellOption`, `@OptionValues`, and completions attached directly to option builders.
2. Consolidate logic belonging to the same command into a single `CompletionProvider`.
3. Use `CompletionContext.getCommandOption()` to identify the option being completed.
4. Use `getWords()` and cursor methods to read previously entered options and current text.
5. Return `CompletionProposal` instances with insertion text matching 4.x command syntax.
6. Register the provider as a Spring bean and specify its bean name in `@Command(completionProvider = "...")`.
7. If the command is declared in Java, attach the provider via `Command.Builder.completionProvider(...)`.
8. Compose built-in providers if you still need completion for enums, options, and files.
9. Run provider unit tests and test Tab behavior in the JLine shell.

Do not port a 3.x `ValueProvider` to 4.x merely by changing its package. The 4.x model uses different interfaces, contexts, and provider scope; redesign the branching and proposal generation accordingly.

## 13. Summary

Spring Shell 4 brings completion to the command level via `CompletionProvider`. The provider receives a `CompletionContext`, identifies the current command/option, inspects entered tokens, and returns `CompletionProposal` items. This design enables interdependent suggestions between options, such as filtering SKUs by the selected warehouse.

Attach a provider to `@Command` by bean name or to `Command.Builder` via `.completionProvider(...)`. Use `DefaultCompletionProvider`, `EnumCompletionProvider`, `FileNameCompletionProvider`, and `CompositeCompletionProvider` as appropriate. Keep providers fast, respect access controls, and always re-validate inputs when the command executes. To use Tab completion, run the JLine-based interactive shell.

## References

- [Spring Shell 4.0.4 — Command Completion](https://docs.spring.io/spring-shell/reference/commands/completion.html) — registering providers via beans, annotations, and `Command.Builder`.
- [CompletionProvider API 4.0.4](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionProvider.html) — `Function<CompletionContext, List<CompletionProposal>>` contract.
- [CompletionContext API 4.0.4](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionContext.html) — command, option, words, and cursor position.
- [CompletionProposal API 4.0.4](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionProposal.html) — value, display text, description, category, and quote behavior.
- [EnumCompletionProvider API 4.0.4](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/EnumCompletionProvider.html) — completion for enums and option prefixes.
- [Command.Builder API 4.0.4](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.Builder.html) — attaching providers and options to programmatic commands.
- [CommandOption.Builder API 4.0.4](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandOption.Builder.html) — describing option name, type, default, and requiredness.
- [CompositeCompletionProvider API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompositeCompletionProvider.html) — combining multiple providers.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) — rationale for moving from per-option completion to command-level completion and removal of `@OptionValues`.
