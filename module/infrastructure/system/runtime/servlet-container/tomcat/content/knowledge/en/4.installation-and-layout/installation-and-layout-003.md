# Cài từ bản nhị phân và xác minh tệp tải về

Apache Tomcat có thể được cài đặt bằng cách tải bản phân phối nhị phân, xác minh nguồn gốc và tính toàn vẹn của gói, giải nén vào thư mục cài đặt rồi cấu hình Java runtime và quyền chạy. Cách này giúp người vận hành chủ động chọn phiên bản, kiểm soát nội dung được triển khai và dễ dàng nâng cấp hoặc quay lui giữa các bản cài đặt.

Quy trình cài đặt cần phân biệt ba việc:

1. **Chọn đúng bản phát hành:** phiên bản Tomcat phải tương thích với Java và API mà ứng dụng sử dụng.
2. **Xác minh gói tải về:** checksum phát hiện lỗi hoặc thay đổi dữ liệu; chữ ký số giúp xác minh gói được ký bởi khóa phát hành đáng tin cậy.
3. **Cài đặt và kiểm tra runtime:** giải nén đúng vị trí, cấp quyền tối thiểu, cấu hình Java và xác nhận Tomcat khởi động được.

Không nên bỏ qua bước xác minh chỉ vì tệp tải về có tên đúng hoặc được tải từ một mirror quen thuộc. Một gói bị hỏng, tải nhầm loại hoặc bị thay thế có thể dẫn tới lỗi cài đặt, lỗi bảo mật hoặc kết quả kiểm thử sai lệch.

## 1. Chọn đúng bản phân phối Tomcat

### 1.1. Xác định phiên bản phù hợp với ứng dụng

Trước khi tải, hãy xác định ứng dụng cần phiên bản Servlet/Jakarta Servlet nào và môi trường có Java runtime tương thích hay không. Các nhánh Tomcat khác nhau có yêu cầu Java tối thiểu và hỗ trợ API khác nhau. Kiểm tra trang yêu cầu Java và ghi chú phát hành của đúng nhánh trước khi cài.

Một điểm cần đặc biệt chú ý khi nâng từ Tomcat 9 lên Tomcat 10 trở lên là namespace của Servlet API thay đổi từ `javax.servlet` sang `jakarta.servlet`. Ứng dụng và thư viện được biên dịch cho namespace cũ có thể cần chuyển đổi hoặc nâng cấp trước khi chạy trên nhánh Tomcat mới. Không chọn phiên bản chỉ dựa trên số phiên bản lớn hơn.

Hãy đối chiếu ít nhất các yếu tố sau:

- Phiên bản Java mà máy chủ đang cài và phiên bản Java tối thiểu mà Tomcat yêu cầu.
- Phiên bản Servlet/Jakarta Servlet mà ứng dụng hoặc framework yêu cầu.
- Các thư viện, agent giám sát, JDBC driver và thành phần tích hợp có hỗ trợ nhánh Tomcat dự kiến hay không.
- Chính sách hỗ trợ và cập nhật bảo mật của nhánh Tomcat.
- Hệ điều hành, kiến trúc CPU và cách triển khai dự kiến.

Kiểm tra tài liệu của đúng phiên bản thay vì sao chép yêu cầu Java từ một hướng dẫn cũ. Phiên bản Tomcat mới có thể yêu cầu Java mới hơn so với phiên bản đang chạy trong môi trường hiện tại.

### 1.2. Chọn gói Core binary

Trang tải chính thức của Apache Tomcat cung cấp các gói phát hành cho từng nhánh và phiên bản. Với cài đặt server thông thường, chọn gói **Core** trong phần binary distributions:

| Hệ điều hành / nhu cầu | Gói thường dùng | Ghi chú |
|---|---|---|
| Linux hoặc Unix-like | `.tar.gz` | Phù hợp với công cụ tar có sẵn trên máy chủ |
| Windows | `.zip` | Có thể giải nén bằng File Explorer hoặc PowerShell |
| Windows muốn cài dịch vụ bằng installer | Windows Service Installer nếu bản phát hành cung cấp | Là lựa chọn đóng gói riêng; cần xác minh đúng phiên bản và chữ ký/checksum tương ứng |

Gói Core chứa cấu trúc runtime tiêu chuẩn như `bin`, `conf`, `lib`, `logs`, `temp`, `webapps` và `work`. Các gói như source code, tài liệu riêng hoặc công cụ deploy có mục đích khác; không tải nhầm gói source khi mục tiêu là chạy Tomcat độc lập.

Tên tệp thường có dạng `apache-tomcat-<version>.tar.gz` hoặc `apache-tomcat-<version>.zip`. Thay phần `<version>` bằng phiên bản cụ thể đang chọn. Không dùng một tên phiên bản cố định trong script triển khai nếu pipeline cần nâng cấp theo bản phát hành.

### 1.3. Tải từ nguồn chính thức

Mở trang Download của dự án Apache Tomcat tại https://tomcat.apache.org/ và chọn đúng nhánh phát hành. Trang tải có thể dẫn tới Apache mirror phù hợp. Tải gói Core cùng các tệp xác minh đi kèm nếu được cung cấp, thường gồm:

- Tệp checksum, ví dụ SHA-512.
- Tệp chữ ký detached, thường có phần mở rộng `.asc`.
- Tệp danh sách khóa phát hành `KEYS` để lấy khóa công khai dùng kiểm tra chữ ký.

Giữ nguyên tên tệp tải về để việc đối chiếu checksum và chữ ký dễ thực hiện. Nếu tải từ mirror, nên sử dụng đường dẫn do trang chính thức của dự án cung cấp.

## 2. Phân biệt checksum và chữ ký số

Checksum và chữ ký số đều giúp phát hiện vấn đề với gói tải về, nhưng trả lời hai câu hỏi khác nhau.

| Cơ chế | Kiểm tra điều gì? | Giới hạn |
|---|---|---|
| SHA-512 checksum | Nội dung tệp có tạo ra giá trị băm giống giá trị được công bố hay không | Nếu tệp và checksum đều bị thay thế trên cùng nguồn không đáng tin cậy, phép so sánh vẫn có thể khớp |
| Chữ ký số OpenPGP | Tệp có được ký bởi khóa riêng tương ứng với khóa công khai đã xác minh hay không | Cần xác minh fingerprint của khóa công khai qua kênh đáng tin cậy |
| Kiểm tra cấu trúc archive | Tệp có đọc được và chứa cấu trúc dự kiến hay không | Không xác minh người phát hành hoặc tính an toàn của nội dung |

Một quy trình phát hành đáng tin cậy nên kiểm tra checksum và chữ ký khi dự án cung cấp cả hai. Checksum thuận tiện để phát hiện lỗi truyền tải; chữ ký số cung cấp bằng chứng về danh tính khóa ký nếu fingerprint đã được xác minh độc lập.

## 3. Xác minh checksum SHA-512

Giả sử đã tải hai tệp:

- `apache-tomcat-<version>.tar.gz`
- `apache-tomcat-<version>.tar.gz.sha512`

Tên tệp checksum thực tế có thể khác theo cách đóng gói của trang tải. Hãy dùng đúng tên được cung cấp cùng bản phát hành.

### 3.1. Linux

Nếu tệp checksum có định dạng tương thích với `sha512sum -c` và tên archive trong nội dung khớp với tên tệp đang có:

~~~bash
sha512sum -c apache-tomcat-<version>.tar.gz.sha512
~~~

Kết quả thành công thường hiển thị `OK`. Nếu công cụ báo FAILED hoặc không tìm thấy tệp được tham chiếu, không tiếp tục giải nén; kiểm tra lại tên file, thư mục làm việc và nguồn checksum.

Nếu tệp checksum chỉ chứa giá trị băm hoặc có định dạng khác, tự tính giá trị:

~~~bash
sha512sum apache-tomcat-<version>.tar.gz
~~~

So sánh toàn bộ chuỗi SHA-512 với giá trị được công bố qua kênh tải chính thức. Không bỏ qua ký tự hoặc chỉ so sánh vài ký tự đầu.

### 3.2. macOS

Có thể sử dụng:

~~~bash
shasum -a 512 apache-tomcat-<version>.tar.gz
~~~

Đối chiếu giá trị đầu ra với SHA-512 do dự án công bố. Nếu hệ thống có công cụ xác minh checksum tương thích khác, cần bảo đảm thuật toán được chọn đúng là SHA-512.

### 3.3. Windows PowerShell

Với gói ZIP:

~~~powershell
Get-FileHash .\apache-tomcat-<version>.zip -Algorithm SHA512
~~~

Hoặc dùng công cụ có sẵn:

~~~powershell
certutil -hashfile .\apache-tomcat-<version>.zip SHA512
~~~

So sánh chuỗi băm nhận được với checksum của đúng tệp ZIP. Không lấy checksum của gói `.tar.gz` để kiểm tra gói `.zip`, vì hai archive có nội dung byte khác nhau và sẽ có giá trị băm khác nhau.

### 3.4. Xử lý khi checksum không khớp

Nếu checksum không khớp:

1. Dừng quy trình cài đặt và không giải nén archive đó.
2. Kiểm tra xem có tải nhầm phiên bản, nhầm định dạng hoặc nhầm tệp checksum hay không.
3. Tải lại archive và checksum từ trang phát hành/mirror chính thức.
4. Tính lại SHA-512 sau khi tải xong.
5. Nếu vẫn không khớp, kiểm tra thông báo phát hành hoặc liên hệ kênh hỗ trợ dự án trước khi sử dụng gói.

Không tự sửa file checksum để làm cho phép kiểm tra chuyển sang thành công.

## 4. Xác minh chữ ký OpenPGP

Checksum chỉ chứng minh nội dung archive khớp với giá trị băm đang dùng để đối chiếu. Để xác minh gói được ký bởi khóa phát hành, sử dụng chữ ký OpenPGP detached nếu dự án cung cấp.

### 4.1. Chuẩn bị khóa công khai

Tải tệp `KEYS` từ nguồn chính thức của dự án Apache Tomcat hoặc nguồn phát hành Apache tương ứng. Tệp này chứa các khóa công khai được dùng để xác minh chữ ký. Import khóa vào keyring:

~~~bash
gpg --import KEYS
~~~

Import khóa chỉ thêm khóa vào keyring; điều đó chưa chứng minh khóa thuộc về người phát hành mà bạn mong đợi. Hãy xem fingerprint:

~~~bash
gpg --fingerprint
~~~

Đối chiếu fingerprint của khóa ký với thông tin được công bố qua một kênh độc lập và đáng tin cậy, chẳng hạn thông tin xác minh của dự án hoặc thông báo phát hành đã được xác thực. Không dựa duy nhất vào tên hiển thị hoặc email trong khóa.

### 4.2. Kiểm tra chữ ký detached

Giả sử có archive và chữ ký:

- `apache-tomcat-<version>.tar.gz`
- `apache-tomcat-<version>.tar.gz.asc`

Chạy:

~~~bash
gpg --verify apache-tomcat-<version>.tar.gz.asc apache-tomcat-<version>.tar.gz
~~~

Với Windows, lệnh GPG có thể chạy trong PowerShell nếu đã cài GnuPG và hai tệp nằm trong thư mục hiện tại. Thứ tự tham số là tệp chữ ký trước, archive cần xác minh sau.

Kết quả hợp lệ thường có thông báo tương tự `Good signature`. Cần kiểm tra khóa/fingerprint trong kết quả có đúng khóa đã xác minh hay không. Một thông báo chữ ký tốt từ khóa chưa xác minh danh tính không đủ để kết luận gói được phát hành bởi dự án đáng tin cậy.

GPG có thể hiển thị cảnh báo khóa chưa được chứng nhận hoặc chưa có mức tin cậy. Cảnh báo đó khác với lỗi chữ ký. Hãy đánh giá fingerprint và trust theo quy trình của tổ chức; không tắt kiểm tra hoặc bỏ qua lỗi chữ ký để tiếp tục cài đặt.

### 4.3. Khi chữ ký không hợp lệ

Nếu GPG báo `BAD signature`, không sử dụng archive. Kiểm tra lại:

- Archive và file `.asc` có thuộc cùng một phiên bản và cùng định dạng không.
- Tệp tải về có bị đổi tên hoặc thay thế nhầm không.
- Khóa công khai đang dùng có đúng fingerprint của người phát hành không.
- Tệp có bị hỏng trong quá trình tải hoặc lưu trữ không.

Nếu chữ ký vẫn không hợp lệ sau khi tải lại từ nguồn chính thức, dừng triển khai và xác minh với thông tin phát hành của dự án.

## 5. Kiểm tra archive trước khi giải nén

Sau khi xác minh checksum/chữ ký, kiểm tra cấu trúc archive và bảo đảm nó là gói Core đúng phiên bản.

### 5.1. Kiểm tra gói TAR.GZ

Liệt kê nội dung:

~~~bash
tar -tzf apache-tomcat-<version>.tar.gz | head -40
~~~

Kiểm tra archive có thể đọc hết:

~~~bash
gzip -t apache-tomcat-<version>.tar.gz
tar -tzf apache-tomcat-<version>.tar.gz > /dev/null
~~~

Thông thường, các đường dẫn trong archive nằm dưới một thư mục gốc dạng `apache-tomcat-<version>/`. Kiểm tra không có đường dẫn bất thường thoát khỏi thư mục đích, chẳng hạn đường dẫn tuyệt đối hoặc thành phần `../`.

### 5.2. Kiểm tra gói ZIP

Trên Windows PowerShell:

~~~powershell
Get-ChildItem .\apache-tomcat-<version>.zip
~~~

Có thể kiểm tra archive bằng:

~~~powershell
tar -tf .\apache-tomcat-<version>.zip
~~~

Hoặc dùng tiện ích giải nén có chức năng kiểm tra archive. Khi giải nén, bảo đảm các entry được đặt bên trong thư mục cài đặt dự kiến; không giải nén một archive chưa xác minh vào thư mục hệ thống.

### 5.3. Cấu trúc thư mục tiêu chuẩn

Một bản phân phối Core thường có các thư mục sau:

| Thư mục | Vai trò |
|---|---|
| `bin/` | Script khởi động, dừng, kiểm tra và tiện ích quản trị |
| `conf/` | Cấu hình server, context, logging và người dùng quản trị |
| `lib/` | Thư viện dùng chung của Tomcat |
| `logs/` | Log của Tomcat và access log nếu được cấu hình |
| `temp/` | Tệp tạm trong thời gian chạy |
| `webapps/` | Các ứng dụng web được triển khai |
| `work/` | Dữ liệu làm việc, ví dụ nội dung biên dịch JSP |

Không nên xóa hoặc di chuyển tùy tiện các thư mục mặc định khi chưa hiểu thành phần nào sử dụng chúng. Một số thư mục có thể được chuyển sang vị trí khác thông qua cấu hình hoặc biến môi trường.

## 6. Cài đặt trên Linux từ TAR.GZ

Ví dụ dưới đây minh họa cài đặt một bản Tomcat Core đã được xác minh vào `/opt`. Thay `<version>` bằng phiên bản thực tế. Các lệnh quản trị cần quyền sudo; Tomcat sẽ chạy bằng tài khoản hệ thống riêng.

### 6.1. Kiểm tra Java

Kiểm tra Java hiện có:

~~~bash
java -version
~~~

Nếu Tomcat yêu cầu một Java runtime mới hơn, cài đặt JDK/JRE tương thích theo chuẩn của hệ điều hành và tổ chức. Nếu có nhiều Java version, xác định rõ `JAVA_HOME` để Tomcat không vô tình chạy bằng một Java khác với Java dùng khi kiểm thử.

Ví dụ đặt biến trong shell quản trị:

~~~bash
export JAVA_HOME=/usr/lib/jvm/java-<version>
export PATH="$JAVA_HOME/bin:$PATH"
~~~

Đường dẫn trên chỉ là ví dụ; hãy thay bằng thư mục Java thực tế. `JAVA_HOME` phải trỏ tới thư mục gốc của JDK/JRE, không trỏ trực tiếp tới thư mục `bin`.

### 6.2. Tạo tài khoản chạy riêng

Tomcat không nên chạy bằng tài khoản root. Tạo tài khoản hệ thống riêng, không có shell đăng nhập tương tác. Cú pháp tạo user có thể khác giữa các bản phân phối Linux:

~~~bash
sudo useradd --system --user-group --create-home --home-dir /var/lib/tomcat --shell /usr/sbin/nologin tomcat
~~~

Nếu tài khoản hoặc thư mục home đã tồn tại theo quy chuẩn của máy chủ, kiểm tra và tái sử dụng thay vì tạo trùng. Không cấp quyền sudo cho tài khoản runtime Tomcat.

### 6.3. Giải nén vào thư mục phiên bản

Giả sử archive đã được tải và xác minh trong thư mục hiện tại:

~~~bash
sudo tar -xzf apache-tomcat-<version>.tar.gz -C /opt
~~~

Kết quả thường tạo thư mục:

~~~text
/opt/apache-tomcat-<version>/
~~~

Giữ thư mục theo phiên bản để dễ kiểm soát nâng cấp và quay lui. Có thể tạo symlink ổn định `/opt/tomcat` trỏ tới phiên bản đang dùng:

~~~bash
sudo ln -s /opt/apache-tomcat-<version> /opt/tomcat
~~~

Nếu symlink đã tồn tại, kiểm tra đích hiện tại và quy trình chuyển phiên bản trước khi thay đổi; không ghi đè một liên kết đang phục vụ hệ thống.

### 6.4. Thiết lập quyền

Một mô hình phổ biến là để file chương trình và cấu hình do root sở hữu, nhóm tomcat có quyền đọc, còn các thư mục runtime cần ghi được cấp quyền cho tài khoản tomcat:

~~~bash
sudo chown -R root:tomcat /opt/apache-tomcat-<version>
sudo chmod -R g+rX /opt/apache-tomcat-<version>
sudo chown -R tomcat:tomcat /opt/apache-tomcat-<version>/logs
sudo chown -R tomcat:tomcat /opt/apache-tomcat-<version>/temp
sudo chown -R tomcat:tomcat /opt/apache-tomcat-<version>/work
~~~

Nếu ứng dụng hoặc cách triển khai cần ghi vào thư mục khác, cấp quyền riêng đúng phạm vi cần thiết. Tránh `chmod -R 777` hoặc cho tài khoản Tomcat quyền sửa mọi file cấu hình và thư viện. Quyền cụ thể cần điều chỉnh theo group, ACL, SELinux/AppArmor và chính sách của hệ điều hành.

### 6.5. Kiểm tra cấu trúc và phiên bản

Đặt biến môi trường cho phiên kiểm tra:

~~~bash
export CATALINA_HOME=/opt/tomcat
export CATALINA_BASE=/opt/tomcat
~~~

`CATALINA_HOME` trỏ tới bản cài đặt Tomcat; `CATALINA_BASE` xác định instance runtime. Với cài đặt một instance đơn giản, hai biến có thể cùng trỏ tới một thư mục. Khi chạy nhiều instance dùng chung một bộ binary, mỗi instance thường có `CATALINA_BASE` riêng.

Kiểm tra phiên bản:

~~~bash
sudo -u tomcat env JAVA_HOME="$JAVA_HOME" CATALINA_HOME="$CATALINA_HOME" CATALINA_BASE="$CATALINA_BASE" "$CATALINA_HOME/bin/catalina.sh" version
~~~

Kết quả cần thể hiện đúng phiên bản Tomcat và Java runtime mong đợi. Nếu lệnh báo không tìm thấy Java hoặc dùng sai Java, kiểm tra `JAVA_HOME`, quyền thực thi và môi trường của tài khoản tomcat.

### 6.6. Chạy thử ở foreground

Để quan sát trực tiếp log trong lần kiểm tra đầu tiên:

~~~bash
sudo -u tomcat env JAVA_HOME="$JAVA_HOME" CATALINA_HOME="$CATALINA_HOME" CATALINA_BASE="$CATALINA_BASE" "$CATALINA_HOME/bin/catalina.sh" run
~~~

Khi server khởi động, kiểm tra log không có lỗi bind, lỗi đọc cấu hình hoặc lỗi nạp thư viện. Mở một terminal khác và thử:

~~~bash
curl -v http://127.0.0.1:8080/
~~~

Nếu trang mặc định hoặc response HTTP được trả về, đường kết nối tới Connector đã hoạt động. Mã HTTP cụ thể còn phụ thuộc ứng dụng và cấu hình triển khai; không nên chỉ dựa vào trang chào mặc định để kết luận ứng dụng nghiệp vụ đã sẵn sàng.

Kết thúc lần chạy thử bằng Ctrl+C trong terminal foreground. Khi vận hành lâu dài, dùng service manager như systemd với tài khoản tomcat, biến môi trường và chính sách restart/log phù hợp; không nên dựa vào shell đăng nhập của người quản trị để giữ server chạy.

## 7. Cài đặt trên Windows từ ZIP

### 7.1. Kiểm tra Java và checksum

Mở PowerShell:

~~~powershell
java -version
Get-FileHash .\apache-tomcat-<version>.zip -Algorithm SHA512
~~~

So sánh giá trị băm với checksum đúng của gói ZIP. Nếu tổ chức yêu cầu xác minh chữ ký, thực hiện thêm bước GPG như phần trước.

### 7.2. Giải nén

Ví dụ cài vào ổ C:

~~~powershell
New-Item -ItemType Directory -Force C:\Apps\Tomcat
Expand-Archive -LiteralPath .\apache-tomcat-<version>.zip -DestinationPath C:\Apps\Tomcat
~~~

Thư mục sau giải nén thường là:

~~~text
C:\Apps\Tomcat\apache-tomcat-<version>\
~~~

Đặt `JAVA_HOME` tới thư mục JDK/JRE tương thích. Có thể đặt cho phiên PowerShell hiện tại:

~~~powershell
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-<version>'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
~~~

Thay đường dẫn ví dụ bằng Java thực tế đã cài.

### 7.3. Kiểm tra và chạy

Chạy:

~~~powershell
Set-Location C:\Apps\Tomcat\apache-tomcat-<version>
.\bin\catalina.bat version
~~~

Để chạy ở foreground và xem log:

~~~powershell
.\bin\catalina.bat run
~~~

Từ cửa sổ PowerShell khác:

~~~powershell
Test-NetConnection 127.0.0.1 -Port 8080
Invoke-WebRequest http://127.0.0.1:8080/
~~~

Khi kiểm tra hoàn tất, dừng tiến trình foreground bằng Ctrl+C. Nếu cần chạy như Windows Service, xem script và hướng dẫn service đi kèm đúng bản phát hành; cấu hình service phải chỉ rõ Java runtime, đường dẫn Tomcat và tài khoản chạy có quyền tối thiểu.

## 8. Các biến thư mục quan trọng

| Biến | Ý nghĩa | Ví dụ |
|---|---|---|
| `JAVA_HOME` | Thư mục gốc của Java runtime dùng để chạy Tomcat | `/usr/lib/jvm/java-<version>` |
| `CATALINA_HOME` | Thư mục chứa bộ binary Tomcat | `/opt/tomcat` |
| `CATALINA_BASE` | Thư mục dữ liệu cấu hình/runtime của một instance | `/var/lib/tomcat-instance-a` |

Với một instance đơn giản, `CATALINA_HOME` và `CATALINA_BASE` có thể trùng nhau. Khi chạy nhiều instance, có thể dùng chung `CATALINA_HOME` nhưng tách `CATALINA_BASE` để mỗi instance có cấu hình, log, webapps, temp và work riêng.

Không nên đặt mọi dữ liệu runtime vào một thư mục chia sẻ giữa nhiều instance. Việc tách base giúp giới hạn tác động khi nâng cấp, restart hoặc điều tra sự cố của một instance.

## 9. Kiểm tra sau cài đặt

Trước khi bàn giao một bản cài đặt, thực hiện các bước xác minh sau:

| Hạng mục | Cách kiểm tra | Kết quả mong đợi |
|---|---|---|
| Nguồn tải | Đối chiếu trang phát hành và phiên bản | Đúng nhánh và đúng gói Core |
| Checksum | SHA-512 | Khớp giá trị công bố |
| Chữ ký | GPG detached signature nếu có | Good signature từ khóa đã xác minh fingerprint |
| Archive | Kiểm tra cấu trúc và khả năng đọc | Không lỗi archive, cấu trúc thư mục hợp lý |
| Java | `java -version`, `catalina.sh version` hoặc `catalina.bat version` | Java tương thích và Tomcat hiển thị đúng phiên bản |
| Quyền | Kiểm tra owner/group và quyền ghi | Tomcat chạy bằng tài khoản riêng, chỉ ghi vào vùng runtime cần thiết |
| Connector | `ss -ltnp` hoặc `Get-NetTCPConnection` | Listening trên đúng địa chỉ/cổng dự kiến |
| HTTP | `curl` hoặc `Invoke-WebRequest` | Có response từ Connector |
| Log | Log khởi động và log Catalina | Không có lỗi khởi động, bind hoặc nạp cấu hình |

Một lần kiểm tra HTTP thành công chỉ xác nhận server nhận và trả lời được request ở điểm cuối được thử. Cần kiểm tra thêm ứng dụng thực tế, TLS, proxy, health check, session, datasource và các tích hợp trước khi coi hệ thống đã sẵn sàng production.

## 10. Những lỗi cài đặt thường gặp

### 10.1. Java không được tìm thấy hoặc sai phiên bản

Tomcat không khởi động và báo không tìm thấy Java hoặc phiên bản Java không được hỗ trợ. Kiểm tra:

- Kết quả `java -version` của tài khoản chạy Tomcat.
- `JAVA_HOME` có trỏ tới thư mục Java thực tế hay không.
- Service manager có nhận cùng biến môi trường như shell quản trị hay không.
- Phiên bản Java có đáp ứng yêu cầu của nhánh Tomcat hay không.

Không nên chỉ cập nhật `PATH` trong profile của root rồi giả định service Tomcat cũng dùng cùng môi trường.

### 10.2. Permission denied

Lỗi có thể xảy ra khi tài khoản Tomcat không đọc được binary/config hoặc không ghi được log, temp, work. Kiểm tra owner, group, quyền thư mục cha, ACL và cơ chế bảo vệ như SELinux/AppArmor. Cấp quyền đúng thư mục cần thiết; không khắc phục bằng cách mở quyền ghi toàn bộ cây cài đặt.

### 10.3. Address already in use

Một tiến trình khác đang dùng địa chỉ/cổng mà Connector cần bind. Dùng `ss -ltnp` trên Linux hoặc `Get-NetTCPConnection` trên Windows để xác định tiến trình, sau đó chọn cổng phù hợp hoặc dừng dịch vụ xung đột theo quy trình vận hành.

### 10.4. Giải nén thành thư mục lồng nhau

Một số thao tác giải nén tạo cấu trúc như `/opt/apache-tomcat-<version>/apache-tomcat-<version>/` nếu archive đã chứa thư mục gốc mà lệnh giải nén hoặc bước copy lại thêm một lớp. Kiểm tra vị trí `bin`, `conf` và `lib`; `CATALINA_HOME` phải trỏ tới thư mục chứa các thư mục đó.

### 10.5. Tải nhầm archive hoặc archive hỏng

Nếu thiếu `bin/catalina.sh`, `conf/server.xml` hoặc cấu trúc Core tiêu chuẩn, có thể đã tải nhầm gói hoặc giải nén sai. Kiểm tra tên gói, checksum, chữ ký và nội dung archive trước khi cài lại.

## 11. Nâng cấp và quay lui bằng thư mục phiên bản

Giữ mỗi bản cài đặt trong một thư mục riêng, ví dụ:

~~~text
/opt/
  apache-tomcat-<version-a>/
  apache-tomcat-<version-b>/
  tomcat -> apache-tomcat-<version-a>/
~~~

Khi nâng cấp, tải và xác minh bản mới, giải nén vào thư mục mới, chuẩn bị cấu hình và kiểm tra tương thích ứng dụng. Chỉ chuyển symlink hoặc cấu hình service sang thư mục mới sau khi đã có kế hoạch dừng, backup và kiểm tra. Nếu phát hiện lỗi, có thể quay lại thư mục phiên bản trước theo quy trình đã kiểm thử.

Không sao chép mù quáng toàn bộ `conf` từ bản cũ sang bản mới. So sánh cấu hình mẫu và ghi chú phát hành; một số thuộc tính có thể thay đổi, bị loại bỏ hoặc có mặc định mới. Các thư mục dữ liệu ứng dụng và runtime cần được quản lý riêng, có backup và kiểm soát quyền.

## 12. Ghi nhớ

Quy trình cài Tomcat từ binary distribution nên đi theo thứ tự: **chọn đúng phiên bản và gói Core → tải từ nguồn chính thức → xác minh SHA-512 và chữ ký → kiểm tra archive → giải nén vào thư mục phiên bản → cấu hình Java và quyền → chạy thử và kiểm tra log/socket/HTTP**.

Checksum giúp phát hiện archive không khớp với giá trị công bố; chữ ký số giúp xác minh khóa phát hành khi fingerprint được tin cậy. Sau khi cài đặt, cần xác nhận Tomcat đang dùng đúng Java, đúng phiên bản, bind đúng địa chỉ/cổng và chạy dưới tài khoản có quyền tối thiểu. Những bước này tạo nền tảng an toàn cho các cấu hình Connector, triển khai WAR và vận hành production ở các bài tiếp theo.
