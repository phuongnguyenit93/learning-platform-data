# NoSuchElementException and End-of-Input Handling

## 1. Why Can Scanner Throw NoSuchElementException?

`Scanner` reads data from a source such as a string, file, input stream, or a `Readable` object. It can split data into tokens according to a delimiter, typically whitespace, or read line by line using `nextLine()`.

Methods like `next()`, `nextLine()`, and typed reading methods like `nextInt()` assume the data to be read exists. If called when the source has no suitable element left, Scanner can throw `NoSuchElementException`.

Example:

~~~java
Scanner scanner = new Scanner("Java");

String first = scanner.next(); // "Java"
String second = scanner.next(); // NoSuchElementException
~~~

The error does not mean Scanner is broken. It indicates that the program requested a token, but the source has no tokens left to supply.

In data-reading programs, reaching end of file or the user ending input is normal. Treat EOF (end of file/end of input) as a predictable control state, checked with `hasNext()` or `hasNextLine()` before calling data-consuming methods.

This lesson belongs to the **Scanner** chapter of module **JAVA_VERSION_JAVA5**. The content focuses on the relationship between EOF and `NoSuchElementException`, checking tokens/lines, distinguishing end-of-data errors from type-mismatch errors, handling invalid tokens, the boundary between `nextInt()` and `nextLine()`, as well as closed sources and I/O errors. Scanner was introduced in Java 5 and these rules still apply in modern Java.

## 2. EOF Is a Normal State of the Data Source

EOF indicates the source has no more data to read. With files, EOF usually appears when all content has been read. With terminal input, EOF is sent when the user terminates the input stream in the manner of the OS/terminal. With a string, EOF occurs when Scanner has consumed all tokens or lines.

EOF is not always a character inside the content. Scanner detects the termination state from the underlying data source.

Distinguishing cases:

| Situation | Meaning |
|---|---|
| File has no more tokens | There is no next token |
| File has no more lines | There is no next line |
| An empty line | A line exists, though its content is empty |
| Only delimiters/whitespace remain | No token may remain, even though the source still has separator characters |
| Malformed token | A token exists, but cannot be converted to the requested type |
| Scanner is closed | Scanner is no longer permitted to be used |

Important point: **running out of tokens does not necessarily mean running out of lines or bytes in the source**. If you need to distinguish empty lines from EOF, use `hasNextLine()` instead of relying only on `hasNext()`.

## 3. Checking Before Reading Tokens with hasNext()

`hasNext()` returns `true` if Scanner has a next token, and `false` if no tokens remain.

~~~java
Scanner scanner = new Scanner("Java 5 concurrency");

while (scanner.hasNext()) {
    String token = scanner.next();
    System.out.println(token);
}
~~~

The loop only calls `next()` when `hasNext()` confirms a token remains. When Scanner reaches the end of the source, the loop ends normally.

With Scanner using the default delimiter, spaces separate tokens. Multiple consecutive spaces do not create empty tokens; they are merely delimiters.

There is no need to catch `NoSuchElementException` as normal control flow if you can check `hasNext()` beforehand. The exception can still be useful at API boundaries where data is mandatory and missing data violates a contract.

### hasNext() Does Not Consume the Token

`hasNext()` only checks whether the next token can be read; it does not advance Scanner past that token.

~~~java
Scanner scanner = new Scanner("42 ready");

System.out.println(scanner.hasNext()); // true
System.out.println(scanner.hasNext()); // true

System.out.println(scanner.next());    // 42
System.out.println(scanner.next());    // ready
System.out.println(scanner.hasNext()); // false
~~~

Because it does not consume the token, it can be called multiple times to check. However, do not share the same Scanner across multiple threads: Scanner is not designed for concurrent access. When multiple threads operate together, check results and read operations may no longer belong to the same protocol step.

## 4. Checking Lines with hasNextLine()

`hasNextLine()` checks whether another line of input exists. It differs from `hasNext()` because it does not require the line to contain a non-whitespace token.

~~~java
Scanner scanner = new Scanner("first\n\nthird");

while (scanner.hasNextLine()) {
    String line = scanner.nextLine();
    System.out.println("[" + line + "]");
}
~~~

Output:

~~~text
[first]
[]
[third]
~~~

The second line is an empty line, yet it still exists. `hasNextLine()` returns `true` and `nextLine()` returns an empty string.

If the source is exhausted and no next line exists, `hasNextLine()` returns `false`. Calling `nextLine()` in that state throws `NoSuchElementException`.

Choose the checking method by data unit:

- Reading tokens: `hasNext()` then `next()`.
- Reading whole lines: `hasNextLine()` then `nextLine()`.
- Reading specific types: `hasNextInt()`, `hasNextLong()`, `hasNextDouble()`... then the corresponding method.

Do not replace `hasNextLine()` with `hasNext()` when empty lines carry meaning in the data format.

## 5. next() and nextLine() Have Different Contracts

`next()` returns the next token after skipping delimiters. `nextLine()` returns the remainder of the current line and advances the read position to the start of the next line.

Example:

~~~java
Scanner scanner = new Scanner("red green\nblue sky");

System.out.println(scanner.next());     // red
System.out.println(scanner.next());     // green
System.out.println(scanner.nextLine()); // phần còn lại đến cuối dòng
System.out.println(scanner.nextLine()); // blue sky
~~~

After reading `green`, Scanner's position is immediately after that token, before the newline character. The next `nextLine()` call consumes the remainder of the current line, usually an empty string if the token just ended right before the newline.

This is why a program can see `nextLine()` return an empty string after calling `nextInt()` or `next()`. That is usually neither EOF nor an exception; Scanner is simply returning the remainder of the line containing the token just read.

If the data format is line-by-line, the simple approach is to read the whole line with `nextLine()` and parse the line contents. If the format is independent tokens, use token methods consistently.

## 6. nextInt(): Distinguishing End of Source from Non-Numeric Tokens

`nextInt()` attempts to read the next token and convert it to `int`.

Three important cases:

1. A valid token exists: returns the int value and consumes the token.
2. A token exists, but does not match an integer or exceeds int range: throws `InputMismatchException`.
3. No token remains: throws `NoSuchElementException`.

`InputMismatchException` is a subclass of `NoSuchElementException`. Therefore, a `catch (NoSuchElementException e)` block can catch both type-mismatch errors and out-of-tokens errors. If you need to distinguish them, catch `InputMismatchException` first and then `NoSuchElementException`.

Example:

~~~java
import java.util.InputMismatchException;
import java.util.Scanner;

Scanner scanner = new Scanner("12 twelve 30");

int first = scanner.nextInt(); // 12

try {
    int second = scanner.nextInt();
} catch (InputMismatchException e) {
    System.out.println("Token không phải int");
}
~~~

When `nextInt()` throws `InputMismatchException`, the invalid token remains at the current position; Scanner does not automatically skip that token. If `nextInt()` is called again without handling it, the error repeats.

Decide clearly: reject the whole input, skip the bad token, or record the error and continue.

## 7. hasNextInt() Helps Avoid Exceptions for Expected Invalid Data

`hasNextInt()` checks whether the next token can be converted to int under the current radix. It does not consume the token.

~~~java
import java.util.Scanner;

Scanner scanner = new Scanner("12 twelve 30");

while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        int value = scanner.nextInt();
        System.out.println("number=" + value);
    } else {
        String invalid = scanner.next();
        System.out.println("invalid=" + invalid);
    }
}
~~~

Output:

~~~text
number=12
invalid=twelve
number=30
~~~

This pattern handles both EOF and bad tokens:

- `hasNext()` is `false`: no token remains; finish.
- `hasNextInt()` is `true`: `nextInt()` can be called.
- `hasNextInt()` is `false` while `hasNext()` is `true`: a token remains, but is not a valid int; consume with `next()` or handle per policy.

Do not write a loop with only `while (!scanner.hasNextInt())` without consuming the bad token. If the token does not change, the condition remains false and the loop makes no progress.

## 8. Safe Number-Reading Pattern with Clear Error Policy

The following example reads a list of integers. Invalid tokens are recorded and then skipped to continue:

~~~java
import java.util.Scanner;

Scanner scanner = new Scanner("10 20 bad 30");

while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        int value = scanner.nextInt();
        System.out.println("value=" + value);
    } else {
        String token = scanner.next();
        System.out.println("Bo qua token loi: " + token);
    }
}
~~~

Output:

~~~text
value=10
value=20
Bo qua token loi: bad
value=30
~~~

This pattern fits when each token is independent and bad data can be skipped. Do not use it if a single bad token invalidates the entire record, such as columns of a custom CSV line.

If input must be completely valid, stop and return an error rather than silently skipping. Error messages should indicate the token, position, or line number if the application can track those details.

## 9. Read Line First Then Parse When Records Are Line-Structured

If each line is a record, reading the line first helps handle errors at record boundaries:

~~~java
import java.util.Scanner;

Scanner scanner = new Scanner("101,An\nbad,Binh\n103,Chi");

int lineNumber = 0;

while (scanner.hasNextLine()) {
    String line = scanner.nextLine();
    lineNumber++;

    String[] fields = line.split(",", -1);

    if (fields.length != 2) {
        System.out.println("Sai so field o dong " + lineNumber);
        continue;
    }

    try {
        int id = Integer.parseInt(fields[0].trim());
        String name = fields[1].trim();

        System.out.println(id + ": " + name);
    } catch (NumberFormatException e) {
        System.out.println("ID khong hop le o dong " + lineNumber);
    }
}
~~~

Reading by line preserves the ability to attach error reports to a specific record. Use `split(",", -1)` to keep trailing empty fields; if the real format has commas inside quoted values, `split` is not a complete CSV parser and an appropriate CSV processing library is needed.

Reading line by line also avoids mixing token state with the remainder of a line. However, if a line is very large or the source is an unbounded stream, consider size limits and memory management strategies.

## 10. nextLine() After nextInt(): Common Bug That Is Not EOF

Consider input:

~~~java
Scanner scanner = new Scanner("25\nNguyen An");

int age = scanner.nextInt();
String name = scanner.nextLine();
~~~

`age` is `25`, yet `name` is usually an empty string because `nextInt()` only consumes token `25`, while `nextLine()` consumes the remainder of the current line (up to newline). The `Nguyen An` line has not been read yet.

This can be handled by consuming the remainder of the previous line:

~~~java
Scanner scanner = new Scanner("25\nNguyen An");

int age = scanner.nextInt();
scanner.nextLine(); // bỏ phần còn lại của dòng chứa age

String name = scanner.nextLine();
~~~

Another way is to read everything as lines and parse numbers:

~~~java
Scanner scanner = new Scanner("25\nNguyen An");

int age = Integer.parseInt(scanner.nextLine().trim());
String name = scanner.nextLine();
~~~

Reading lines and parsing is usually easier to control when input data is line-structured. Only use the remainder-consuming approach if the format genuinely places the next field on the following line.

## 11. Out of Lines, Empty Lines, and Delimiters Are Not One State

The following situations differ:

| Remaining input | `hasNext()` | `hasNextLine()` |
|---|---:|---:|
| `hello` | true | true |
| One empty line remaining | false | true |
| Only whitespace remaining then EOF | false | true if remainder of line exists |
| No characters/lines remaining | false | false |
| `hello world` | true | true |

`hasNext()` searches for a token after skipping delimiters. Therefore, if what remains is only whitespace, there are no tokens, yet there may still be line content for `nextLine()` to consume.

Do not infer EOF from `hasNext() == false` if the application still needs to read empty lines or process remaining content by line. Choose the API according to source structure.

## 12. EOF from Terminal and Interactive Input

When Scanner reads `System.in`, calling `hasNext()`, `hasNextLine()`, or `nextLine()` may wait for the user to enter more data. In a terminal, EOF is typically sent using a key combination defined by the OS/terminal, such as Ctrl+D on many Unix-like shells or Ctrl+Z then Enter in a Windows console. Terminal, IDE, and runtime environment settings can change how EOF is sent.

Do not treat the user not typing anything yet as EOF. Interactive input may be waiting for additional data. If the program needs a wait time limit, Scanner does not provide a general timeout for console reads; design appropriate I/O or cancellation mechanisms for the application.

For CLI programs, clearly document how to end input and handle EOF as a normal termination:

~~~java
import java.util.Scanner;

Scanner scanner = new Scanner(System.in);

while (scanner.hasNextLine()) {
    String line = scanner.nextLine();

    if ("quit".equals(line)) {
        break;
    }

    System.out.println("received: " + line);
}
~~~

In the example, the user can enter `quit` or send EOF. `quit` is a business command; EOF is a source state. The two termination paths can be handled differently if the application needs to save state or confirm actions.

## 13. Closed Scanner: IllegalStateException

After `close()` is called, Scanner can no longer be used. Subsequent operations such as `hasNext()`, `next()`, or `nextLine()` can throw `IllegalStateException`.

~~~java
import java.util.Scanner;

Scanner scanner = new Scanner("hello");
scanner.close();

boolean more = scanner.hasNext(); // IllegalStateException
~~~

This is not EOF. EOF means the source has run out of data; a closed Scanner means the object has ended its usage lifecycle.

Scanner can close the underlying source if that source implements `Closeable`. For example, closing a Scanner created from an InputStream or file scanner may close the stream/file as well. Therefore:

- Close Scanners created and owned by a method when finished reading.
- Do not close a Scanner wrapping `System.in` if other parts of the application still need to read standard input.
- Do not continue using Scanner after it has been closed.
- If multiple components must read the same source, design one place to own and coordinate reading.

Do not catch `IllegalStateException` to simulate EOF. Manage resource lifecycles explicitly.

## 14. Underlying I/O Errors and ioException()

A Scanner reading from a source can encounter an `IOException`. Per Scanner's contract, an I/O error from the source is treated as end of input during scanning; the most recent IOException can be retrieved via `ioException()`.

Illustrative example:

~~~java
Scanner scanner = new Scanner(inputStream);

try {
    while (scanner.hasNextLine()) {
        process(scanner.nextLine());
    }

    java.io.IOException problem = scanner.ioException();
    if (problem != null) {
        reportReadFailure(problem);
    }
} finally {
    scanner.close();
}
~~~

If you only check `hasNextLine()` and conclude "file read succeeded," the application may miss an I/O error that caused the source to end prematurely. When data integrity matters, check `ioException()` after reading.

`ioException()` returns the last recorded IOException, or null if no I/O error was recorded. Specific error handling depends on the source and business requirements; do not treat every end-of-data case as an error.

## 15. InputMismatchException and NoSuchElementException

`InputMismatchException` extends `NoSuchElementException`. Both relate to requesting the next element, yet their causes differ:

| Exception | Typical cause | Token state |
|---|---|---|
| `NoSuchElementException` | No token/line left to read | No next element exists |
| `InputMismatchException` | Next token does not match type or exceeds range | Invalid token still remains at current position |
| `IllegalStateException` | Scanner is closed | Scanner must not be used further |

If you need to catch type errors and end-of-source errors separately, the catch order must put the specific type first:

~~~java
import java.util.InputMismatchException;
import java.util.NoSuchElementException;

try {
    int value = scanner.nextInt();
} catch (InputMismatchException e) {
    handleInvalidToken();
} catch (NoSuchElementException e) {
    handleEndOfInput();
}
~~~

If `NoSuchElementException` is caught first, the subsequent `InputMismatchException` catch block will not compile because the specific exception has already been caught by its superclass.

In normal reading flows, prefer using `hasNextInt()` to decide whether a token is valid before calling `nextInt()`. Catching exceptions is still necessary at boundaries where data can change or where an API contract requires a mandatory element.

## 16. Do Not Rely on hasNext Then next When Multiple Threads Share a Scanner

The pattern:

~~~java
if (scanner.hasNext()) {
    String token = scanner.next();
}
~~~

is designed for a single sequential thread of control. Scanner is not thread-safe; do not share one instance across multiple threads reading concurrently. Another thread can consume data between the check operation and the read operation, invalidating the assumption that "the token just checked still exists."

Choose one of these directions:

- A single thread owns Scanner and distributes read data to workers.
- Synchronize both checking and consuming operations on the same lock if sharing is genuinely necessary.
- Use appropriate I/O APIs or producer-consumer structures when asynchronous reading is needed.

Do not synchronize only `next()` while leaving `hasNext()` outside the lock. Both operations must belong to the same coordination region if the check-then-read assumption is to hold.

## 17. Complete Example: Reading a File to EOF and Reporting Data Errors

The following example reads a file line by line, parses an integer on each line, and continues past malformed lines:

~~~java
import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.util.Scanner;

public class ReadNumbers {

    public static void main(String[] args) {
        Scanner scanner = null;

        try {
            scanner = new Scanner(
                new File("numbers.txt"),
                "UTF-8"
            );

            int lineNumber = 0;
            long total = 0;

            while (scanner.hasNextLine()) {
                String line = scanner.nextLine();
                lineNumber++;

                String trimmed = line.trim();

                if (trimmed.length() == 0) {
                    continue;
                }

                try {
                    int value = Integer.parseInt(trimmed);
                    total += value;
                } catch (NumberFormatException e) {
                    System.err.println(
                        "Dong " + lineNumber + " khong phai so nguyen"
                    );
                }
            }

            IOException readProblem = scanner.ioException();
            if (readProblem != null) {
                throw new IllegalStateException(
                    "Loi khi doc file",
                    readProblem
                );
            }

            System.out.println("Total: " + total);

        } catch (FileNotFoundException e) {
            System.err.println("Khong tim thay file numbers.txt");
        } finally {
            if (scanner != null) {
                scanner.close();
            }
        }
    }
}
~~~

Design of the example:

- `hasNextLine()` determines whether another line remains to read, including empty lines.
- `nextLine()` consumes exactly one line.
- Empty lines are handled according to their own policy.
- `Integer.parseInt()` separates valid from invalid numeric data.
- `NumberFormatException` is handled at each line boundary.
- `ioException()` is checked to detect I/O errors that could cause Scanner to terminate early.
- `finally` closes Scanner because this method owns the file scanner.

Do not use `nextInt()` for a line-based example if errors must be reported per line. Reading the whole line and parsing preserves record boundaries and makes validation easy to extend.

## 18. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Calling `next()` after EOF | `NoSuchElementException` | Check `hasNext()` |
| Calling `nextLine()` after running out of lines | `NoSuchElementException` | Check `hasNextLine()` |
| Thinking an empty line is EOF | Loses valid empty records | Use `hasNextLine()` when lines must be read |
| Thinking `hasNext()` checks for lines | Fails to properly detect empty lines | Use `hasNextLine()` |
| Calling `nextInt()` on a bad token | `InputMismatchException` | Use `hasNextInt()` or handle the bad token |
| Catching `NoSuchElementException` before `InputMismatchException` | Specific catch branch fails to compile | Catch subclass before superclass |
| Not consuming the bad token | Repeats the exact same error | Use `next()` to skip or stop |
| Calling `nextLine()` right after `nextInt()` | Gets remainder of the line, usually empty string | Consume newline or read line and parse |
| Thinking `hasNext()` false always means whole-source EOF | May overlook remaining whitespace/empty lines | Choose token or line API matching the goal |
| Using Scanner after `close()` | `IllegalStateException` | Manage resource lifecycle and ownership |
| Not checking `ioException()` | Ignores source read errors | Check after scanning when integrity matters |
| Using Scanner from multiple threads | Race between check and read operations | One thread owns it or synchronize entire operation |
| Closing Scanner wrapping `System.in` too early | Other parts lose ability to read stdin | Let the application owner decide when to close |

## 19. Self-Check Exercises

### Exercise 1 — Out of Tokens

A Scanner is created from the string `"Java"`. What happens when calling `next()` twice in a row?

**Answer:** The first call returns `"Java"`. The second throws `NoSuchElementException` because no token remains.

### Exercise 2 — Checking EOF

If you want to read tokens until the end of the source without using exceptions as the loop-termination condition, which pattern should you use?

**Answer:** `while (scanner.hasNext()) { String token = scanner.next(); }`.

### Exercise 3 — Empty Lines

Scanner reads the string `"first\n\nthird"`. Does `hasNextLine()` recognize the empty line in the middle?

**Answer:** Yes. It returns true for the empty line; `nextLine()` returns an empty string.

### Exercise 4 — Wrong Numeric Type

`nextInt()` encounters token `"twelve"`. Which exception is thrown and is the token consumed?

**Answer:** `InputMismatchException` is thrown; the token remains at the current position until consumed or handled.

### Exercise 5 — Exception Relationship

Is `InputMismatchException` a subclass of `NoSuchElementException`?

**Answer:** Yes. When catching separately, `InputMismatchException` must be caught before `NoSuchElementException`.

### Exercise 6 — nextInt and nextLine

After `nextInt()`, `nextLine()` returns an empty string. Is this necessarily EOF?

**Answer:** No. `nextLine()` may just be consuming the remainder of the line containing the integer. Subsequent lines still exist.

### Exercise 7 — Closed Scanner

Calling `hasNext()` after `scanner.close()` typically causes which exception?

**Answer:** `IllegalStateException`, because Scanner is closed; this is not an EOF state.

### Exercise 8 — Source Errors

Why is it necessary to check `scanner.ioException()` after reading a source that can encounter I/O errors?

**Answer:** Scanner can treat an IOException from the source as end of input. Checking `ioException()` distinguishes normal EOF from a recorded read error.

## 20. Takeaways When Applying in Modern Java

**`NoSuchElementException` occurs when the program requests a token or line that no longer exists.** Use `hasNext()` before `next()`, `hasNextLine()` before `nextLine()`, and `hasNextInt()`/`hasNextLong()` before reading specific types. EOF is a normal source state; empty lines, wrongly typed tokens, and a closed Scanner are distinct situations.

`InputMismatchException` is a subclass of `NoSuchElementException`, but reports that a token exists while failing to match the type or exceeding range; the offending token has not been consumed. Catch the specific exception before the superclass if distinction is needed, or inspect the token and consume it with `next()` so the read loop progresses.

When reading by line, use `hasNextLine()` to preserve empty lines and avoid mistaking the remainder of a line after `nextInt()` for EOF. Manage Scanner ownership, do not share an instance across multiple threads, and check `ioException()` when the source can encounter I/O errors. These rules keep data-reading code predictable and remain appropriate in modern Java.
