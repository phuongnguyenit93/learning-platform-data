# Mixing nextInt and nextLine Safely

## 1. Why Does nextLine() Often Return an Empty String?

A common situation when reading input with Scanner is reading a number using `nextInt()` and then reading a name using `nextLine()`. The author expects the second read to wait for the user to type a name, yet the program receives an empty string immediately.

The cause lies in how the two methods consume input:

- `nextInt()` reads the next token that can be converted to an integer. It does not consume the remainder of the line.
- `nextLine()` reads the remainder of the current line up to the line-termination marker, then moves the read position to the next line.

Therefore, when the user types an age and presses Enter, after `nextInt()` Scanner is still at the end of the age line. The next `nextLine()` statement takes the remainder of that very line. If there are no characters between the number and the newline, the result is an empty string.

This is correct behavior according to Scanner's API contract, not a Java bug.

## 2. Scanner's Read-Position Model

Consider an input consisting of two lines:

```text
25
Nguyen Van An
```

After calling `nextInt()`, Scanner has taken token `25` but has not moved on to read the content of the next line. The line terminator still marks the boundary that `nextLine()` will use.

```text
Input: 25\nNguyen Van An\n

Trước nextInt:
|2|5|\n|N|g|u|y|e|n| |V|a|n| |A|n|\n|
 ^ vị trí đọc

Sau nextInt():
|2|5|\n|N|g|u|y|e|n| |V|a|n| |A|n|\n|
     ^ vị trí đọc còn ở cuối token

Sau nextLine():
|2|5|\n|N|g|u|y|e|n| |V|a|n| |A|n|\n|
        ^ vị trí đọc đã sang đầu dòng tên
Kết quả nextLine() lần đầu: ""
```

You can picture Scanner maintaining a position in the source, with the two methods using two different rules to advance the position:

- Token methods such as `nextInt()`, `next()`, and `nextDouble()` skip delimiters before the token, then read the token.
- `nextLine()` does not use the delimiter to find a token. It takes the entire remainder up to the end of the current line.

Scanner's default delimiter is whitespace. The newline character belongs to this whitespace group, yet that does not make `nextInt()` automatically consume the remainder of the line in the way `nextLine()` expects.

## 3. Common Bug Example

```java
import java.util.Scanner;

public class InputBug {
    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in);

        System.out.print("Tuoi: ");
        int age = scanner.nextInt();

        System.out.print("Ho ten: ");
        String fullName = scanner.nextLine();

        System.out.println(age + " - " + fullName);
    }
}
```

When entering:

```text
Tuoi: 25
Ho ten: Nguyen Van An
```

The program may print:

```text
25 -
```

The prompt to enter the full name appears, but `nextLine()` already read the remainder of the age line as soon as the user pressed Enter. It does not wait for a new name line.

If input is supplied via a pipe, file, or test instead of the console, the phenomenon still occurs because the cause lies in Scanner's semantics, not the input interface.

## 4. Approach 1: Consume the Remainder of the Line After nextInt()

If the input contract specifies that age is on its own line and full name is on the next line, call `nextLine()` one extra time to discard the remainder of the age line:

```java
import java.util.Scanner;

public class ConsumeRemainder {
    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in);

        System.out.print("Tuoi: ");
        int age = scanner.nextInt();

        scanner.nextLine(); // Tiêu thụ phần còn lại của dòng tuổi.

        System.out.print("Ho ten: ");
        String fullName = scanner.nextLine();

        System.out.println(age + " - " + fullName);
    }
}
```

The first `nextLine()` only serves to consume the remainder of the age line. The second reads the entire full-name line, including spaces between words.

This is a concise fix when the input format is already clear: each numeric field is on its own line, followed by the text field on the next line.

## 5. Approach 1 Is Only Right When You Want to Discard the Entire Remainder of the Line

The `scanner.nextLine()` call used to discard the remainder of the line discards all content after the numeric token up to the line terminator. If the user types extra data on the same line, that part is discarded as well.

Example input:

```text
25 Nguyen Van An
```

After `nextInt()`, the remainder of the line is ` Nguyen Van An`. If `nextLine()` is called merely to discard the remainder, the name will be discarded along with that line.

Therefore, only use the "read number then call nextLine() to discard the line" pattern when the input convention guarantees the line containing the number has no other data fields to keep.

If the name can be on the same line as the number, retrieve the remainder instead of discarding it.

## 6. Approach 2: Take the Remainder as Same-Line Data

If the user can enter age and full name on the same line, you can use the result of `nextLine()` directly after `nextInt()`:

```java
import java.util.Scanner;

public class SameLineInput {
    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in);

        System.out.print("Tuoi va ho ten: ");
        int age = scanner.nextInt();
        String fullName = scanner.nextLine().trim();

        System.out.println(age + " - " + fullName);
    }
}
```

Input:

```text
25 Nguyen Van An
```

Output:

```text
25 - Nguyen Van An
```

`nextLine()` returns the remainder after the age token. `trim()` removes leading and trailing spaces from the name portion.

This approach fits if the input format specifies the number and text portion are on the same line. If the user enters a number, presses Enter, and enters the name on the next line, the name result is still empty.

## 7. Supporting Both Same-Line Names and Next-Line Names

If the application permits both entry styles, you can check the remainder after the number:

```java
import java.util.Scanner;

public class FlexibleInput {
    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in);

        System.out.print("Tuoi va ho ten: ");
        int age = scanner.nextInt();

        String remainder = scanner.nextLine().trim();
        String fullName;

        if (!remainder.isEmpty()) {
            fullName = remainder;
        } else if (scanner.hasNextLine()) {
            fullName = scanner.nextLine().trim();
        } else {
            throw new IllegalArgumentException("Thieu ho ten");
        }

        if (fullName.isEmpty()) {
            throw new IllegalArgumentException("Ho ten khong duoc rong");
        }

        System.out.println(age + " - " + fullName);
    }
}
```

How it works:

- If the remainder after the number has content, use that content as the name.
- If the remainder is empty, try reading the next line.
- If the source is exhausted, report missing full name.
- After reading, check whether the name is empty.

This is an option when both formats must be supported. However, when designing a new input format, specify a single format so it is easier for both users and the program to understand.

## 8. Approach 3: Read Everything by Line and Parse Numbers

A clearer approach for console applications is to use `nextLine()` for all fields, then convert numeric strings with `Integer.parseInt()`.

```java
import java.util.Scanner;

public class LineFirstInput {
    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in);

        System.out.print("Tuoi: ");
        String ageText = scanner.nextLine().trim();
        int age = Integer.parseInt(ageText);

        System.out.print("Ho ten: ");
        String fullName = scanner.nextLine().trim();

        System.out.println(age + " - " + fullName);
    }
}
```

Given the input:

```text
25
Nguyen Van An
```

Both reads take one full line. No token operation leaves a newline behind for the next read.

Advantages:

- Consistent reading rule: one `nextLine()` call corresponds to one line of input.
- Names, addresses, or content with spaces are preserved.
- Easy to check for empty strings and report per-field error messages.
- Easy to limit length and normalize input before parsing.

In exchange, the application must convert strings to numeric types itself and handle `NumberFormatException`.

## 9. Handling Invalid Numbers When Reading by Line

`Integer.parseInt()` throws `NumberFormatException` if the string is empty, contains invalid characters, or exceeds the int value range.

You can create a loop that prompts again:

```java
import java.util.Scanner;

public class ReadIntegerLine {
    private static int readAge(Scanner scanner) {
        while (scanner.hasNextLine()) {
            String text = scanner.nextLine().trim();

            try {
                int age = Integer.parseInt(text);

                if (age < 0 || age > 130) {
                    System.out.println("Tuoi phai tu 0 den 130.");
                    continue;
                }

                return age;
            } catch (NumberFormatException ex) {
                System.out.println("Hay nhap mot so nguyen hop le.");
            }
        }

        throw new IllegalStateException("Input da ket thuc.");
    }

    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in);

        int age = readAge(scanner);

        if (!scanner.hasNextLine()) {
            System.out.println("Chua co ho ten.");
            return;
        }

        String fullName = scanner.nextLine().trim();
        if (fullName.isEmpty()) {
            System.out.println("Ho ten khong duoc rong.");
            return;
        }

        System.out.println(age + " - " + fullName);
    }
}
```

Each iteration consumes exactly one line. When a line is wrong, the program has already moved to the next line so it does not get stuck on the same token.

In real programs, distinguish EOF (the user ending input) from invalid data. EOF is not an invalid numeric value to re-prompt endlessly on.

## 10. If You Still Want to Use hasNextInt() for Validation

You can combine token validation via `hasNextInt()` with consuming the bad line:

```java
import java.util.Scanner;

public class TokenValidation {
    private static int readAge(Scanner scanner) {
        while (scanner.hasNextLine()) {
            if (scanner.hasNextInt()) {
                int age = scanner.nextInt();
                String remainder = scanner.nextLine().trim();
                if (!remainder.isEmpty()) {
                    System.out.println("Dong chi duoc chua mot so nguyen.");
                    continue;
                }
                return age;
            }

            String invalidLine = scanner.nextLine();
            System.out.println("Dong khong hop le: " + invalidLine);
        }

        throw new IllegalStateException("Khong con input.");
    }
}
```

If the first token of the line is not an integer, `hasNextInt()` returns false and does not consume that token. Calling `nextLine()` afterward discards the entire bad line, allowing the loop to advance to the next line.

This pattern fits when each line is only allowed to contain one integer. If you want to allow multiple fields on the same line, parse the remainder according to a specific rule rather than discarding the entire line.

Note: `hasNextInt()` searches for the next token and skips whitespace delimiters. Therefore, a blank line is not a separate token and can be skipped over when the numeric token is on a subsequent line. If blank lines must be treated as invalid input or exact line boundaries must be preserved, use the line-first reading approach from the previous section and parse each string.

## 11. nextInt() Does Not Read the Entire Line

Example:

```java
Scanner scanner = new Scanner("25 Nguyen Van An");

int age = scanner.nextInt();
String rest = scanner.nextLine();

System.out.println(age);  // 25
System.out.println(rest); // " Nguyen Van An"
```

Scanner reads the integer as a token. It does not automatically turn the remainder into a name, nor does it know business field boundaries.

If you want to strip leading spaces from the name portion:

```java
String fullName = scanner.nextLine().trim();
```

If spaces must be preserved for display or exact processing, do not call `trim()` arbitrarily. Decide whitespace normalization according to business requirements.

## 12. Delimiters and Newlines Do Not Match How nextLine() Reads

By default, Scanner uses whitespace as the delimiter for token operations. That affects `nextInt()`, `next()`, and similar methods.

`nextLine()` instead searches for line boundaries. It does not simply take the next token after a delimiter.

Example:

```text
Input: 25    Nguyen Van An\n
```

After `nextInt()`, the remainder may be `    Nguyen Van An`. `nextLine()` returns that entire remainder up to the end of the line.

If the delimiter is changed via `useDelimiter()`, token splitting changes, yet `nextLine()` still has the responsibility of reading the remainder of the line. Do not change the delimiter merely to work around a nextInt/nextLine bug; choose the proper token or line reading model.

## 13. Reading Multiple Numbers Before Reading a Text Line

If one line contains only multiple numeric tokens and the next line contains text, consume the remainder of the number line after reading the last token:

```java
Scanner scanner = new Scanner(System.in);

System.out.print("Ma va tuoi: ");
int id = scanner.nextInt();
int age = scanner.nextInt();

scanner.nextLine(); // Bỏ phần còn lại của dòng chứa id và age.

System.out.print("Dia chi: ");
String address = scanner.nextLine();
```

Input:

```text
1001 25
12 Nguyen Trai, Quan 1
```

After two numeric reads, Scanner's position sits after the age token. The first `nextLine()` consumes the remainder of that line; the next one gets the full address line, including spaces and commas.

If the data could contain additional fields after age on the same line, do not blindly discard the line. Read the remainder and parse the fields according to the schema.

## 14. When Multiple Fields Are on the Same Line

If the input is a record with numbers and a name on the same line, you can read the remainder as one string:

```java
Scanner scanner = new Scanner("1001 25 Nguyen Van An");

int id = scanner.nextInt();
int age = scanner.nextInt();
String fullName = scanner.nextLine().trim();

System.out.println(id + " | " + age + " | " + fullName);
```

Output:

```text
1001 | 25 | Nguyen Van An
```

If the name can contain spaces, do not use another `next()` to read the name because it only returns one token. Use `nextLine()` to keep the remainder of the record.

For multi-record files, it is usually better to read each line and parse each record independently. That way, an error on one line does not shift the boundaries of subsequent lines.

## 15. Using a Separate Scanner per Line to Parse Records

You can use an outer Scanner to read lines and an inner Scanner to parse tokens of that line:

```java
import java.util.Scanner;

public class ParseRecords {
    public static void main(String[] args) {
        String input = "1001 25 Nguyen Van An\n1002 31 Tran Thi Binh";

        try (Scanner fileScanner = new Scanner(input)) {
            while (fileScanner.hasNextLine()) {
                String line = fileScanner.nextLine();

                try (Scanner row = new Scanner(line)) {
                    int id = row.nextInt();
                    int age = row.nextInt();
                    String fullName = row.nextLine().trim();

                    System.out.println(
                            id + " | " + age + " | " + fullName);
                }
            }
        }
    }
}
```

Each inner Scanner only processes one line, so the remainder of a line does not affect the next record.

This provides clear record boundaries. For complex formats with quotation marks, escapes, or delimiters inside fields, use a parser suited to the grammar rather than relying on a few Scanner calls.

## 16. Do Not Create a Second Scanner on System.in to Evade the Issue

A common mistaken fix is creating a new Scanner to read the name:

```java
Scanner numberScanner = new Scanner(System.in);
int age = numberScanner.nextInt();

Scanner nameScanner = new Scanner(System.in);
String name = nameScanner.nextLine();
```

Do not do this. Multiple Scanners reading the same source can buffer data ahead and consume each other's input. The second Scanner may not see data that the first Scanner has already read into its buffer.

Use a single Scanner for one input source and manage the read position through methods on the same instance.

If multiple components need data, one component should own Scanner, read, and distribute parsed values to the rest of the application.

## 17. Handling EOF and Exceptions When Reading

Reading methods can throw exceptions if the source has no data left:

| Case | Behavior |
|---|---|
| Calling `nextInt()` when no token remains | `NoSuchElementException` |
| Token exists but is not a valid integer | `InputMismatchException` |
| Calling `nextLine()` when no line remains | `NoSuchElementException` |
| Calling methods on a closed Scanner | `IllegalStateException` |

You can use `hasNextInt()` or `hasNextLine()` before reading to check. With the console, checking methods may wait for the user to enter more data; with files or Strings, they usually proceed to a result as soon as Scanner determines the source state.

Do not treat EOF as an invalid token to skip and continue. Once the source has ended, the input loop must stop or return a missing-data result.

## 18. Choosing a Strategy by Input Format

| Format | Suitable strategy |
|---|---|
| Age on one line, name on the next line | `nextInt()`, discard the remainder with `nextLine()`, then read name |
| Age and name on the same line | `nextInt()`, then get the remainder with `nextLine()` |
| Name may be entered on the same line or next line | Read remainder; if empty, read the next line |
| Every field is line-based | Use only `nextLine()`, parse numbers from strings |
| One line has multiple fields | Read the whole line and parse into one record |
| File with multiple records | Read line by line and parse each line independently |
| Input with a specific numeric locale | Configure locale or parse according to the specified format |
| Complex data with quotes/escapes | Use a grammar-based parser or specialized format library |

No single reading approach fits every input. What matters is defining field and line boundaries before choosing the API.

## 19. Testing Edge Cases

When writing an input-reading program, test at least these cases:

| Input | What to verify |
|---|---|
| `25\nLan\n` | nextLine after nextInt returns empty remainder; next call gets Lan |
| `25 Lan Nguyen\n` | nextLine after nextInt returns the same-line name portion |
| `25   \nLan\n` | Remainder has whitespace; trim can make it empty |
| `abc\nLan\n` | hasNextInt is false; must consume the bad line |
| `-1\nLan\n` | Parses successfully but may be invalid under business domain |
| `2147483648\nLan\n` | Exceeds int range and causes NumberFormatException/ InputMismatchException depending on parse method |
| `25\n` | EOF before name |
| `\n25\nLan\n` | Empty age line must be handled per input policy |

Tests should verify both the returned results and that Scanner has advanced to the right next line. Simply verifying that the program does not throw an exception is not enough.

## 20. Common Mistakes and Fixes

| Mistake | Cause | Fix |
|---|---|---|
| `nextLine()` returns empty string after `nextInt()` | Remainder of the number line is empty | Consume the remaining line before reading the next line |
| Losing a name entered on the same line | Calling nextLine only to discard the entire remainder | Use the returned value as the name if input permits same-line |
| Calling nextLine twice when only intending once | First call consumes the remainder of the current line | Clarify whether input spans one or two lines |
| Using `next()` for full name | next only reads one token | Use nextLine for text with spaces |
| hasNextInt is false and immediately retrying | Bad token has not been consumed | Discard bad line with nextLine or handle the token |
| Creating a second Scanner on System.in | Two instances can buffer/consume each other's input | Use one Scanner for the source |
| Calling nextInt at EOF | No token remains | Check hasNextInt or handle NoSuchElementException |
| Assuming newline is always `\n` | Source may use CRLF or another line separator | Use nextLine instead of splitting strings by a single character |
| Using trim unintentionally | Can remove meaningful whitespace | Normalize according to business rules |
| Reading tokens and lines out of sync with schema | Field boundaries become shifted | Consistently choose line-first or token-first |

## 21. Practice Exercises

**Scenario:** Build a console program to enter user profiles consisting of age and full name. The user may enter each field on a separate line or enter age and name on the same line.

### Exercise A — Reproducing the Bug

1. Create a Scanner from System.in.
2. Read age using `nextInt()`.
3. Read name using `nextLine()`.
4. Enter age, press Enter, then enter name.
5. Observe why the name is empty.

### Exercise B — Consuming the Remainder

1. After `nextInt()`, call `nextLine()` to consume the remainder.
2. Call `nextLine()` again to read the name.
3. Test input with age and name on two lines.
4. Try putting the name on the same line and observe the discarded data.
5. State the input contract that this approach requires.

### Exercise C — Supporting Same-Line Names

1. Read age using `nextInt()`.
2. Get the remainder using `nextLine()`.
3. If the remainder is empty, read the next line.
4. Use trim and check for empty names.
5. Test both same-line and different-line formats.

### Exercise D — Reading by Line and Parsing

1. Use `nextLine()` to read age as a String.
2. Convert using `Integer.parseInt()`.
3. Catch `NumberFormatException` and prompt again.
4. Read full name using `nextLine()`.
5. Check EOF, blank lines, and valid age range.

### Exercise E — Testing Invalid Input

1. Enter letters instead of a number.
2. Enter a number exceeding the int range.
3. Enter a negative age or one outside business range.
4. Enter age with no name.
5. Verify the program always advances to the next line or terminates cleanly.

**Completion criteria:** explain the read position after nextInt, predict nextLine results, choose the right strategy per input format, handle bad tokens/EOF, and preserve full names containing spaces.

## 22. Key Takeaways

- `nextInt()` reads an integer token; it does not read the entire line.
- `nextLine()` returns the remainder of the current line and advances past the line terminator.
- After `nextInt()`, `nextLine()` often returns an empty string if the number is at the end of the line.
- If number and name are on two lines, call one `nextLine()` to consume the remainder of the number line, then call again to get the name.
- If number and name are on the same line, use the first `nextLine()` result as the remainder name portion.
- If both forms must be supported, inspect the remainder after the number; only read the next line when the remainder is empty.
- Reading everything by line and then parsing numbers usually makes validation and record boundaries easier to control.
- `hasNextInt()` being false does not consume the bad token; skip or handle the token to avoid an infinite loop.
- Do not create multiple Scanners reading System.in concurrently; use one instance with a clear owner.
- Use `hasNextLine()` and handle EOF to avoid NoSuchElementException when the source is exhausted.
- Do not use nextLine to discard the remainder if that line still contains data to keep.
- Choose the token-first or line-first model consistently according to the input format.

### Standard References

- [Java SE API — Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html)
- [Java SE API — Scanner.nextInt()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html#nextInt())
- [Java SE API — Scanner.nextLine()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html#nextLine())
- [Java SE API — Scanner.hasNextLine()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html#hasNextLine())
- [Java SE API — Integer.parseInt()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Integer.html#parseInt(java.lang.String))
- [Java SE API — InputMismatchException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/InputMismatchException.html)
