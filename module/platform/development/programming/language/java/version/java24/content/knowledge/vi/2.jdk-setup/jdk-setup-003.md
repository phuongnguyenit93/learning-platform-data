# Cấu hình JAVA_HOME, PATH và xác nhận `java` cùng `javac` thuộc JDK 24

## Mục tiêu

Sau bài học, bạn có thể:

1. Phân biệt thư mục cài đặt JDK (`JAVA_HOME`) với danh sách thư mục tìm lệnh (`PATH`).
2. Cấu hình JDK 24 cho terminal trên Windows, macOS hoặc Linux.
3. Xác minh **cả `java` (chạy chương trình) và `javac` (biên dịch)** đều được gọi từ đúng JDK 24, kể cả khi máy cài nhiều phiên bản Java.
4. Xử lý những lỗi thường gặp khi terminal, IDE và công cụ build chọn phiên bản JDK khác nhau.

> **Bối cảnh phiên bản (tháng 11/2026):** JDK 24 phát hành tháng 3/2025, là bản **non-LTS**; Oracle đã kết thúc chu kỳ cập nhật thông thường cho nhánh 24 vào tháng 9/2025. Bài này dùng JDK 24 khi cần học tập, thử nghiệm hoặc tái hiện môi trường của dự án yêu cầu đúng phiên bản. Với dự án sản xuất mới, hãy chọn một nhánh LTS còn được nhà cung cấp hỗ trợ, chẳng hạn JDK 25, và tham khảo chính sách cập nhật bảo mật của bản phân phối. Cách cấu hình và kiểm tra dưới đây vẫn áp dụng cho JDK hiện đại; chỉ giá trị phiên bản và đường dẫn cài đặt cần thay đổi.

## 1. Hiểu đúng `JAVA_HOME`, `PATH` và hai lệnh Java

| Thành phần | Vai trò | Giá trị mong đợi khi dùng JDK 24 |
|---|---|---|
| `JAVA_HOME` | Biến môi trường trỏ đến **thư mục gốc** của bộ JDK; thường được công cụ build và IDE sử dụng. | Ví dụ `C:\Program Files\Java\jdk-24` hoặc `/opt/jdk-24`; **không** thêm `bin`. |
| `PATH` | Danh sách thư mục được hệ điều hành hoặc shell tìm lần lượt khi gõ tên lệnh. | Có thư mục `bin` của JDK 24, được ưu tiên trước các bản Java khác khi cần dùng JDK 24 trong terminal. |
| `java` | Java launcher để chạy chương trình trên JVM. | `java --version` cho biết phiên bản **24**. |
| `javac` | Trình biên dịch mã nguồn Java, có trong JDK đầy đủ. | `javac --version` cho biết phiên bản **24**. |

Ví dụ, nếu `JAVA_HOME=/opt/jdk-24` thì hai tệp thực thi nằm trong `/opt/jdk-24/bin/java` và `/opt/jdk-24/bin/javac`. Trên Windows, chúng tương ứng với `bin\java.exe` và `bin\javac.exe`.

**Điểm dễ nhầm:** đặt `JAVA_HOME` **không tự động** buộc terminal sử dụng JDK đó. Lệnh `java` và `javac` được tìm theo `PATH` (hoặc cơ chế chọn phiên bản của công cụ quản lý Java). Vì thế, phải kiểm tra cả giá trị biến, phiên bản **và** đường dẫn lệnh thực tế.

Trước khi cấu hình, cần cài **bộ JDK 24 đầy đủ** phù hợp hệ điều hành và kiến trúc CPU. Hãy xác nhận thư mục cài đặt có cả `bin/java` và `bin/javac` (Windows: `.exe`). Một runtime được đóng gói tối giản bằng `jlink` có thể chạy ứng dụng nhưng không có trình biên dịch.

## 2. Windows 10/11: cấu hình bền vững bằng Environment Variables

Ví dụ sau giả sử JDK được cài trong `C:\Program Files\Java\jdk-24`. **Đây là đường dẫn minh họa của một bản phân phối**, không phải vị trí bắt buộc: thư mục của Eclipse Temurin, Microsoft OpenJDK hoặc nhà cung cấp khác có thể khác. Hãy mở File Explorer để xác định chính xác vị trí đã cài.

1. Kiểm tra tồn tại `C:\Program Files\Java\jdk-24\bin\java.exe` và `C:\Program Files\Java\jdk-24\bin\javac.exe`.
2. Mở Start, tìm **Edit environment variables for your account** (hoặc mở **System Properties → Advanced → Environment Variables**).
3. Trong **User variables** (chỉ tài khoản hiện tại), tạo/sửa biến `JAVA_HOME` bằng **đường dẫn thư mục gốc JDK**, ví dụ `C:\Program Files\Java\jdk-24`. Khi muốn áp dụng toàn máy, quản trị viên có thể cấu hình ở **System variables**.
4. Chọn biến `Path` tương ứng → **Edit** → thêm một dòng `%JAVA_HOME%\bin`. Nếu các mục Java cũ, ví dụ một JDK khác hoặc `Oracle\Java\javapath`, được tìm thấy trước, hãy điều chỉnh thứ tự ưu tiên thích hợp trong `Path`. Lưu ý Windows ghép `Path` hệ thống với `Path` người dùng, nên thứ tự ở một danh sách đơn lẻ chưa chắc quyết định toàn bộ thứ tự tìm kiếm.
5. Nhấn **OK** để lưu tất cả hộp thoại; **mở cửa sổ PowerShell/CMD mới** trước khi kiểm tra. Terminal đã mở trước khi thay đổi có thể vẫn giữ môi trường cũ.

Trong **PowerShell** mới, chạy:

```powershell
# Đường dẫn JDK đã khai báo và sự hiện diện của hai tệp thực thi
$env:JAVA_HOME
Test-Path "$env:JAVA_HOME\bin\java.exe"
Test-Path "$env:JAVA_HOME\bin\javac.exe"

# Kiểm tra chính xác JDK nằm trong JAVA_HOME
& "$env:JAVA_HOME\bin\java.exe" --version
& "$env:JAVA_HOME\bin\javac.exe" --version

# Kiểm tra các đường dẫn được tìm theo PATH (dòng đầu có ưu tiên cao nhất)
where.exe java
where.exe javac

# Kiểm tra các lệnh mà terminal thực sự gọi
java --version
javac --version
```

Hai lệnh `Test-Path` phải cho kết quả `True`. Với mục tiêu dùng JDK 24 từ terminal, dòng đầu của `where.exe java` và `where.exe javac` nên trỏ đến `bin` của cùng JDK 24; hai lệnh `--version` cũng phải cùng báo nhánh 24. Nếu kết quả không trùng, đọc phần xử lý lỗi ở cuối bài.

Với **CMD**, các lệnh kiểm tra tương ứng là:

```bat
echo %JAVA_HOME%
where java
where javac
java --version
javac --version
```

Nếu chỉ muốn thử cấu hình trong **một phiên PowerShell**, không thay đổi thiết lập lâu dài, có thể chạy:

```powershell
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-24'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
java --version
javac --version
```

Các lệnh `$env:` trên chỉ ảnh hưởng tiến trình PowerShell hiện tại và tiến trình con của nó. Để thiết lập lâu dài, sử dụng giao diện Environment Variables như hướng dẫn ở trên.

## 3. macOS: chọn đúng JDK bằng `/usr/libexec/java_home`

Với các bộ JDK được hệ thống macOS nhận diện, `/usr/libexec/java_home` giúp tìm đúng thư mục gốc, tránh đoán đường dẫn theo nhà cung cấp.

Đầu tiên, xem các JDK hiện có:

```bash
/usr/libexec/java_home -V
```

Tìm JDK 24 trong danh sách, rồi cấu hình cho phiên terminal hiện tại (macOS thường dùng shell `zsh`):

```bash
export JAVA_HOME="$(/usr/libexec/java_home -v 24)"
export PATH="$JAVA_HOME/bin:$PATH"

printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
test -x "$JAVA_HOME/bin/java" && echo "Co java"
test -x "$JAVA_HOME/bin/javac" && echo "Co javac"

command -v java
command -v javac
java --version
javac --version
```

Nếu `/usr/libexec/java_home -v 24` không tìm thấy bản cài đặt phù hợp, hãy cài JDK 24 đúng kiến trúc, kiểm tra lại danh sách `-V` và **không tiếp tục với giá trị `JAVA_HOME` chưa được xác minh**.

Để cấu hình tự áp dụng cho những phiên **zsh tương tác** mới, thêm hai dòng `export` vào tệp `~/.zshrc`:

```bash
export JAVA_HOME="$(/usr/libexec/java_home -v 24)"
export PATH="$JAVA_HOME/bin:$PATH"
```

Mở terminal mới (hoặc chạy `source ~/.zshrc`), rồi kiểm tra lại. Nếu bạn dùng bash hay công cụ quản lý phiên bản JDK, hãy đặt cấu hình trong tệp khởi động phù hợp với shell/công cụ đó.

**Vì sao cần kiểm tra đường dẫn?** macOS có thể cung cấp lệnh `/usr/bin/java` dưới dạng bộ chuyển tiếp đến một JDK đã cài. Khi muốn phiên terminal ưu tiên JDK 24 theo `PATH`, kết quả `command -v java` và `command -v javac` nên là các tệp trong `$JAVA_HOME/bin`. Lệnh chạy trực tiếp qua `"$JAVA_HOME/bin/java" --version` và `"$JAVA_HOME/bin/javac" --version` giúp đối chiếu khi gặp bộ chuyển tiếp.

## 4. Linux: chỉ định thư mục JDK và kiểm tra symbolic link

Trên Linux, JDK có thể nằm ở `/usr/lib/jvm/...` nếu được cài bằng trình quản lý gói, hoặc `/opt/jdk-24` nếu bạn tự giải nén bản phân phối. **Thay đường dẫn minh họa bên dưới bằng thư mục gốc thực tế của JDK 24 trên máy.**

Với bash/zsh, cấu hình cho phiên shell hiện tại:

```bash
export JAVA_HOME="/opt/jdk-24"
export PATH="$JAVA_HOME/bin:$PATH"

test -x "$JAVA_HOME/bin/java" && echo "Co java"
test -x "$JAVA_HOME/bin/javac" && echo "Co javac"

command -v java
command -v javac
java --version
javac --version
```

Để áp dụng cho các phiên shell tương tác mới, đưa hai dòng `export` vào `~/.bashrc` nếu dùng bash (hoặc `~/.zshrc` nếu dùng zsh), rồi mở terminal mới. Tệp khởi động được nạp có thể khác đối với login shell, CI hoặc dịch vụ hệ thống; trong những môi trường ấy, hãy khai báo biến tại cấu hình khởi chạy tương ứng.

Nhiều bản phân phối dùng symbolic link hoặc cơ chế `alternatives` để chọn Java mặc định. Kiểm tra đường dẫn sau khi giải liên kết:

```bash
readlink -f "$(command -v java)"
readlink -f "$(command -v javac)"
```

Lệnh `readlink -f` ở trên phù hợp với Linux dùng GNU coreutils. Nếu `java` và `javac` cùng báo phiên bản 24 nhưng hai đường dẫn thực nằm trong hai bộ JDK khác nhau, cần sửa lại cấu hình; trùng **số phiên bản** chưa đủ để khẳng định chúng thuộc **cùng một bộ cài**. Nếu muốn đổi Java mặc định ở mức hệ thống, hãy xem cấu hình `update-alternatives` (Debian/Ubuntu) hoặc `alternatives` (một số bản phân phối khác); đây là thiết lập riêng với `JAVA_HOME` của người dùng.

## 5. Quy trình xác minh nhất quán

Thực hiện đủ **ba lớp kiểm tra** sau mỗi lần cài đặt, chuyển JDK hoặc thay đổi `PATH`:

| Lớp kiểm tra | Cần xác nhận | Vì sao cần thiết |
|---|---|---|
| 1. Biến môi trường | `JAVA_HOME` trỏ đến **thư mục gốc JDK 24**; trong `bin` có cả `java` và `javac`. | Tránh lỗi công cụ build không tìm thấy JDK hoặc trỏ nhầm `bin`. |
| 2. Phiên bản | `java --version` **và** `javac --version` đều báo `24` hoặc `24.0.x`. | Tránh dùng runtime 24 nhưng compiler từ bản khác (hoặc ngược lại). |
| 3. Nguồn thực thi | Các lệnh đã phân giải trỏ về `bin` của **cùng bộ JDK 24**, có xét symbolic link trên Linux. | Tránh trường hợp hai bản phân phối khác nhau cùng có số phiên bản 24. |

Ví dụ kết quả phiên bản hợp lệ (chỉ minh họa; tên nhà cung cấp, bản vá và ngày build có thể khác):

```text
$ java --version
openjdk 24.0.2 2025-07-15
...

$ javac --version
javac 24.0.2
```

Trên macOS/Linux, có thể gọi đích danh hai tệp bên trong `JAVA_HOME` để so sánh với lệnh tìm qua `PATH`:

```bash
"$JAVA_HOME/bin/java" --version
"$JAVA_HOME/bin/javac" --version
java --version
javac --version
```

Trên Windows PowerShell, dùng toán tử gọi lệnh `&` và đường dẫn `.exe` như phần 2. Nếu hai cặp kết quả khác nhau, nguyên nhân thường nằm ở thứ tự `PATH`, bộ chuyển tiếp hoặc công cụ chọn JDK.

### Kiểm tra thêm bằng chương trình thực tế

Tạo tệp `VerifyJdk24.java`:

```java
public class VerifyJdk24 {
    public static void main(String[] args) {
        System.out.println("java.version = " + System.getProperty("java.version"));
        System.out.println("java.home    = " + System.getProperty("java.home"));
    }
}
```

Trong thư mục chứa tệp đó, chạy:

```bash
javac --release 24 VerifyJdk24.java
java VerifyJdk24
```

Kết quả cần có `java.version` bắt đầu bằng `24`; `java.home` cho biết thư mục runtime thực tế được dùng. Trình biên dịch JDK 24 hỗ trợ `--release 24` để biên dịch theo API/ngôn ngữ của bản phát hành 24. Nếu chỉ chạy được `java` mà không chạy được `javac`, môi trường chưa có đủ bộ công cụ phát triển Java.

> **Phạm vi xác minh:** Các lệnh trên chứng minh phiên terminal hiện tại sử dụng JDK 24. IDE, Maven, Gradle, CI hoặc terminal trong container có thể có cấu hình JDK riêng. Hãy kiểm tra **Project SDK**, **Gradle JVM**, **Maven toolchain**, **Gradle Java toolchain** hay cấu hình image/runner tương ứng nếu các môi trường ấy cho kết quả khác.

## 6. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể xảy ra | Cách xử lý |
|---|---|---|
| `java --version` là 24, `javac --version` là 21/25 hoặc không tìm thấy | `PATH` đang dùng compiler của JDK khác hoặc runtime thiếu trình biên dịch. | Kiểm tra đủ hai tệp trong `$JAVA_HOME/bin` (Windows: `%JAVA_HOME%\bin`), xem đường dẫn của cả hai lệnh rồi sửa thứ tự `PATH`. |
| `JAVA_HOME` được đặt thành `...\jdk-24\bin` | Giá trị biến trỏ sai cấp thư mục. | Đổi thành thư mục **gốc** `...\jdk-24`; chỉ thêm `bin` khi khai báo `PATH`. |
| `java`/ `javac` không tìm thấy dù có bộ JDK | Shell chưa nạp `PATH` mới, hoặc đường dẫn khai báo không tồn tại. | Xác minh tệp thực thi, mở terminal mới và kiểm tra giá trị/nguồn lệnh. |
| Windows vẫn dùng Java cũ | Mục `Path` khác được ưu tiên trước, gồm các mục Java ở `System Path` hoặc `Oracle\Java\javapath`. | Dùng `where.exe java`, `where.exe javac`; điều chỉnh thứ tự mục liên quan trong cấu hình môi trường thực tế. |
| macOS không nhận diện JDK 24 | JDK chưa được cài hoặc không xuất hiện trong danh sách của `java_home`. | Chạy `/usr/libexec/java_home -V`; cài bản phân phối tương thích rồi lấy lại đường dẫn bằng `-v 24`. |
| Linux dùng phiên bản khác qua `/usr/bin/java` | Symbolic link, `alternatives` hoặc trình quản lý phiên bản JDK chi phối lựa chọn. | Dùng `readlink -f` để lần đến đích; cấu hình lại `PATH` hoặc phiên bản mặc định theo cơ chế bạn đang dùng. |
| Terminal đúng 24 nhưng IDE/Gradle/Maven báo JDK khác | Công cụ có cấu hình JDK/toolchain riêng hoặc tiến trình đang giữ biến môi trường cũ. | Kiểm tra JDK của công cụ, khởi động lại IDE/terminal/daemon khi cần và chạy lại lệnh xác minh trong chính môi trường đó. |

Không nên sửa `PATH` bằng cách xóa hàng loạt các mục không liên quan hoặc ghi đè toàn bộ biến. Khi hệ thống cần chạy nhiều phiên bản Java, hãy lựa chọn JDK ở cấp dự án hoặc phiên shell để tránh ảnh hưởng các dự án khác.

## 7. Checklist hoàn thành

- [ ] Đã cài **JDK 24 đầy đủ** và biết thư mục gốc chính xác.
- [ ] `JAVA_HOME` trỏ đến thư mục gốc, **không** trỏ đến thư mục `bin`.
- [ ] `PATH` ưu tiên `bin` của JDK 24 trong môi trường cần sử dụng.
- [ ] `java --version` và `javac --version` cùng báo **24**.
- [ ] Đã kiểm tra đường dẫn thực thi và xác nhận hai lệnh thuộc cùng bộ JDK 24.
- [ ] (Tùy nhu cầu) Đã biên dịch và chạy `VerifyJdk24.java` thành công.

## Tài liệu tham khảo chính thức

- [Oracle — JDK 24 Installation Guide](https://docs.oracle.com/en/java/javase/24/install/): hướng dẫn cài đặt trên Windows, macOS và Linux.
- [Oracle — Installation of the JDK on macOS](https://docs.oracle.com/en/java/javase/24/install/installation-jdk-macos.html): cách dùng `/usr/libexec/java_home` để xác định phiên bản JDK.
- [Oracle — Installation of the JDK on Linux](https://docs.oracle.com/en/java/javase/24/install/installation-jdk-linux-platforms.html): thư mục cài đặt, symbolic link và cơ chế `alternatives`.
- [Microsoft Learn — Get started with Java on Windows](https://learn.microsoft.com/en-us/windows/dev-environment/java): cấu hình `JAVA_HOME`, `Path` và xác minh `java`/`javac`.
- [Inside Java — The Arrival of Java 24](https://inside.java/2025/03/18/the-arrival-of-java-24/): chu kỳ phát hành sáu tháng và mốc kết thúc cập nhật thông thường của JDK 24.
