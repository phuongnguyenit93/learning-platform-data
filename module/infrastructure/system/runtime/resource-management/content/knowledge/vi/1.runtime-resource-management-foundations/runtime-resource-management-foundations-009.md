# Thiết lập môi trường thực hành và ghi nhận phiên bản JDK

## Mục tiêu

Các bài thực hành về quản lý tài nguyên runtime chỉ có thể so sánh và tái lập khi biết chính xác JVM nào đang chạy chương trình. Cùng một ứng dụng có thể cho kết quả khác nhau về garbage collection, JIT, mức sử dụng bộ nhớ, số luồng hoặc khả năng quan sát nếu thay đổi phiên bản, nhà cung cấp hay cấu hình JDK.

Sau bài này, người học có thể:

- Chọn JDK theo baseline mà dự án hoặc môi trường đào tạo yêu cầu.
- Cài đặt và cấu hình **JAVA_HOME**, **PATH** trên Windows, Linux hoặc macOS.
- Kiểm tra riêng Java runtime, Java compiler và JDK đang được build tool sử dụng.
- Ghi lại phiên bản, nhà cung cấp, build, kiến trúc và đường dẫn JDK để người khác có thể tái lập môi trường.
- Xác minh JDK thực sự chạy bên trong ứng dụng hoặc container khi cần điều tra tài nguyên runtime.

## 1. Xác định JDK cần cài

JDK (Java Development Kit) là bộ công cụ phát triển Java. Thành phần thường dùng gồm:

- **java**: khởi chạy JVM và ứng dụng Java.
- **javac**: biên dịch mã nguồn Java.
- **jshell**: chạy thử biểu thức và đoạn mã Java tương tác.
- Các công cụ chẩn đoán như **jcmd**, **jstack**, **jmap**, **jstat** hoặc **jfr**, tùy bản phân phối và cách đóng gói.

JVM (Java Virtual Machine) là máy ảo thực thi bytecode. Phiên bản JVM mà ứng dụng sử dụng gắn với bản Java runtime thực tế được chọn khi khởi chạy. Một số môi trường triển khai chỉ chứa runtime image hoặc JRE tối giản, vì vậy không nhất thiết có **javac** và các công cụ chẩn đoán của JDK.

Trước khi cài đặt, hãy kiểm tra yêu cầu của dự án hoặc hướng dẫn môi trường thực hành. Xác định tối thiểu:

1. **Major version**: phiên bản chính mà mã nguồn, framework và build tool hỗ trợ.
2. **Nhà cung cấp và bản phân phối**: ví dụ bản OpenJDK do tổ chức hoặc nhà cung cấp được dự án chấp thuận phát hành.
3. **Bản cập nhật/build**: cần ghi đủ số phiên bản và build, không chỉ ghi “Java 21” hoặc một major version tương tự.
4. **Hệ điều hành và kiến trúc**: chẳng hạn Windows x64, Linux x64 hoặc macOS ARM64.
5. **Mục đích sử dụng**: máy phát triển và bài lab cần JDK đầy đủ; môi trường chạy ứng dụng có thể dùng runtime image nếu quy trình triển khai quy định như vậy.

Không tự chọn phiên bản mới nhất chỉ vì phiên bản đó có sẵn. Hãy theo baseline của dự án, khóa phiên bản trong cấu hình build hoặc image khi dự án có quy định, và thống nhất bản cập nhật giữa các thành viên. Nếu chưa có baseline, cần hỏi người phụ trách dự án trước khi dùng kết quả đo tài nguyên để so sánh giữa các máy.

## 2. Cài đặt JDK

Tải bộ cài từ nguồn phát hành chính thức của nhà cung cấp được tổ chức chấp thuận. Chọn đúng hệ điều hành, kiến trúc và loại gói. Với máy cá nhân, trình cài đặt của hệ điều hành thường đơn giản hơn; với môi trường tự động hoặc container, nên dùng gói và phiên bản được khóa rõ ràng.

Sau khi cài đặt, xác định thư mục gốc của JDK. Thư mục này thường chứa các thư mục con như **bin**, **conf**, **include** và **lib**. JAVA_HOME phải trỏ tới thư mục gốc đó, không trỏ trực tiếp vào **bin**.

Ví dụ cấu trúc:

~~~text
<jdk-home>/
  bin/
    java
    javac
    jcmd
  conf/
  include/
  lib/
~~~

Tên và tập hợp tệp thực tế có thể khác nhau giữa các bản phân phối. Không giả định mọi công cụ đều có mặt trong một runtime image rút gọn.

### Cài đặt trên Windows

Sau khi chạy bộ cài, mở một cửa sổ PowerShell mới. Đường dẫn dưới đây chỉ là ví dụ; thay bằng thư mục JDK thực tế trên máy:

~~~powershell
$env:JAVA_HOME = 'C:\Program Files\Eclipse Adoptium\jdk-21'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

java -version
javac -version
~~~

Hai lệnh gán trên chỉ có hiệu lực trong cửa sổ PowerShell hiện tại. Để cấu hình lâu dài, mở **Environment Variables** của Windows, tạo hoặc cập nhật biến người dùng **JAVA_HOME** với giá trị là thư mục gốc JDK, sau đó thêm **%JAVA_HOME%\bin** vào **Path**. Mở terminal mới để kiểm tra cấu hình đã được nạp.

Nếu máy có nhiều JDK, thứ tự các mục trong **Path** quyết định lệnh **java** và **javac** nào được tìm thấy trước. Kiểm tra các đường dẫn đang được phân giải:

~~~powershell
$env:JAVA_HOME
Get-Command java -All
Get-Command javac -All
where.exe java
where.exe javac
~~~

Không thay toàn bộ Path bằng một giá trị mới khi chỉ cần thêm JDK. Giữ lại các mục hiện có và chỉ điều chỉnh mục liên quan đến Java.

### Cài đặt trên Linux

Cài gói JDK phù hợp bằng trình quản lý gói của bản phân phối hoặc giải nén gói chính thức vào thư mục quản lý phần mềm của máy. Sau đó đặt biến môi trường trong phiên shell hiện tại:

~~~bash
export JAVA_HOME="/path/to/jdk"
export PATH="$JAVA_HOME/bin:$PATH"

java -version
javac -version
command -v java
command -v javac
~~~

Thay **/path/to/jdk** bằng đường dẫn thực tế. Để cấu hình cho các phiên đăng nhập sau, thêm các dòng export vào file cấu hình shell phù hợp với tài khoản, chẳng hạn **~/.bashrc** hoặc **~/.zshrc**, rồi mở terminal mới hoặc nạp lại file đó.

Trên Linux, có thể kiểm tra đường dẫn thực của lệnh được tìm thấy:

~~~bash
readlink -f "$(command -v java)"
readlink -f "$(command -v javac)"
~~~

Nếu hệ điều hành hỗ trợ cơ chế chọn Java mặc định, chẳng hạn **update-alternatives**, hãy kiểm tra cả lựa chọn đó và **JAVA_HOME**. Hai cơ chế có thể khiến terminal chọn một JDK khác với JDK mà người học dự định sử dụng.

### Cài đặt trên macOS

Cài đúng gói JDK cho kiến trúc máy. Có thể liệt kê các JDK mà macOS nhận diện bằng:

~~~bash
/usr/libexec/java_home -V
~~~

Để chọn một major version cụ thể trong phiên shell hiện tại, thay số **21** bằng phiên bản dự án yêu cầu:

~~~bash
export JAVA_HOME=$(/usr/libexec/java_home -v 21)
export PATH="$JAVA_HOME/bin:$PATH"

java -version
javac -version
~~~

Nếu máy dùng cả Apple Silicon và phần mềm x86_64 qua lớp tương thích, hãy ghi rõ kiến trúc JDK và kiến trúc tiến trình thực tế. Không chỉ dựa vào tên máy để kết luận kiến trúc của JVM.

## 3. Xác minh runtime và compiler

Sau khi cấu hình, kiểm tra tối thiểu ba thông tin:

~~~bash
java -version
javac -version
jshell --version
~~~

**java -version** cho biết runtime được gọi từ PATH; **javac -version** cho biết compiler được gọi từ PATH. Nếu lệnh **javac** không tồn tại, máy có thể chỉ cài runtime hoặc PATH chưa trỏ tới JDK. **jshell** là phép kiểm tra bổ sung và có thể không có trong các gói runtime tối giản.

Để ghi nhận các thuộc tính chi tiết hơn, chạy:

~~~bash
java -XshowSettings:properties -version
~~~

Trong kết quả, chú ý các thuộc tính:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| **java.version** | Phiên bản Java được runtime công bố |
| **java.runtime.version** | Phiên bản runtime đầy đủ, thường bao gồm thông tin build |
| **java.vendor** | Nhà cung cấp runtime |
| **java.home** | Thư mục Java home mà runtime đang dùng |
| **java.vm.name** | Tên máy ảo Java |
| **java.vm.version** | Phiên bản VM |
| **os.name** | Hệ điều hành mà JVM nhận diện |
| **os.arch** | Kiến trúc mà JVM nhận diện |

Trên PowerShell, có thể lọc các dòng cần lưu:

~~~powershell
java -XshowSettings:properties -version 2>&1 |
  Select-String 'java.version =|java.runtime.version =|java.vendor =|java.home =|java.vm.name =|java.vm.version =|os.name =|os.arch ='
~~~

Trên Linux hoặc macOS, có thể dùng:

~~~bash
java -XshowSettings:properties -version 2>&1 |
  grep -E 'java.version =|java.runtime.version =|java.vendor =|java.home =|java.vm.name =|java.vm.version =|os.name =|os.arch ='
~~~

Các lệnh này chỉ mô tả runtime được tìm thấy khi gọi **java**. Vẫn cần xác minh **javac** và build tool có đang dùng cùng JDK hay không. Trên Windows, dùng **Get-Command javac -All** hoặc **where.exe javac**; trên Linux/macOS, dùng **command -v javac** và, nếu cần, **readlink -f "$(command -v javac)"**.

### Chạy thử một chương trình nhỏ

Một phép thử biên dịch và chạy giúp xác nhận cả compiler lẫn runtime hoạt động. Tạo file **RuntimeCheck.java** với nội dung:

~~~java
public class RuntimeCheck {
    public static void main(String[] args) {
        String[] keys = {
            "java.version",
            "java.runtime.version",
            "java.vendor",
            "java.home",
            "java.vm.name",
            "os.name",
            "os.arch"
        };

        for (String key : keys) {
            System.out.println(key + "=" + System.getProperty(key));
        }
    }
}
~~~

Biên dịch và chạy trong cùng thư mục:

~~~bash
javac RuntimeCheck.java
java RuntimeCheck
~~~

Nếu lệnh biên dịch thành công và chương trình in ra các thuộc tính, JDK đang được gọi có thể biên dịch và chạy chương trình thử. Đối chiếu các giá trị với kết quả **java -XshowSettings:properties -version**. Sau khi hoàn tất, xóa hai file thử **RuntimeCheck.java** và **RuntimeCheck.class** nếu không cần lưu lại.

## 4. Kiểm tra JDK mà build tool và IDE sử dụng

Một máy có thể cài nhiều JDK. Terminal, IDE, Maven, Gradle và tiến trình ứng dụng không nhất thiết dùng cùng một bản.

Nếu dự án dùng Maven, chạy:

~~~bash
mvn -version
~~~

Kết quả có thông tin phiên bản Java và Java home mà Maven đang sử dụng. Nếu dự án dùng Gradle Wrapper, chạy lệnh phù hợp với hệ điều hành:

~~~bash
./gradlew --version
~~~

Trên Windows:

~~~powershell
.\gradlew.bat --version
~~~

Đọc phần JVM trong kết quả để xác định JVM chạy Gradle. Gradle Wrapper giúp cố định phiên bản Gradle; nó không tự động đảm bảo mọi máy dùng cùng JDK nếu dự án chưa cấu hình toolchain hoặc runtime phù hợp.

Trong IDE, kiểm tra cả **Project SDK/JDK** và JDK dùng để chạy build tool. Một IDE có thể biên dịch bằng JDK được cấu hình trong project nhưng chạy Gradle hoặc Maven bằng một JDK khác. Khi kết quả trong IDE khác terminal, hãy ghi lại cả hai đường dẫn và điều chỉnh cấu hình dự án theo baseline đã thống nhất.

Với ứng dụng đang chạy, thông tin từ terminal hiện tại chưa đủ chứng minh JVM của tiến trình dùng cùng JDK. Nếu có quyền chẩn đoán tiến trình và công cụ attach được bật, dùng **jcmd** thuộc JDK tương ứng:

~~~bash
jcmd -l
jcmd <pid> VM.version
~~~

Thay **<pid>** bằng process ID của ứng dụng. Lệnh **VM.version** hiển thị phiên bản VM của tiến trình đó. Việc attach có thể bị giới hạn bởi quyền người dùng, cấu hình JVM, container hoặc chính sách bảo mật; nếu không thực hiện được, ghi rõ giới hạn và lấy thông tin từ log khởi động hoặc cấu hình triển khai.

## 5. Xác minh trong container

JDK trên máy host và Java bên trong container là hai môi trường riêng. Lệnh **java -version** chạy ở host không cho biết phiên bản Java trong container.

Hãy kiểm tra ngay trong image hoặc container dùng để chạy bài thực hành. Ví dụ, với một image đã được chọn:

~~~bash
docker run --rm <image-name> java -version
~~~

Với container đang chạy và có Docker Compose:

~~~bash
docker compose exec <service-name> java -version
~~~

Thay các giá trị trong dấu ngoặc nhọn bằng tên image hoặc service thực tế. Nếu cần compiler và công cụ chẩn đoán trong container, kiểm tra thêm **javac -version** và **jcmd -l**. Một image chỉ chứa runtime có thể chạy ứng dụng nhưng không có các công cụ này.

Khi ghi nhận môi trường container, lưu cả phiên bản hoặc digest của image, kiến trúc image và kết quả Java bên trong container. Tag có thể được cập nhật theo thời gian; dùng digest hoặc cơ chế khóa image của dự án nếu cần tái lập chính xác.

## 6. Ghi nhận phiên bản JDK

Không nên ghi môi trường chỉ bằng một dòng như “đã cài Java 21”. Major version chưa đủ để phân biệt nhà cung cấp, bản cập nhật, build, kiến trúc hoặc đường dẫn thực tế.

Sau khi xác minh, tạo một bản ghi cho mỗi môi trường thực hành. Có thể dùng mẫu sau trong nhật ký bài lab hoặc báo cáo kỹ thuật:

~~~text
JDK ENVIRONMENT RECORD
Thời điểm kiểm tra:
Máy/host hoặc container:
Hệ điều hành và phiên bản:
Kiến trúc hệ điều hành:
Nhà cung cấp/bản phân phối JDK:
java.version:
java.runtime.version:
java.vm.name:
java.vm.version:
java.vendor:
java.home:
Đường dẫn lệnh java:
Phiên bản javac:
Đường dẫn lệnh javac:
Build tool và phiên bản:
JDK mà IDE sử dụng:
Image name/tag/digest (nếu chạy container):
Lệnh đã dùng để xác minh:
Ghi chú sai khác hoặc giới hạn:
~~~

Đính kèm đầu ra gốc của **java -version**, **javac -version** và phần thuộc tính JVM cần thiết. Nếu build tool hoặc ứng dụng dùng JDK khác terminal, ghi riêng từng môi trường thay vì gộp chúng thành một bản ghi.

Với bài thực hành đo heap, garbage collection, thread hoặc hiệu năng, hãy lưu bản ghi này cùng kết quả đo. Khi so sánh hai lần chạy, cần biết JDK và môi trường có thay đổi hay không; nếu thay đổi, hãy xem đó là một yếu tố có thể ảnh hưởng đến kết quả. Ngoài phiên bản JDK, báo cáo thí nghiệm nên ghi thêm các JVM flags liên quan, giới hạn CPU/bộ nhớ của container và tải thử nghiệm.

## 7. Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| **java** không được nhận diện | JDK chưa cài hoặc thư mục **bin** chưa có trong **PATH** | Kiểm tra thư mục cài đặt, **JAVA_HOME** và mở terminal mới sau khi cập nhật biến môi trường |
| Có **java** nhưng không có **javac** | Chỉ cài runtime hoặc **PATH** đang trỏ tới runtime khác | Cài JDK đầy đủ và kiểm tra đường dẫn **javac** |
| **java -version** và **javac -version** khác major version | **java** và **javac** được phân giải từ các thư mục khác nhau | Kiểm tra tất cả kết quả **where.exe**/**Get-Command** hoặc **command -v**; sắp xếp lại **PATH** và **JAVA_HOME** |
| Terminal đúng nhưng IDE hoặc build tool sai | IDE/build tool có JDK riêng | Kiểm tra Project SDK, Gradle JVM hoặc Java home của Maven; đối chiếu kết quả **--version** |
| Host đúng nhưng container sai | Image chứa một JDK/runtime khác | Chạy lệnh xác minh bên trong container và kiểm tra image tag/digest |
| Không tìm thấy **jcmd** hoặc **jstack** | Dùng runtime image tối giản, cài sai JDK hoặc công cụ không có trong bản phân phối | Kiểm tra thư mục **JAVA_HOME/bin**; dùng JDK đầy đủ trong môi trường chẩn đoán theo chính sách dự án |
| Kết quả có kiến trúc ngoài dự kiến | Cài nhầm gói hoặc chạy qua lớp tương thích | Đối chiếu **os.arch**, kiến trúc hệ điều hành và gói cài đặt |

Không khắc phục lỗi bằng cách xóa hàng loạt mục trong **PATH** hoặc thay đổi JDK mặc định của máy dùng chung khi chưa hiểu tác động. Trước tiên hãy xác định chính xác lệnh nào đang được gọi, sau đó điều chỉnh biến môi trường của tài khoản hoặc cấu hình riêng của dự án.

## 8. Checklist trước khi bắt đầu bài lab

- [ ] Đã xác nhận major version và bản phân phối JDK theo yêu cầu dự án.
- [ ] **JAVA_HOME** trỏ tới thư mục gốc của JDK.
- [ ] **java -version** trả về phiên bản runtime mong muốn.
- [ ] **javac -version** trả về compiler thuộc JDK mong muốn.
- [ ] Đã kiểm tra đường dẫn thực tế của **java** và **javac**.
- [ ] Build tool và IDE dùng đúng JDK theo cấu hình dự án.
- [ ] Nếu chạy container, đã kiểm tra Java ngay bên trong container.
- [ ] Đã lưu nhà cung cấp, phiên bản đầy đủ, build, kiến trúc, Java home và lệnh xác minh.
- [ ] Đã ghi nhận các khác biệt có thể ảnh hưởng đến phép đo tài nguyên runtime.

Khi các mục trên đã được xác nhận, môi trường thực hành có đủ thông tin nền để bắt đầu quan sát CPU, heap, thread, garbage collection và các tài nguyên runtime khác. Bản ghi JDK sẽ giúp giải thích và tái lập kết quả khi chuyển bài lab sang máy, IDE hoặc container khác.
