# Quyền thực thi wrapper và khác biệt môi trường Linux, Windows

Trong pipeline GitLab CI/CD, Gradle Wrapper hoặc Maven Wrapper giúp dự án dùng đúng phiên bản công cụ build mà không phụ thuộc vào việc Runner đã cài Gradle hay Maven toàn cục. Tuy nhiên, cùng một repository có thể được build trên Linux và Windows, nơi cách gọi script, quyền thực thi, kiểu shell, đường dẫn và quy tắc xử lý tên file khác nhau.

Để pipeline Java chạy ổn định trên cả hai hệ điều hành, cần lưu đúng quyền thực thi của wrapper trong Git, chọn đúng script cho từng nền tảng và kiểm soát line ending cũng như Java toolchain. Bài học này hướng dẫn cách xử lý các khác biệt đó trong `.gitlab-ci.yml`.

## 1. Wrapper giúp chuẩn hóa công cụ build

Gradle Wrapper và Maven Wrapper là các script đi kèm repository. Chúng tải và chạy phiên bản Gradle hoặc Maven được dự án khai báo, nhờ vậy developer và CI có thể dùng cùng một phiên bản build tool.

Với Gradle, các file wrapper thường gồm:

| File | Vai trò |
| --- | --- |
| `gradlew` | Script khởi chạy trên Unix/Linux và macOS. |
| `gradlew.bat` | Script khởi chạy trên Windows. |
| `gradle/wrapper/gradle-wrapper.properties` | Khai báo URL và phiên bản Gradle distribution. |
| `gradle/wrapper/gradle-wrapper.jar` | Thành phần Java khởi chạy wrapper. |

Với Maven Wrapper, các file thường gồm:

| File | Vai trò |
| --- | --- |
| `mvnw` | Script khởi chạy trên Unix/Linux và macOS. |
| `mvnw.cmd` | Script khởi chạy trên Windows. |
| `.mvn/wrapper/maven-wrapper.properties` | Khai báo Maven distribution và cấu hình wrapper. |
| `.mvn/wrapper/maven-wrapper.jar` | Thành phần khởi chạy wrapper ở những cấu hình wrapper sử dụng file này. |

Khi CI chạy `./gradlew` hoặc `./mvnw`, wrapper kiểm tra các file cấu hình trong repository, tải đúng distribution nếu máy chưa có và gọi build tool. Vì thế, pipeline không cần dựa vào phiên bản Gradle/Maven cài toàn cục trên Runner.

Hãy commit đầy đủ các file wrapper được dự án tạo ra. Không bỏ sót file cấu hình hoặc JAR cần thiết, và không tự thay URL distribution bằng một phiên bản khác trong pipeline.

## 2. Quyền thực thi của wrapper trên Linux

Trên Linux, `gradlew` và `mvnw` cần có quyền thực thi. Git lưu quyền thực thi của file trong index dưới dạng mode, thường là `100755` cho script có thể chạy và `100644` cho file thông thường.

Nếu script được commit ở mode `100644`, lệnh `./gradlew` có thể thất bại với lỗi `Permission denied`, dù nội dung script đúng và file có mặt trong checkout.

Kiểm tra mode đã được Git ghi nhận:

~~~bash
git ls-files --stage gradlew
git ls-files --stage mvnw
~~~

Kết quả mong đợi cho wrapper script có quyền thực thi là mode `100755`, ví dụ:

~~~text
100755 <object-id> 0    gradlew
100755 <object-id> 0    mvnw
~~~

Nếu mode chưa đúng, cấp quyền thực thi và đưa thay đổi vào Git:

~~~bash
chmod +x gradlew mvnw
git add gradlew mvnw
git commit -m "Make Java wrapper scripts executable"
~~~

Trên máy Windows, Git có thể không tự nhận thay đổi quyền Unix của file tùy cấu hình `core.filemode`. Có thể cập nhật trực tiếp mode trong Git index:

~~~bash
git update-index --chmod=+x gradlew
git update-index --chmod=+x mvnw
git commit -m "Record executable mode for wrapper scripts"
~~~

Sau khi commit, kiểm tra lại `git ls-files --stage`. Điều quan trọng là repository phải ghi nhận mode `100755`; chỉ chạy `chmod +x` trong một job CI không sửa mode đã lưu trong commit và không bảo đảm checkout ở lần chạy tiếp theo vẫn có quyền đúng.

Nếu cần một biện pháp tạm thời để xác định nguyên nhân trên Runner Linux, có thể chạy `chmod +x gradlew` trước khi gọi wrapper. Tuy nhiên, hãy sửa mode trong Git để mọi checkout và môi trường phát triển đều nhận cùng trạng thái.

## 3. Chọn đúng script trên từng hệ điều hành

Wrapper Unix và Windows là hai script riêng. Không gọi nhầm script của hệ điều hành khác:

| Hệ điều hành | Gradle | Maven |
| --- | --- | --- |
| Linux/macOS | `./gradlew` | `./mvnw` |
| Windows PowerShell | `.\gradlew.bat` | `.\mvnw.cmd` |
| Windows Command Prompt | `gradlew.bat` | `mvnw.cmd` |

Ví dụ build Gradle:

~~~bash
./gradlew --no-daemon clean test
~~~

Trên PowerShell:

~~~powershell
.\gradlew.bat --no-daemon clean test
~~~

Ví dụ build Maven:

~~~bash
./mvnw -B clean verify
~~~

Trên PowerShell:

~~~powershell
.\mvnw.cmd -B clean verify
~~~

Tên file có phần mở rộng `.bat` hoặc `.cmd` là script dành cho Windows. PowerShell yêu cầu tiền tố `.\` khi gọi một chương trình trong thư mục hiện tại. Với Bash trên Linux, tiền tố `./` chỉ rõ script nằm trong working directory; lệnh `gradlew` không có `./` thường không được tìm thấy vì thư mục hiện tại không nằm trong `PATH`.

## 4. Shell của Runner cũng ảnh hưởng cách viết lệnh

Hệ điều hành và shell là hai yếu tố liên quan nhưng không giống nhau. GitLab Runner thực thi phần `script` bằng shell được cấu hình cho Runner hoặc executor. Ví dụ:

- Linux Shell Runner thường dùng Bash hoặc shell Unix đã cấu hình.
- Windows Shell Runner có thể dùng PowerShell, PowerShell Core (`pwsh`) hoặc Command Prompt tùy cấu hình Runner.
- Docker executor chạy job trong môi trường container theo image và shell mà Runner hỗ trợ.
- Kubernetes executor chạy job trong pod; lệnh và shell phụ thuộc image/container được dùng.

Do đó, một lệnh PowerShell như `Write-Output` không chạy trực tiếp trong Bash nếu không có PowerShell được cài. Tương tự, cú pháp Bash như `chmod`, `export` hoặc `VAR=value command` không thể mặc định dùng trong PowerShell.

Không chỉ dựa vào tên tag để suy ra shell. Tag là quy ước định tuyến đến Runner; quản trị viên cần xác nhận executor, hệ điều hành và shell thật sự của Runner.

## 5. Line ending và định dạng file

Script Unix thường cần line ending LF (`\n`). Nếu file `gradlew` hoặc `mvnw` được checkout với CRLF (`\r\n`) không phù hợp, Linux có thể báo lỗi như `bad interpreter` hoặc không tìm thấy interpreter dù dòng shebang trông đúng trong editor.

Có thể khai báo `.gitattributes` để giữ line ending phù hợp:

~~~gitattributes
gradlew text eol=lf
mvnw text eol=lf
*.bat text eol=crlf
*.cmd text eol=crlf
~~~

Sau khi thêm hoặc thay đổi `.gitattributes`, cần chuẩn hóa lại các file đã được Git theo dõi và commit thay đổi. Đừng chỉ đổi cấu hình editor trên một máy vì các máy khác vẫn có thể checkout với line ending khác.

Wrapper script thường được tạo bởi Gradle/Maven. Tránh chỉnh sửa thủ công phần nội dung của script nếu không có yêu cầu cụ thể; ưu tiên tạo wrapper bằng công cụ chính thức và quản lý line ending qua Git.

## 6. Khác biệt đường dẫn và phân biệt chữ hoa/chữ thường

Linux phân biệt chữ hoa và chữ thường trong tên file, còn Windows thường không phân biệt trong các hệ thống file phổ biến. Ví dụ `settings.gradle` và `Settings.gradle` có thể được xem là hai tên khác nhau trên Linux nhưng gây xung đột trên Windows.

Các khác biệt thường gặp:

| Nội dung | Linux | Windows |
| --- | --- | --- |
| Dấu phân cách đường dẫn | `/` | Thường dùng `\`, dù nhiều công cụ Java chấp nhận `/`. |
| Phân biệt hoa/thường tên file | Có | Thường không |
| Đường dẫn tuyệt đối | Ví dụ `/builds/group/project` | Ví dụ `C:\builds\group\project` |
| Biến môi trường | Thường phân biệt hoa/thường | Tên biến môi trường thường không phân biệt hoa/thường |
| PATH separator | `:` | `;` |

Trong Java, nên dùng API như `Path`, `Paths` hoặc `File` thay vì ghép chuỗi đường dẫn bằng dấu phân cách cố định. Trong shell script, dùng biến đường dẫn do GitLab cung cấp và đặt trong dấu nháy khi có thể chứa khoảng trắng.

Không giả định file tồn tại chỉ vì build chạy trên Windows. Kiểm tra chính xác cách viết tên package, thư mục, file resource và import; lỗi chữ hoa/thường thường chỉ xuất hiện khi pipeline chạy trên Linux.

## 7. Java runtime và toolchain trên Runner

Wrapper cố định phiên bản Gradle/Maven, nhưng không tự bảo đảm Runner có đúng JDK. Cần xác định phiên bản Java mà dự án yêu cầu và cấu hình Runner/image tương ứng.

Có thể kiểm tra môi trường trước khi build:

~~~bash
java -version
./gradlew --version
~~~

Trên Windows PowerShell:

~~~powershell
java -version
.\gradlew.bat --version
~~~

Nếu dự án dùng Gradle Java toolchains, cấu hình toolchain trong build script để Gradle biết phiên bản Java cần dùng. Với Maven, có thể khai báo `maven.compiler.release` hoặc cấu hình compiler plugin phù hợp. Không nên chỉ dựa vào JDK mặc định của Runner.

Các biến như `JAVA_HOME` và `PATH` phải trỏ đến JDK tương thích. Trên Linux, tên biến môi trường phân biệt chữ hoa/thường; `JAVA_HOME` và `Java_Home` là hai tên khác nhau. Trên Windows, cần kiểm tra biến được Runner service nhận sau khi thay đổi cấu hình hệ thống; service có thể cần khởi động lại để nhận môi trường mới.

## 8. Ví dụ pipeline Gradle chạy trên Linux và Windows

Ví dụ dưới đây dùng hai nhóm Runner khác nhau. Tag `linux-docker` và `windows-powershell` là tên minh họa; cần thay bằng tag thực tế của Runner trong dự án.

~~~yaml
stages:
  - build

gradle-linux:
  stage: build
  tags:
    - linux-docker
  image: eclipse-temurin:17-jdk
  script:
    - java -version
    - chmod +x gradlew
    - ./gradlew --no-daemon clean test

gradle-windows:
  stage: build
  tags:
    - windows-powershell
  script:
    - java -version
    - .\gradlew.bat --no-daemon clean test
~~~

Trong ví dụ, job Linux chạy trong Docker image có JDK, còn job Windows chạy trên Runner Windows đã được cài JDK phù hợp. Nếu dùng Docker executor, `image` xác định môi trường container; nếu dùng Shell executor trên Windows, cần cài JDK trên máy host và cấu hình Runner service nhận `JAVA_HOME`/`PATH`.

Khi mode `gradlew` đã được commit đúng là `100755`, lệnh `chmod +x` trong job Linux có thể bỏ đi. Giữ nó trong ví dụ chỉ để minh họa cách xử lý tạm thời khi cần kiểm tra quyền file.

## 9. Ví dụ pipeline Maven chạy trên Linux và Windows

Maven Wrapper dùng tên script khác Gradle Wrapper. Có thể tách job theo hệ điều hành:

~~~yaml
stages:
  - verify

maven-linux:
  stage: verify
  tags:
    - linux-docker
  image: maven:3.9-eclipse-temurin-17
  script:
    - java -version
    - chmod +x mvnw
    - ./mvnw -B clean verify

maven-windows:
  stage: verify
  tags:
    - windows-powershell
  script:
    - java -version
    - .\mvnw.cmd -B clean verify
~~~

`-B` bật batch mode để log CI không chờ tương tác. Nếu quyền thực thi của `mvnw` đã được lưu trong Git là `100755`, có thể bỏ `chmod +x mvnw` khỏi job Linux.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `Permission denied` khi chạy `./gradlew` hoặc `./mvnw` | Git lưu wrapper ở mode `100644` | Cấp quyền thực thi, stage mode `100755` và commit. |
| `bad interpreter` hoặc `/bin/sh^M` | Script Unix bị checkout với CRLF | Khai báo `eol=lf` trong `.gitattributes`, chuẩn hóa và commit. |
| `gradlew is not recognized` trên Windows | Gọi nhầm script Unix hoặc thiếu đường dẫn hiện tại | Dùng `.\gradlew.bat` trong PowerShell hoặc `gradlew.bat` trong CMD. |
| `./gradlew: command not found` trên Linux | Sai working directory, thiếu file hoặc gọi thiếu `./` | Kiểm tra checkout và gọi `./gradlew`. |
| `JAVA_HOME is not set` hoặc sai Java version | Runner service không nhận JDK hoặc `JAVA_HOME` trỏ sai | Kiểm tra `java -version`, `JAVA_HOME` và cấu hình service. |
| Build chỉ lỗi trên Linux | Sai khác chữ hoa/thường của file hoặc resource | Kiểm tra chính xác tên file, package và đường dẫn trong Git. |
| Script hoạt động local nhưng lỗi CI | Shell hoặc biến môi trường khác nhau | Kiểm tra shell Runner, working directory, `PATH` và cú pháp lệnh. |
| Wrapper tải distribution thất bại | Runner không có mạng, proxy hoặc chứng chỉ phù hợp | Kiểm tra DNS, proxy, TLS và quyền truy cập distribution URL. |
| Build Windows không tìm thấy lệnh Unix | Script dùng `chmod`, `bash` hoặc cú pháp POSIX | Dùng lệnh PowerShell/Windows hoặc chạy job trong Linux container. |

Khi điều tra lỗi, ghi lại thông tin môi trường không nhạy cảm như hệ điều hành, shell, `java -version`, phiên bản wrapper và mode file. Không in token, credential hoặc nội dung secret để chẩn đoán.

## 11. Quy trình kiểm tra trước khi đưa pipeline vào sử dụng

1. Tạo wrapper bằng phiên bản Gradle/Maven dự án cần và commit toàn bộ file wrapper.
2. Kiểm tra `gradlew`/`mvnw` có mode `100755` trong Git index.
3. Thiết lập `.gitattributes` để giữ LF cho script Unix và CRLF cho script Windows.
4. Xác nhận Runner Linux và Windows có đúng executor, shell, JDK và tag.
5. Chạy wrapper tương ứng trên từng hệ điều hành.
6. Kiểm tra build từ checkout sạch để phát hiện file hoặc công cụ bị phụ thuộc ngoài repository.
7. Đối chiếu kết quả build và test giữa hai hệ điều hành; nếu khác nhau, tìm nguyên nhân ở filesystem, toolchain, native dependency hoặc script.

## 12. Thực hành

Trong một dự án Java có Gradle Wrapper, kiểm tra mode của `gradlew` bằng `git ls-files --stage`. Nếu mode là `100644`, cập nhật thành executable và commit. Tạo hoặc kiểm tra `.gitattributes` để giữ `gradlew` ở LF.

Tạo hai job GitLab CI: một job chạy trên Linux gọi `./gradlew --no-daemon clean test`, job còn lại chạy trên Windows PowerShell gọi `.\gradlew.bat --no-daemon clean test`. In phiên bản Java và wrapper ở đầu job để xác nhận môi trường. Nếu dự án dùng Maven, lặp lại với `mvnw` và `mvnw.cmd`.

Cuối cùng, cố ý tạo một số lỗi trong branch thử nghiệm: bỏ quyền executable, đổi line ending của `gradlew`, gọi nhầm script Windows trên Linux và đổi sai chữ hoa/thường của tên resource. Quan sát thông báo lỗi, sửa từng nguyên nhân và ghi lại bằng chứng rằng cả hai job chạy được từ một checkout sạch.

## Tài liệu tham khảo

- [GitLab Runner Docs: Shells](https://docs.gitlab.com/runner/shells/)
- [GitLab Docs: Git attributes and line endings](https://docs.gitlab.com/topics/git/line_endings/)
- [Gradle Docs: The Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html)
- [Maven Docs: Maven Wrapper](https://maven.apache.org/tools/wrapper/)
- [Git Docs: git update-index](https://git-scm.com/docs/git-update-index)
