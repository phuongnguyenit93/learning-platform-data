# Phối hợp nextInt với nextLine

## 1. Vì sao nextLine() thường trả về chuỗi rỗng?

Một tình huống phổ biến khi nhập dữ liệu bằng Scanner là đọc số bằng `nextInt()` rồi đọc tên bằng `nextLine()`. Người viết mong lần đọc thứ hai chờ người dùng nhập tên, nhưng chương trình lại nhận chuỗi rỗng ngay lập tức.

Nguyên nhân nằm ở cách hai phương thức tiêu thụ input:

- `nextInt()` đọc token tiếp theo có thể chuyển thành số nguyên. Nó không tiêu thụ phần còn lại của dòng.
- `nextLine()` đọc phần còn lại của dòng hiện tại, đến dấu kết thúc dòng, rồi chuyển vị trí đọc sang dòng kế tiếp.

Vì vậy, khi người dùng nhập số tuổi rồi nhấn Enter, sau `nextInt()` Scanner vẫn còn ở phần cuối của dòng tuổi. Lệnh `nextLine()` tiếp theo lấy phần còn lại của chính dòng đó. Nếu không có ký tự nào giữa số và dấu xuống dòng, kết quả là chuỗi rỗng.

Đây là hành vi đúng theo hợp đồng API của Scanner, không phải lỗi của Java.

## 2. Mô hình vị trí đọc của Scanner

Hãy xem input gồm hai dòng:

```text
25
Nguyen Van An
```

Sau khi gọi `nextInt()`, Scanner đã lấy token `25` nhưng chưa chuyển sang đọc nội dung của dòng kế tiếp. Dấu kết thúc dòng vẫn đánh dấu ranh giới mà `nextLine()` sẽ dùng.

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

Có thể hình dung Scanner duy trì vị trí trong nguồn và hai phương thức dùng hai quy tắc khác nhau để tiến vị trí:

- Các phương thức token như `nextInt()`, `next()` và `nextDouble()` bỏ qua delimiter ở trước token, sau đó đọc token.
- `nextLine()` không dùng delimiter để tìm token. Nó lấy toàn bộ phần còn lại đến hết dòng hiện tại.

Delimiter mặc định của Scanner là whitespace. Ký tự xuống dòng thuộc nhóm whitespace này, nhưng điều đó không khiến `nextInt()` tự tiêu thụ phần còn lại của dòng theo cách mà `nextLine()` cần.

## 3. Ví dụ lỗi thường gặp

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

Khi nhập:

```text
Tuoi: 25
Ho ten: Nguyen Van An
```

Chương trình có thể in:

```text
25 -
```

Dòng nhắc nhập họ tên xuất hiện, nhưng `nextLine()` đã đọc phần còn lại của dòng tuổi ngay khi người dùng nhấn Enter. Nó không đợi dòng tên mới.

Nếu input được cung cấp qua pipe, file hoặc test thay vì console, hiện tượng vẫn xảy ra vì nguyên nhân thuộc semantics của Scanner, không phụ thuộc giao diện nhập.

## 4. Cách 1: tiêu thụ phần còn lại của dòng sau nextInt()

Nếu hợp đồng input quy định tuổi nằm riêng trên một dòng và họ tên nằm ở dòng tiếp theo, hãy gọi thêm một lần `nextLine()` để bỏ phần còn lại của dòng tuổi:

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

Lần `nextLine()` đầu tiên chỉ làm nhiệm vụ tiêu thụ phần còn lại của dòng tuổi. Lần thứ hai đọc toàn bộ dòng họ tên, bao gồm khoảng trắng giữa các từ.

Đây là cách sửa ngắn gọn khi định dạng input đã rõ ràng: mỗi trường số nằm trên dòng riêng, sau đó trường văn bản nằm trên dòng kế tiếp.

## 5. Cách 1 chỉ đúng khi muốn bỏ toàn bộ phần còn lại của dòng

Lệnh `scanner.nextLine()` dùng để bỏ phần còn lại của dòng sẽ bỏ tất cả nội dung sau token số cho đến dấu kết thúc dòng. Nếu người dùng nhập thêm dữ liệu trên cùng dòng, phần đó cũng bị bỏ.

Ví dụ input:

```text
25 Nguyen Van An
```

Sau `nextInt()`, phần còn lại của dòng là ` Nguyen Van An`. Nếu gọi `nextLine()` chỉ để bỏ phần còn lại, tên sẽ bị loại bỏ cùng dòng đó.

Do đó, chỉ dùng mẫu “đọc số rồi gọi nextLine() để bỏ dòng” khi quy ước input bảo đảm dòng chứa số không có trường dữ liệu khác cần giữ.

Nếu tên có thể nằm cùng dòng với số, cần lấy phần còn lại thay vì bỏ nó.

## 6. Cách 2: lấy phần còn lại làm dữ liệu cùng dòng

Nếu người dùng có thể nhập tuổi và họ tên trên cùng một dòng, có thể dùng chính kết quả `nextLine()` sau `nextInt()`:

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

Kết quả:

```text
25 - Nguyen Van An
```

`nextLine()` trả về phần còn lại sau token tuổi. `trim()` loại bỏ khoảng trắng ở đầu và cuối phần tên.

Cách này phù hợp nếu định dạng input quy định số và phần văn bản nằm trên cùng một dòng. Nếu người dùng nhập số rồi Enter và nhập tên ở dòng sau, kết quả tên vẫn rỗng.

## 7. Hỗ trợ cả tên cùng dòng và tên ở dòng kế tiếp

Nếu ứng dụng cho phép cả hai kiểu nhập, có thể kiểm tra phần còn lại sau số:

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

Cách xử lý:

- Nếu phần còn lại sau số có nội dung, dùng nội dung đó làm tên.
- Nếu phần còn lại rỗng, thử đọc dòng tiếp theo.
- Nếu nguồn đã hết, báo thiếu tên.
- Sau khi đọc, kiểm tra tên có rỗng hay không.

Đây là một lựa chọn khi cần hỗ trợ cả hai định dạng. Tuy nhiên, nếu thiết kế input mới, nên quy định một định dạng duy nhất để người dùng và chương trình dễ hiểu hơn.

## 8. Cách 3: đọc toàn bộ theo dòng rồi parse số

Một cách rõ ràng hơn cho ứng dụng console là dùng `nextLine()` cho mọi trường, sau đó chuyển chuỗi số bằng `Integer.parseInt()`.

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

Với input:

```text
25
Nguyen Van An
```

Cả hai lần đọc đều lấy trọn một dòng. Không có thao tác token nào để lại dấu xuống dòng cho lần đọc tiếp theo.

Ưu điểm:

- Quy tắc đọc nhất quán: một lần gọi `nextLine()` tương ứng một dòng input.
- Tên, địa chỉ hoặc nội dung có khoảng trắng được giữ nguyên.
- Dễ kiểm tra chuỗi rỗng và thông báo lỗi theo từng trường.
- Dễ giới hạn độ dài và chuẩn hóa input trước khi parse.

Đổi lại, ứng dụng phải tự chuyển đổi chuỗi sang kiểu số và xử lý `NumberFormatException`.

## 9. Xử lý số không hợp lệ khi đọc theo dòng

`Integer.parseInt()` ném `NumberFormatException` nếu chuỗi rỗng, chứa ký tự không hợp lệ hoặc vượt miền giá trị của int.

Có thể tạo vòng lặp yêu cầu nhập lại:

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

Mỗi vòng lặp tiêu thụ đúng một dòng. Khi dòng sai, chương trình đã chuyển sang dòng kế tiếp nên không bị mắc kẹt tại cùng một token.

Trong chương trình thực tế, nên phân biệt EOF (người dùng kết thúc input) với dữ liệu sai. EOF không phải là một giá trị số sai để yêu cầu nhập lại vô hạn.

## 10. Nếu vẫn muốn dùng hasNextInt() để kiểm tra

Có thể kết hợp kiểm tra token bằng `hasNextInt()` với việc tiêu thụ dòng sai:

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

Nếu token đầu tiên của dòng không phải số nguyên, `hasNextInt()` trả về false và không tiêu thụ token đó. Gọi `nextLine()` sau đó sẽ bỏ toàn bộ dòng lỗi, giúp vòng lặp tiến sang dòng tiếp theo.

Mẫu này phù hợp khi mỗi dòng chỉ được phép chứa một số nguyên. Nếu muốn cho phép nhiều trường trên cùng dòng, cần parse phần còn lại theo một quy tắc cụ thể thay vì bỏ toàn bộ dòng.

Lưu ý: `hasNextInt()` tìm token kế tiếp và bỏ qua delimiter whitespace. Vì vậy, dòng trống không phải token riêng và có thể bị bỏ qua khi token số nằm ở dòng sau. Nếu dòng trống phải được xem là input không hợp lệ hoặc cần giữ chính xác ranh giới từng dòng, hãy dùng cách đọc line-first ở mục trước rồi parse từng chuỗi.

## 11. nextInt() không đọc cả dòng

Ví dụ:

```java
Scanner scanner = new Scanner("25 Nguyen Van An");

int age = scanner.nextInt();
String rest = scanner.nextLine();

System.out.println(age);  // 25
System.out.println(rest); // " Nguyen Van An"
```

Scanner đọc số nguyên như một token. Nó không tự chuyển phần còn lại thành tên, cũng không biết ranh giới trường nghiệp vụ.

Nếu muốn bỏ khoảng trắng ở đầu phần tên:

```java
String fullName = scanner.nextLine().trim();
```

Nếu cần giữ nguyên khoảng trắng để hiển thị hoặc xử lý chính xác, không gọi `trim()` tùy tiện. Hãy quyết định việc chuẩn hóa whitespace theo yêu cầu nghiệp vụ.

## 12. Delimiter và dấu xuống dòng không giống cách nextLine() đọc

Mặc định Scanner dùng whitespace làm delimiter cho thao tác token. Điều đó ảnh hưởng `nextInt()`, `next()` và các phương thức tương tự.

`nextLine()` lại tìm ranh giới dòng. Nó không đơn giản lấy token tiếp theo sau delimiter.

Ví dụ:

```text
Input: 25    Nguyen Van An\n
```

Sau `nextInt()`, phần còn lại có thể là `    Nguyen Van An`. `nextLine()` trả toàn bộ phần đó đến hết dòng.

Nếu delimiter được đổi bằng `useDelimiter()`, cách tách token thay đổi, nhưng `nextLine()` vẫn có nhiệm vụ đọc phần còn lại của dòng. Không nên thay delimiter chỉ để sửa lỗi nextInt/nextLine; hãy chọn đúng mô hình đọc token hoặc dòng.

## 13. Đọc nhiều số rồi mới đọc dòng văn bản

Nếu một dòng chỉ chứa nhiều token số và dòng sau chứa văn bản, cần tiêu thụ phần còn lại của dòng số sau khi đọc token cuối:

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

Sau hai lần đọc số, vị trí Scanner nằm sau token tuổi. Lần `nextLine()` đầu tiên tiêu thụ phần còn lại của dòng đó; lần tiếp theo lấy địa chỉ nguyên dòng, bao gồm khoảng trắng và dấu phẩy.

Nếu dữ liệu có thể chứa thêm trường sau tuổi trên cùng dòng, đừng bỏ dòng một cách mù quáng. Hãy đọc phần còn lại và parse các trường theo schema.

## 14. Khi nhiều trường nằm trên cùng một dòng

Nếu input là một bản ghi có số và tên trên cùng dòng, có thể đọc phần còn lại như một chuỗi:

```java
Scanner scanner = new Scanner("1001 25 Nguyen Van An");

int id = scanner.nextInt();
int age = scanner.nextInt();
String fullName = scanner.nextLine().trim();

System.out.println(id + " | " + age + " | " + fullName);
```

Kết quả:

```text
1001 | 25 | Nguyen Van An
```

Nếu tên có thể chứa khoảng trắng, không dùng thêm `next()` để đọc tên vì nó chỉ trả về một token. Dùng `nextLine()` để giữ phần còn lại của bản ghi.

Với file nhiều bản ghi, thường nên đọc từng dòng rồi parse từng bản ghi độc lập. Như vậy, lỗi một dòng không làm lệch ranh giới của các dòng tiếp theo.

## 15. Dùng Scanner riêng cho từng dòng để parse bản ghi

Có thể dùng Scanner ngoài để đọc dòng và Scanner trong để phân tích token của dòng đó:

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

Mỗi Scanner trong chỉ xử lý một dòng, nên phần còn lại của dòng không ảnh hưởng tới bản ghi kế tiếp.

Đây là cách tách ranh giới record rõ ràng. Với định dạng phức tạp có dấu nháy, escape hoặc delimiter nằm trong trường, cần parser phù hợp với grammar thay vì dựa vào một vài lời gọi Scanner.

## 16. Không tạo Scanner thứ hai trên System.in để né vấn đề

Một cách sửa sai thường gặp là tạo Scanner mới để đọc tên:

```java
Scanner numberScanner = new Scanner(System.in);
int age = numberScanner.nextInt();

Scanner nameScanner = new Scanner(System.in);
String name = nameScanner.nextLine();
```

Không nên làm như vậy. Nhiều Scanner cùng đọc một nguồn có thể buffer dữ liệu trước và tiêu thụ input của nhau. Scanner thứ hai có thể không nhìn thấy phần dữ liệu mà Scanner thứ nhất đã đọc vào buffer.

Hãy dùng một Scanner duy nhất cho một nguồn input và quản lý vị trí đọc qua các phương thức của cùng instance.

Nếu nhiều thành phần cần dữ liệu, một thành phần nên sở hữu Scanner, đọc và phân phối các giá trị đã phân tích cho phần còn lại của ứng dụng.

## 17. Xử lý EOF và exception khi đọc

Các phương thức đọc có thể ném exception nếu nguồn không còn dữ liệu:

| Trường hợp | Hành vi |
|---|---|
| Gọi `nextInt()` khi không còn token | `NoSuchElementException` |
| Token tồn tại nhưng không phải số nguyên phù hợp | `InputMismatchException` |
| Gọi `nextLine()` khi không còn dòng | `NoSuchElementException` |
| Gọi phương thức trên Scanner đã đóng | `IllegalStateException` |

Có thể dùng `hasNextInt()` hoặc `hasNextLine()` trước khi đọc để kiểm tra. Với console, các phương thức kiểm tra có thể chờ người dùng nhập thêm dữ liệu; với file hoặc String, chúng thường tiến tới kết quả ngay khi Scanner xác định được trạng thái nguồn.

Đừng coi EOF như một token lỗi cần bỏ qua rồi tiếp tục. Khi nguồn đã kết thúc, vòng lặp nhập phải dừng hoặc trả kết quả thiếu dữ liệu.

## 18. Chọn chiến lược theo định dạng input

| Định dạng | Chiến lược phù hợp |
|---|---|
| Tuổi ở một dòng, tên ở dòng kế tiếp | `nextInt()`, bỏ phần còn lại bằng `nextLine()`, rồi đọc tên |
| Tuổi và tên cùng một dòng | `nextInt()` rồi lấy phần còn lại bằng `nextLine()` |
| Có thể nhập tên cùng dòng hoặc dòng sau | Đọc phần còn lại; nếu rỗng thì đọc dòng tiếp theo |
| Mọi trường đều theo dòng | Chỉ dùng `nextLine()`, parse số từ chuỗi |
| Một dòng có nhiều trường | Đọc cả dòng rồi parse thành một record |
| File có nhiều bản ghi | Đọc từng dòng và parse từng dòng độc lập |
| Input có locale số đặc thù | Cấu hình locale hoặc parse theo format đã quy định |
| Dữ liệu phức tạp có quote/escape | Dùng parser theo grammar hoặc thư viện định dạng chuyên dụng |

Không có một cách đọc phù hợp với mọi input. Điều quan trọng là định nghĩa ranh giới trường và dòng trước khi chọn API.

## 19. Kiểm thử các trường hợp biên

Khi viết chương trình nhập liệu, hãy kiểm tra ít nhất các trường hợp:

| Input | Điều cần xác minh |
|---|---|
| `25\nLan\n` | nextLine sau nextInt trả phần còn lại rỗng; lần tiếp theo lấy Lan |
| `25 Lan Nguyen\n` | nextLine sau nextInt trả phần tên cùng dòng |
| `25   \nLan\n` | Phần còn lại có whitespace; trim có thể làm nó rỗng |
| `abc\nLan\n` | hasNextInt false; phải tiêu thụ dòng sai |
| `-1\nLan\n` | Parse thành công nhưng có thể không hợp lệ theo miền nghiệp vụ |
| `2147483648\nLan\n` | Vượt miền int và gây NumberFormatException/ InputMismatchException tùy cách parse |
| `25\n` | EOF trước khi có tên |
| `\n25\nLan\n` | Dòng tuổi rỗng cần được xử lý theo chính sách nhập |

Các test nên xác minh cả kết quả trả về và việc Scanner đã tiến tới đúng dòng tiếp theo. Chỉ kiểm tra rằng chương trình không ném exception là chưa đủ.

## 20. Các lỗi thường gặp và cách sửa

| Lỗi | Nguyên nhân | Cách sửa |
|---|---|---|
| `nextLine()` trả chuỗi rỗng sau `nextInt()` | Phần còn lại của dòng số là rỗng | Tiêu thụ dòng còn lại trước khi đọc dòng kế |
| Bỏ mất tên nhập cùng dòng | Gọi nextLine chỉ để bỏ toàn bộ phần còn lại | Dùng giá trị trả về làm tên nếu input cho phép cùng dòng |
| Gọi nextLine hai lần nhưng chỉ muốn một lần | Lần đầu tiêu thụ phần còn lại của dòng hiện tại | Xác định rõ input có một hay hai dòng |
| Dùng `next()` cho họ tên | next chỉ đọc một token | Dùng nextLine cho văn bản có khoảng trắng |
| hasNextInt false nhưng thử lại ngay | Token sai chưa bị tiêu thụ | Bỏ dòng sai bằng nextLine hoặc xử lý token |
| Tạo Scanner thứ hai trên System.in | Hai instance có thể buffer/tiêu thụ input của nhau | Dùng một Scanner cho nguồn |
| Gọi nextInt khi EOF | Không còn token | Kiểm tra hasNextInt hoặc xử lý NoSuchElementException |
| Giả định newline luôn là ký tự \n | Nguồn có thể dùng CRLF hoặc line separator khác | Dùng nextLine thay vì tự cắt chuỗi theo một ký tự |
| Dùng trim mà không có chủ đích | Có thể làm mất whitespace có ý nghĩa | Chuẩn hóa theo quy tắc nghiệp vụ |
| Đọc token và dòng không theo schema | Ranh giới trường bị lệch | Chọn line-first hoặc token-first nhất quán |

## 21. Bài thực hành

**Bối cảnh:** Xây chương trình console nhập hồ sơ người dùng gồm tuổi và họ tên. Người dùng có thể nhập mỗi trường trên một dòng hoặc nhập tuổi và tên trên cùng dòng.

### Bài A — Tái hiện lỗi

1. Tạo Scanner từ System.in.
2. Đọc tuổi bằng `nextInt()`.
3. Đọc tên bằng `nextLine()`.
4. Nhập tuổi rồi nhấn Enter, sau đó nhập tên.
5. Quan sát vì sao tên bị rỗng.

### Bài B — Tiêu thụ phần còn lại

1. Sau `nextInt()`, gọi `nextLine()` để tiêu thụ phần còn lại.
2. Gọi `nextLine()` lần nữa để đọc tên.
3. Kiểm thử input có tuổi và tên ở hai dòng.
4. Thử đưa tên lên cùng dòng và quan sát dữ liệu bị bỏ.
5. Nêu rõ hợp đồng input mà cách này yêu cầu.

### Bài C — Hỗ trợ tên cùng dòng

1. Đọc tuổi bằng `nextInt()`.
2. Lấy phần còn lại bằng `nextLine()`.
3. Nếu phần còn lại rỗng, đọc dòng tiếp theo.
4. Dùng trim và kiểm tra tên rỗng.
5. Kiểm thử cả hai định dạng cùng dòng và khác dòng.

### Bài D — Đọc theo dòng và parse

1. Dùng `nextLine()` đọc tuổi dưới dạng String.
2. Chuyển bằng `Integer.parseInt()`.
3. Bắt `NumberFormatException` và yêu cầu nhập lại.
4. Đọc họ tên bằng `nextLine()`.
5. Kiểm tra EOF, dòng rỗng và miền tuổi hợp lệ.

### Bài E — Kiểm thử input lỗi

1. Nhập chữ thay cho số.
2. Nhập số vượt miền int.
3. Nhập tuổi âm hoặc ngoài miền nghiệp vụ.
4. Nhập tuổi nhưng không có tên.
5. Xác minh chương trình luôn tiến tới dòng tiếp theo hoặc kết thúc có kiểm soát.

**Tiêu chí hoàn thành:** giải thích được vị trí đọc sau nextInt, dự đoán kết quả của nextLine, chọn đúng chiến lược theo định dạng input, xử lý token sai/EOF và giữ được họ tên có khoảng trắng.

## 22. Ghi nhớ trọng tâm

- `nextInt()` đọc một token số nguyên; nó không đọc toàn bộ dòng.
- `nextLine()` trả phần còn lại của dòng hiện tại và tiến qua dấu kết thúc dòng.
- Sau `nextInt()`, `nextLine()` thường trả chuỗi rỗng nếu số nằm cuối dòng.
- Nếu số và tên ở hai dòng, gọi một `nextLine()` để tiêu thụ phần còn lại của dòng số, rồi gọi lần nữa để lấy tên.
- Nếu số và tên cùng dòng, dùng kết quả `nextLine()` đầu tiên làm phần tên còn lại.
- Nếu cần hỗ trợ cả hai dạng, kiểm tra phần còn lại sau số; chỉ đọc dòng tiếp khi phần còn lại rỗng.
- Đọc toàn bộ theo dòng rồi parse số thường dễ kiểm soát validation và ranh giới record hơn.
- `hasNextInt()` false không tiêu thụ token sai; phải bỏ qua hoặc xử lý token để tránh lặp vô hạn.
- Không tạo nhiều Scanner cùng đọc System.in; dùng một instance có owner rõ ràng.
- Dùng `hasNextLine()` và xử lý EOF để tránh NoSuchElementException khi nguồn đã hết.
- Không dùng nextLine để bỏ phần còn lại nếu dòng đó còn chứa dữ liệu cần giữ.
- Chọn mô hình token-first hoặc line-first nhất quán theo định dạng input.

### Tài liệu tham khảo chuẩn

- [Java SE API — Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html)
- [Java SE API — Scanner.nextInt()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html#nextInt())
- [Java SE API — Scanner.nextLine()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html#nextLine())
- [Java SE API — Scanner.hasNextLine()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html#hasNextLine())
- [Java SE API — Integer.parseInt()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Integer.html#parseInt(java.lang.String))
- [Java SE API — InputMismatchException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/InputMismatchException.html)
