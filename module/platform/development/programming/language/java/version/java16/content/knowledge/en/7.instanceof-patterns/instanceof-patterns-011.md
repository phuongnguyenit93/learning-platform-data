# Refactoring type-check chains while preserving order and behavior

## 1. Goal of the refactoring

In Java code, an `if` / `else if` chain often inspects the same value to decide how to handle it based on the object's runtime type. Before Java 16, each branch typically repeated the type to check and the cast:

~~~java
if (value instanceof Invoice) {
    Invoice invoice = (Invoice) value;
    return "Invoice: " + invoice.title();
} else if (value instanceof Document) {
    Document document = (Document) value;
    return "Document: " + document.title();
} else if (value instanceof CharSequence) {
    CharSequence text = (CharSequence) value;
    return "Text: " + text;
}
~~~

Starting in Java 16, pattern matching for `instanceof` lets you combine the type check with the variable declaration:

~~~java
if (value instanceof Invoice invoice) {
    return "Invoice: " + invoice.title();
} else if (value instanceof Document document) {
    return "Document: " + document.title();
} else if (value instanceof CharSequence text) {
    return "Text: " + text;
}
~~~

The refactoring looks straightforward, yet it must preserve the decisions inherent in the conditional chain:

- Which branch is checked first.
- Which branch is chosen when an object matches multiple types.
- Secondary conditions and their evaluation order.
- Return values, exceptions, and side effects of each branch.
- How `null` and unmatched cases are handled.

Type patterns eliminate repetitive casting. They do not automatically decide the business ordering of branches.

## 2. Preserving order from specific types to general types

A subclass is also an instance of its superclass. Therefore, when branches have an inheritance relationship, the order of checks directly affects the result.

For example, `Invoice` extends `Document`:

~~~java
public class DocumentFormatter {
    static class Document {
        private final String title;

        Document(String title) {
            this.title = title;
        }

        String title() {
            return title;
        }
    }

    static final class Invoice extends Document {
        private final long totalCents;

        Invoice(String title, long totalCents) {
            super(title);
            this.totalCents = totalCents;
        }

        long totalCents() {
            return totalCents;
        }
    }

    static final class Note extends Document {
        Note(String title) {
            super(title);
        }
    }

    static String describe(Object value) {
        if (value instanceof Invoice invoice) {
            return "Invoice: " + invoice.title()
                    + ", total: " + invoice.totalCents();
        } else if (value instanceof Document document) {
            return "Document: " + document.title();
        } else if (value instanceof CharSequence text) {
            return "Text: " + text;
        } else if (value == null) {
            return "No data";
        } else {
            return "Other type: " + value.getClass().getSimpleName();
        }
    }

    public static void main(String[] args) {
        Object[] values = {
                new Invoice("INV-100", 250_000),
                new Note("Internal note"),
                "Free text",
                42,
                null
        };

        for (Object value : values) {
            System.out.println(describe(value));
        }
    }
}
~~~

The `Invoice` branch must come before `Document`. An `Invoice` is also a `Document`, so if `Document` is checked first, the general branch captures the object and the trailing `Invoice` branch never gets a chance to run.

Output of the example:

~~~text
Invoice: INV-100, total: 250000
Document: Internal note
Text: Free text
Other type: Integer
No data
~~~

When converting an old check chain to type patterns, keep the branch order intact first. Replace only the check and cast; do not reorder branches at the same time unless you have confirmed that is an intended business change.

## 3. `else if` has a different meaning from multiple independent `if` statements

An object can implement multiple interfaces at the same time. In an `if` / `else if` chain, only the first true branch executes:

~~~java
interface Printable {
    void print();
}

interface Auditable {
    void audit();
}

class Report implements Printable, Auditable {
    @Override
    public void print() {
        System.out.println("Print report");
    }

    @Override
    public void audit() {
        System.out.println("Write audit log");
    }
}

class ReportDispatcher {
    static void handle(Object value) {
        if (value instanceof Printable printable) {
            printable.print();
        } else if (value instanceof Auditable auditable) {
            auditable.audit();
        }
    }
}
~~~

`Report` implements both `Printable` and `Auditable`, yet `handle` calls only `print()` because the first branch matched. If `else if` is replaced with an independent `if` statement, both behaviors execute:

~~~java
if (value instanceof Printable printable) {
    printable.print();
}
if (value instanceof Auditable auditable) {
    auditable.audit();
}
~~~

This is a behavior change, not just a formatting change. When refactoring, keep `else if` if the original intent was to pick exactly one branch. Use independent `if` statements only when business requirements genuinely call for every matching behavior to run.

## 4. Preserving secondary conditions and evaluation order

A pattern variable can be used immediately on the right-hand side of `&&`, because the right-hand side is evaluated only after the pattern matches:

~~~java
class TextFormatter {
    static String format(Object value) {
        if (value instanceof String text && !text.isBlank()) {
            return "Non-blank string: " + text.strip();
        } else if (value instanceof CharSequence sequence) {
            return "Text-like data: " + sequence.length();
        }
        return "Not text";
    }
}
~~~

This order is intentional:

- Non-blank strings enter the `String` branch.
- Empty or whitespace-only strings do not pass the secondary condition, yet can still match `CharSequence` in the next branch.
- `null` values match neither pattern and reach the default result.

Do not move secondary conditions to positions that alter which branch is chosen. For example, if you remove `!text.isBlank()`, blank strings will be treated as non-blank strings. If you swap the two branches, `String` will be captured by the `CharSequence` branch first.

For complex conditions, preserve operators and short-circuit order. `&&` stops when the left-hand side is false; `||` stops when the left-hand side is true. These rules can determine whether a method is called and whether a pattern variable is allowed in that position.

## 5. Replacing casts with guard clauses while preserving meaning

An `else if` chain can sometimes be written as guard clauses when each branch ends with `return` or `throw`:

~~~java
class ValueFormatter {
    static String format(Object value) {
        if (value instanceof String text) {
            return text.strip();
        }

        if (value instanceof Number number) {
            return number.toString();
        }

        if (value == null) {
            return "(empty)";
        }

        return value.getClass().getSimpleName();
    }
}
~~~

Here independent `if` statements still execute only one branch because each matching branch terminates the method. This style can make the control flow easier to follow.

The condition for converting safely is that the preceding branch must terminate the current path. If the preceding branch only logs or updates state and then falls through, replacing `else if` with an independent `if` can cause later branches to run as well. Check `return`, `throw`, `break`, `continue`, and any continuing paths before changing the structure.

## 6. Preserving `null` handling and the default branch

`instanceof` returns `false` when the source expression is `null`, even when using a type pattern. Therefore, a type-check chain can let `null` fall through to the default branch:

~~~java
class DefaultValueFormatter {
    static String describe(Object value) {
        if (value instanceof String text) {
            return "String: " + text;
        } else if (value instanceof Number number) {
            return "Number: " + number;
        } else {
            return "Other value";
        }
    }
}
~~~

In this example, `null` returns `"Other value"`. If the old version handled `null` specially, that branch must be preserved:

~~~java
class ExplicitNullFormatter {
    static String describe(Object value) {
        if (value instanceof String text) {
            return "String: " + text;
        } else if (value == null) {
            return "No data";
        } else if (value instanceof Number number) {
            return "Number: " + number;
        } else {
            return "Other value";
        }
    }
}
~~~

Moving the `null` branch can be safe in some conditional chains because patterns do not match `null`, yet you should still preserve the order if branches have extra conditions, logging, or side effects. The clearest approach is to establish the expected outcome for `null`, wrong types, and valid types beforehand.

## 7. Avoid changing how many times the source expression is evaluated

If the source expression is a stable local variable, reusing that variable across branches is natural. If the expression is a method call, repeating the call can produce side effects or return different results:

~~~java
class ValueSource {
    private int nextId;

    Object next() {
        nextId++;
        return nextId % 2 == 1 ? Integer.valueOf(nextId) : "Java";
    }
}
~~~

For example, a conditional chain calls `source.next()` separately in each branch:

~~~java
class RepeatedSourceEvaluation {
    static void check(ValueSource source) {
        if (source.next() instanceof String text) {
            System.out.println(text);
        } else if (source.next() instanceof Number number) {
            System.out.println(number);
        }
    }
}
~~~

The two branches can inspect two different objects because `next()` is called again when the first branch fails to match. With `ValueSource` above, the first call returns an `Integer` and the second call returns a `String`; thus the `Number` branch receives a different value from the one checked in the first branch. If changed to:

~~~java
class SingleSourceEvaluation {
    static void check(ValueSource source) {
        Object candidate = source.next();

        if (candidate instanceof String text) {
            System.out.println(text);
        } else if (candidate instanceof Number number) {
            System.out.println(number);
        }
    }
}
~~~

then only one object is retrieved and every branch inspects that same object. This is usually the desired design when processing a single input value, but it is not equivalent to the old code if `next()` has side effects or its result changes across calls.

When refactoring, determine clearly whether the source expression should be evaluated once or multiple times. If you want to preserve old behavior, do not arbitrarily change the call count. If you want to fix a bug caused by repeated calls, treat that as a separate behavior change and re-verify the program's requirements.

## 8. Checklist for preserving behavior during refactoring

Before finishing, compare the old chain and the new chain item by item:

| Item to check | Question |
| --- | --- |
| Branch order | Are subtypes still checked before supertypes? |
| Interface relationships | Does an object implementing multiple interfaces still enter the right first branch? |
| Conditional structure | Was `else if` accidentally turned into independent `if` statements? |
| Secondary conditions | Do `&&`/`||` conditions retain their positions and order? |
| Return values | Does each branch still return the same value as before? |
| Exceptions | Has any condition or operation that can throw an exception been moved? |
| Side effects | Did method calls, logging, or state updates change how many times they run? |
| `null` and fallback | Do `null`, unsupported types, and the default branch keep the old results? |
| Pattern variables | Is each variable used only within the scope where its pattern matched? |

A practical technique is to list representative inputs before editing: an instance of each subtype, an instance of only the supertype, an object implementing multiple interfaces, `null`, and an unsupported type. Compare the outputs or side effects before and after the change.

## 9. Java 16 syntax scope

In this lesson, the new syntax used is the `instanceof` type pattern:

~~~java
class InvoiceReader {
    static final class Invoice {
        long totalCents() {
            return 250_000;
        }
    }

    static void print(Object value) {
        if (value instanceof Invoice invoice) {
            System.out.println(invoice.totalCents());
        }
    }
}
~~~

The variable `invoice` represents the entire `Invoice` object. If internal data is needed, call normal methods or accessors of that type.

When writing Java 16–compatible code, there is no need to convert the type-check chain into pattern `switch` or record pattern syntax from later Java versions. An `if` / `else if` chain with type patterns already eliminates manual casting while preserving the program's order and behavior.

**Remember:** Safely refactoring an `instanceof` chain means replacing the check and cast with a type pattern while preserving branch order, `else if` structure, secondary conditions, return values, side effects, and `null` handling. In particular, check subtypes and interfaces that can match together before reordering or splitting branches.
