# JAVA_HOME, PATH, JDK_JAVA_OPTIONS và JAVA_TOOL_OPTIONS

Một JVM thường được khởi chạy từ terminal, IDE, script triển khai, service manager hoặc công cụ build. Trước khi ứng dụng chạy, hệ điều hành đã quyết định executable nào được gọi và tiến trình mới nhận những biến môi trường nào. Sau đó Java launcher và JVM đọc thêm các tùy chọn khởi động để xác định phiên bản Java, classpath/module path, heap, system properties, agent và các thiết lập runtime khác.

Bốn tên thường xuất hiện trong quá trình này là **JAVA_HOME**, **PATH**, **JDK_JAVA_OPTIONS** và **JAVA_TOOL_OPTIONS**. Chúng có vai trò khác nhau:

- **JAVA_HOME** thường chỉ thư mục cài đặt JDK mà công cụ hoặc script cần sử dụng.
- **PATH** quyết định hệ điều hành tìm executable như java và javac ở đâu.
- **JDK_JAVA_OPTIONS** bổ sung tùy chọn cho Java launcher.
- **JAVA_TOOL_OPTIONS** bổ sung tùy chọn tại thời điểm JVM được tạo, thông qua cơ chế khởi tạo VM.

Hiểu đúng phạm vi của từng biến giúp tránh lỗi chạy nhầm JDK, cấu hình heap không có hiệu lực, ứng dụng chạy khác nhau giữa terminal và IDE, hoặc một tùy chọn vô tình ảnh hưởng đến nhiều tiến trình Java.

Bài học thuộc phần **Khởi động và cấu hình** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Giải thích vai trò và phạm vi của JAVA_HOME, PATH, JDK_JAVA_OPTIONS và JAVA_TOOL_OPTIONS.
- Cấu hình một JDK cụ thể trong Windows PowerShell, Command Prompt và shell Unix-like.
- Xác định executable Java thực tế được hệ điều hành chọn.
- Phân biệt tùy chọn được Java launcher xử lý với tùy chọn được JVM nhận khi khởi tạo.
- Kiểm tra phiên bản, system properties và flags của một tiến trình Java đang chạy.
- Chẩn đoán các lỗi do nhiều JDK, biến môi trường kế thừa, IDE hoặc build daemon sử dụng cấu hình khác nhau.

## 1. Quá trình khởi động và vai trò của môi trường

Một tiến trình Java thường trải qua chuỗi bước khái quát sau:

~~~text
Terminal / IDE / Service / Build tool
              |
              | đọc môi trường và cấu hình riêng
              v
        PATH tìm executable
              |
              v
          java launcher
              |
              | JDK_JAVA_OPTIONS
              | đối số dòng lệnh
              v
       Tạo và khởi tạo JVM
              ^
              | JAVA_TOOL_OPTIONS
              |
              v
     JVM nhận VM options và agents
              |
              v
       Nạp lớp và chạy ứng dụng
~~~

Đây là sơ đồ khái niệm. Một số công cụ có thể tự tìm JDK bằng cấu hình riêng, gọi trực tiếp đường dẫn executable, tạo JVM thông qua JNI hoặc chạy một daemon đã tồn tại. Vì vậy, chỉ nhìn biến môi trường trong terminal chưa đủ để khẳng định mọi tiến trình Java trên máy đang dùng cùng một cấu hình.

### Biến môi trường thuộc về tiến trình

Hệ điều hành lưu một tập biến môi trường cho mỗi tiến trình. Khi một tiến trình tạo tiến trình con, tiến trình con thường nhận bản sao môi trường tại thời điểm được tạo, có thể đã được tiến trình cha điều chỉnh.

Điều này dẫn đến ba hệ quả thực tế:

1. Thay đổi biến trong một terminal thường chỉ ảnh hưởng terminal đó và các tiến trình con được khởi chạy từ nó.
2. Một IDE hoặc service đã chạy không tự động nhận biến môi trường mới chỉ vì bạn thay đổi cấu hình hệ điều hành.
3. Build daemon hoặc ứng dụng server đã tồn tại có thể tiếp tục dùng môi trường và JVM options từ lần khởi chạy trước.

Khi sửa JAVA_HOME hoặc PATH, hãy mở terminal mới hoặc khởi động lại tiến trình cần nhận cấu hình mới. Với daemon, có thể cần dừng daemon rồi chạy lại tác vụ.

## 2. JAVA_HOME: chỉ định thư mục JDK

### JAVA_HOME là gì?

JAVA_HOME là tên biến môi trường theo quy ước được nhiều công cụ Java sử dụng để tìm thư mục cài đặt Java. Nó thường trỏ tới thư mục gốc của JDK, nơi có thư mục bin chứa các executable như java và javac.

Ví dụ cấu trúc JDK:

~~~text
C:\Program Files\Java\jdk-21
|
+-- bin
|   +-- java.exe
|   +-- javac.exe
|   +-- jcmd.exe
|   +-- jfr.exe
|
+-- conf
+-- include
+-- jmods
+-- legal
+-- lib
+-- release
~~~

Trên Linux, một đường dẫn có thể là:

~~~text
/usr/lib/jvm/temurin-21-jdk
|
+-- bin/java
+-- bin/javac
+-- conf
+-- include
+-- jmods
+-- lib
+-- release
~~~

Thông thường, đặt JAVA_HOME vào thư mục gốc JDK:

~~~text
JAVA_HOME=C:\Program Files\Java\jdk-21
~~~

Không đặt JAVA_HOME vào thư mục bin nếu công cụ mong đợi đường dẫn gốc. Ví dụ, cấu hình sau thường sai:

~~~text
JAVA_HOME=C:\Program Files\Java\jdk-21\bin
~~~

Một số script có thể có quy ước riêng, nhưng với phần lớn công cụ Java, JAVA_HOME cần trỏ tới root của JDK.

### JAVA_HOME không tự quyết định lệnh java

JAVA_HOME và PATH có quan hệ nhưng không đồng nghĩa.

- JAVA_HOME cung cấp một đường dẫn mà công cụ có thể đọc trực tiếp.
- PATH là danh sách thư mục hệ điều hành tìm kiếm khi người dùng gọi lệnh như java mà không ghi đầy đủ đường dẫn.

Nếu JAVA_HOME trỏ tới JDK 21 nhưng PATH vẫn ưu tiên JDK 17, lệnh java có thể chạy JDK 17. Một build tool có thể đọc JAVA_HOME và chạy JDK 21, trong khi terminal lại gọi JDK 17.

Để tránh trạng thái không nhất quán, thường thêm thư mục JAVA_HOME/bin lên đầu PATH trong phạm vi cần cấu hình.

### JAVA_HOME khác java.home

Trong Java, system property **java.home** cho biết vị trí runtime home mà JVM đang sử dụng. Nó là thuộc tính của tiến trình Java đang chạy.

JAVA_HOME là biến môi trường bên ngoài, được công cụ hoặc script đọc theo quy ước. Hai giá trị có thể trùng nhau, nhưng không nên coi chúng là cùng một khái niệm. Cách đóng gói JDK, symbolic link, vendor và phiên bản Java có thể khiến đường dẫn runtime hiển thị khác với đường dẫn mà người dùng đã đặt trong JAVA_HOME.

Có thể xem java.home cùng các thuộc tính runtime bằng:

~~~bash
java -XshowSettings:properties -version
~~~

Trong phần output, chú ý các thuộc tính như:

- java.version
- java.vendor
- java.home
- os.name
- os.arch

## 3. PATH: hệ điều hành tìm executable như thế nào?

Khi chạy lệnh:

~~~bash
java -version
~~~

shell yêu cầu hệ điều hành tìm executable có tên java trong các vị trí được cấu hình. Thứ tự tìm kiếm phụ thuộc hệ điều hành và shell. Nếu nhiều thư mục chứa java, executable ở vị trí được ưu tiên trước sẽ được chạy.

Ví dụ PATH có thể chứa:

~~~text
C:\Program Files\Java\jdk-17\bin
C:\Program Files\Java\jdk-21\bin
C:\Windows\System32
~~~

Nếu JDK 17 đứng trước JDK 21, lệnh java có thể gọi JDK 17 dù JAVA_HOME đang trỏ tới JDK 21.

### PATH trên Windows

Windows dùng dấu chấm phẩy để phân tách các thư mục trong PATH.

~~~text
C:\Program Files\Java\jdk-21\bin;C:\Windows\System32;...
~~~

Có thể kiểm tra lệnh sẽ được gọi trong PowerShell:

~~~powershell
Get-Command java -All
where.exe java
java -version
javac -version
~~~

- **Get-Command java -All** hiển thị các lệnh cùng tên mà PowerShell tìm thấy.
- **where.exe java** liệt kê các executable java được tìm thấy theo PATH.
- **java -version** hiển thị phiên bản runtime mà lệnh java hiện tại khởi chạy.
- **javac -version** kiểm tra compiler được tìm thấy qua PATH.

Để kiểm tra trực tiếp executable nằm trong JAVA_HOME:

~~~powershell
& "$env:JAVA_HOME\bin\java.exe" -version
& "$env:JAVA_HOME\bin\javac.exe" -version
~~~

Nếu lệnh gọi trực tiếp từ JAVA_HOME hiển thị JDK 21 nhưng **java -version** hiển thị JDK 17, vấn đề nằm ở thứ tự PATH hoặc cơ chế phân giải lệnh của shell.

### PATH trên Linux và macOS

Các hệ Unix-like thường dùng dấu hai chấm để phân tách thư mục trong PATH.

~~~bash
export JAVA_HOME=/usr/lib/jvm/temurin-21-jdk
export PATH="$JAVA_HOME/bin:$PATH"

command -v java
type -a java
java -version
javac -version
~~~

**command -v java** cho biết lệnh java được shell phân giải thành đường dẫn nào. **type -a java** có thể liệt kê nhiều kết quả, bao gồm alias hoặc function tùy shell.

Trên macOS, cách chọn JDK có thể phụ thuộc vào cách cài đặt và công cụ quản lý Java. Nếu máy có nhiều JDK, hãy kiểm tra đường dẫn được shell chọn và phiên bản thực tế thay vì chỉ giả định JAVA_HOME đã được cập nhật.

## 4. Cấu hình JAVA_HOME và PATH theo phạm vi sử dụng

### Cấu hình tạm thời trong PowerShell

Các lệnh sau chỉ thay đổi môi trường của cửa sổ PowerShell hiện tại và các tiến trình được khởi chạy từ cửa sổ đó:

~~~powershell
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-21'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

Get-Command java -All
java -version
javac -version
~~~

Dùng cách này để thử JDK trước khi thay đổi cấu hình lâu dài. Nếu đóng terminal, các thay đổi chỉ tồn tại trong phiên đó sẽ mất.

### Cấu hình tạm thời trong Command Prompt

~~~bat
set "JAVA_HOME=C:\Program Files\Java\jdk-21"
set "PATH=%JAVA_HOME%\bin;%PATH%"

where java
java -version
javac -version
~~~

Cú pháp **set "TEN=gia_tri"** giúp tránh đưa dấu cách thừa vào giá trị biến.

### Cấu hình tạm thời trong shell Unix-like

~~~bash
export JAVA_HOME=/usr/lib/jvm/temurin-21-jdk
export PATH="$JAVA_HOME/bin:$PATH"

command -v java
java -version
javac -version
~~~

Dấu ngoặc kép quanh biểu thức PATH giúp shell giữ đường dẫn có dấu cách như một giá trị hợp lệ. Dấu phân tách thư mục PATH vẫn là dấu hai chấm trên các hệ Unix-like.

### Cấu hình lâu dài

Có thể cấu hình JAVA_HOME và PATH ở cấp người dùng hoặc cấp hệ thống thông qua phần quản lý môi trường của hệ điều hành, hoặc qua file cấu hình shell như **.bashrc**, **.zshrc** tùy môi trường.

Khi cấu hình lâu dài:

- Đặt JAVA_HOME trỏ tới thư mục gốc của JDK.
- Đưa JAVA_HOME/bin vào vị trí phù hợp trong PATH.
- Tránh để nhiều đường dẫn JDK cũ đứng trước JDK đang muốn sử dụng.
- Mở terminal mới để kiểm tra môi trường được nạp lại.
- Khởi động lại IDE, service hoặc build daemon nếu chúng cần nhận giá trị mới.

Trên Windows, thao tác sửa PATH lâu dài cần giữ lại các mục đã có. Tránh thay toàn bộ PATH bằng một đường dẫn Java duy nhất, vì các công cụ hệ thống và ứng dụng khác cũng cần những mục PATH hiện tại.

## 5. JDK_JAVA_OPTIONS: bổ sung tùy chọn cho Java launcher

### Cách hoạt động

JDK_JAVA_OPTIONS được Java launcher kiểm tra khi khởi chạy lệnh java. Nội dung của biến được thêm vào trước các đối số được truyền trực tiếp cho launcher.

Biến này được hỗ trợ từ JDK 9 trở lên. Một launcher Java cũ như Java 8 không có cùng cơ chế này.

Có thể dùng biến để truyền những tùy chọn thường đặt trên dòng lệnh, ví dụ:

- **-Xms** và **-Xmx** để cấu hình heap ban đầu và tối đa.
- **-Dname=value** để tạo system property.
- **--add-opens** để điều chỉnh quyền truy cập reflective trong các trường hợp cần thiết.
- Một số tùy chọn khác được Java launcher hỗ trợ.

Ví dụ trên PowerShell:

~~~powershell
$env:JDK_JAVA_OPTIONS = '-Xms256m -Xmx1g -Dapp.env=development'
java -version
java -jar application.jar
~~~

Ví dụ trên shell Unix-like:

~~~bash
export JDK_JAVA_OPTIONS='-Xms256m -Xmx1g -Dapp.env=development'
java -version
java -jar application.jar
~~~

Khi biến được nhận diện, Java launcher thường in thông báo cho biết đã đọc JDK_JAVA_OPTIONS. Vì vậy, thông báo này có thể xuất hiện trước output của ứng dụng.

### Phạm vi tác động

JDK_JAVA_OPTIONS được xử lý ở tầng Java launcher. Nó phù hợp khi bạn muốn bổ sung tùy chọn cho các lần chạy đi qua launcher java và môi trường của tiến trình đó có chứa biến này.

Ví dụ:

~~~bash
java -jar application.jar
~~~

~~~bash
java -cp "app.jar:lib/*" com.example.Main
~~~

Cả hai lệnh đều gọi Java launcher, nên biến có thể được áp dụng khi launcher đọc môi trường.

Tuy nhiên, không nên kết luận rằng mọi JVM trên máy đều nhận JDK_JAVA_OPTIONS. Một ứng dụng native nhúng JVM, một service dùng cơ chế tạo VM riêng hoặc một tiến trình không kế thừa biến môi trường có thể không chịu tác động theo cách này. Công cụ build cũng có thể có cấu hình JVM riêng hoặc chạy daemon được tạo từ một môi trường khác.

### Khi nào nên dùng?

JDK_JAVA_OPTIONS hữu ích khi:

- Cần thử một bộ JVM options trong terminal mà không sửa script chạy ứng dụng.
- Muốn bổ sung system property cho các lệnh java trong một phiên terminal.
- Muốn cấu hình heap hoặc module access cho một số lần khởi chạy có cùng môi trường.

Không nên đặt một bộ tùy chọn chung quá rộng nếu cùng terminal đó còn khởi chạy nhiều ứng dụng Java có yêu cầu khác nhau. Ví dụ, cấu hình **-Xmx1g** có thể không phù hợp với một công cụ nhỏ hoặc một service có giới hạn bộ nhớ khác.

## 6. JAVA_TOOL_OPTIONS: bổ sung tùy chọn khi JVM được tạo

### Cách hoạt động

JAVA_TOOL_OPTIONS được JVM kiểm tra trong quá trình khởi tạo VM thông qua giao diện JNI invocation. Do được đọc ở tầng tạo JVM, biến này có thể hữu ích khi không dễ thay đổi dòng lệnh khởi chạy, hoặc khi một tiến trình tạo JVM thông qua JNI.

Ví dụ:

~~~powershell
$env:JAVA_TOOL_OPTIONS = '-Xmx1g -Dapp.trace.enabled=true'
java -version
java -jar application.jar
~~~

~~~bash
export JAVA_TOOL_OPTIONS='-Xmx1g -Dapp.trace.enabled=true'
java -version
java -jar application.jar
~~~

Khi JVM nhận biến này, thường có thông báo **Picked up JAVA_TOOL_OPTIONS** trong output. Đây là dấu hiệu hữu ích khi kiểm tra một tiến trình có đọc biến hay không.

### Phạm vi tác động

Vì được đọc khi JVM được tạo, JAVA_TOOL_OPTIONS có thể ảnh hưởng đến nhiều cách khởi tạo JVM hơn so với biến chỉ được Java launcher xử lý. Ví dụ, nó có thể tác động tới JVM được tạo gián tiếp bởi một công cụ Java hoặc JVM nhúng, miễn là tiến trình tạo VM nhận biến môi trường và implementation cho phép tùy chọn đó.

Các giá trị được đưa vào cần là tùy chọn JVM phù hợp. JAVA_TOOL_OPTIONS không thay thế các đối số của Java launcher dùng để chọn main class, classpath hoặc chạy file JAR. Những quyết định thuộc tầng launcher vẫn phải được cấu hình ở đúng nơi.

### Khi nào nên dùng?

JAVA_TOOL_OPTIONS có thể hữu ích khi:

- Cần áp dụng một số VM options cho JVM được khởi tạo gián tiếp.
- Muốn bật một agent hoặc tùy chọn chẩn đoán cho một tiến trình trong môi trường kiểm soát.
- Không thể dễ dàng sửa dòng lệnh tạo JVM nhưng có thể kiểm soát môi trường của tiến trình.

Cần thận trọng khi đặt biến ở phạm vi người dùng hoặc hệ thống. Một IDE, công cụ build, ứng dụng desktop và service đều có thể kế thừa biến này, khiến nhiều JVM cùng nhận một cấu hình ngoài dự kiến.

## 7. So sánh bốn biến môi trường

| Biến | Vai trò chính | Thành phần đọc | Phạm vi cần nhớ |
|---|---|---|---|
| JAVA_HOME | Chỉ đường dẫn cài đặt JDK theo quy ước | Build tool, script, IDE hoặc service manager | Không tự quyết định executable mà lệnh java trên PATH sẽ chạy |
| PATH | Tìm executable theo tên lệnh | Hệ điều hành và shell | Thứ tự đường dẫn có thể làm chọn nhầm JDK |
| JDK_JAVA_OPTIONS | Thêm tùy chọn vào đối số Java launcher | Java launcher, JDK 9+ | Áp dụng cho lần chạy đi qua launcher và nhận biến môi trường |
| JAVA_TOOL_OPTIONS | Thêm VM options lúc tạo JVM | Cơ chế khởi tạo JVM qua JNI | Có thể tác động rộng hơn tới JVM được tạo gián tiếp hoặc nhúng |

Một ví dụ dễ nhầm là JAVA_HOME đã trỏ tới JDK 21, nhưng PATH vẫn ưu tiên JDK 17. Trong trường hợp đó, công cụ đọc JAVA_HOME có thể chọn JDK 21 trong khi terminal chạy java lại gọi JDK 17.

Một ví dụ khác là JDK_JAVA_OPTIONS được đặt trong terminal nhưng một IDE đã chạy từ trước không nhận biến mới. Mở terminal bên trong IDE cũng không đảm bảo môi trường giống terminal bên ngoài nếu IDE có cấu hình riêng.

## 8. Thứ tự và cách phối hợp các nguồn tùy chọn

Khi JVM khởi động, cấu hình có thể đến từ nhiều nơi:

- Biến môi trường của tiến trình.
- Đối số dòng lệnh của Java launcher.
- Script khởi chạy hoặc cấu hình service.
- Cấu hình JVM của IDE hoặc build tool.
- Tùy chọn do công cụ tạo JVM thông qua JNI cung cấp.

JDK_JAVA_OPTIONS được Java launcher đưa vào trước các đối số dòng lệnh. JAVA_TOOL_OPTIONS được xử lý ở giai đoạn khởi tạo JVM. Chúng không phải hai cách viết khác nhau của cùng một cơ chế.

Không nên đặt cùng một tùy chọn với các giá trị mâu thuẫn ở nhiều nơi. Ví dụ, nếu một nơi đặt **-Xmx1g** và nơi khác đặt **-Xmx4g**, việc suy đoán giá trị cuối cùng từ tên biến sẽ dễ dẫn đến nhầm lẫn khi công cụ còn chèn thêm tùy chọn riêng. Hãy kiểm tra lệnh thực tế và flags mà JVM đang sử dụng.

### JAVA_OPTS không phải biến chuẩn của JVM

Nhiều script và công cụ sử dụng tên JAVA_OPTS để gom các tùy chọn Java. Tuy nhiên, đây thường là quy ước do script hoặc công cụ định nghĩa, không phải một biến môi trường chuẩn mà mọi Java launcher hoặc JVM tự động đọc.

Ví dụ, một script có thể gọi:

~~~bash
java $JAVA_OPTS -jar application.jar
~~~

Trong trường hợp đó, JAVA_OPTS có tác dụng vì chính script đưa nội dung của nó vào dòng lệnh. Một công cụ khác có thể bỏ qua biến này hoàn toàn.

Tương tự, các công cụ build như Maven và Gradle có thể cung cấp biến hoặc file cấu hình riêng để đặt JVM options cho tiến trình build hoặc daemon. Hãy kiểm tra cơ chế cấu hình của công cụ đang dùng thay vì giả định mọi biến có tên chứa JAVA đều được JVM nhận.

## 9. Ví dụ cấu hình theo tình huống

### Tình huống A: chạy ứng dụng bằng một JDK cụ thể

PowerShell:

~~~powershell
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-21'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

java -version
javac -version
java -jar application.jar
~~~

Shell Unix-like:

~~~bash
export JAVA_HOME=/usr/lib/jvm/temurin-21-jdk
export PATH="$JAVA_HOME/bin:$PATH"

java -version
javac -version
java -jar application.jar
~~~

Mục tiêu là làm cho cả JAVA_HOME và executable được tìm qua PATH cùng trỏ tới JDK mong muốn.

### Tình huống B: bổ sung heap và system property cho các lệnh java trong phiên terminal

PowerShell:

~~~powershell
$env:JDK_JAVA_OPTIONS = '-Xms512m -Xmx2g -Dapp.env=staging'
java -jar application.jar
~~~

Shell Unix-like:

~~~bash
export JDK_JAVA_OPTIONS='-Xms512m -Xmx2g -Dapp.env=staging'
java -jar application.jar
~~~

Mục tiêu là thêm các tùy chọn ở tầng launcher cho những lần gọi java kế tiếp trong môi trường này.

### Tình huống C: thử tùy chọn VM cho JVM được tạo gián tiếp

~~~bash
export JAVA_TOOL_OPTIONS='-Ddiagnostic.mode=true'
./run-build-or-service.sh
~~~

Nếu tiến trình bên trong script tạo JVM và kế thừa biến môi trường, JVM có thể nhận system property này. Kiểm tra thông báo **Picked up JAVA_TOOL_OPTIONS** và xác minh property trong đúng tiến trình.

Không đặt biến chẩn đoán ở phạm vi toàn hệ thống nếu chỉ cần thử với một ứng dụng. Sau khi hoàn tất, bỏ biến khỏi phiên terminal hoặc cấu hình môi trường đã dùng.

## 10. Xác minh cấu hình Java thực tế

Đừng chỉ kiểm tra giá trị biến. Hãy kiểm tra executable, phiên bản và trạng thái của JVM đang chạy.

### Bước 1: xem giá trị biến môi trường

PowerShell:

~~~powershell
$env:JAVA_HOME
$env:Path
$env:JDK_JAVA_OPTIONS
$env:JAVA_TOOL_OPTIONS
~~~

Shell Unix-like:

~~~bash
printf '%s\n' "$JAVA_HOME"
printf '%s\n' "$PATH"
printf '%s\n' "$JDK_JAVA_OPTIONS"
printf '%s\n' "$JAVA_TOOL_OPTIONS"
~~~

Những lệnh này cho biết môi trường của shell hiện tại. Chúng không chứng minh một IDE hoặc service khác nhận cùng giá trị.

### Bước 2: xác định executable

Windows:

~~~powershell
Get-Command java -All
where.exe java
Get-Command javac -All
where.exe javac
~~~

Linux hoặc macOS:

~~~bash
command -v java
type -a java
command -v javac
type -a javac
~~~

Nếu có nhiều kết quả, kiểm tra thứ tự ưu tiên và đường dẫn thực tế.

### Bước 3: kiểm tra phiên bản runtime và compiler

~~~bash
java -version
javac -version
~~~

Nếu runtime và compiler có phiên bản khác nhau, kiểm tra PATH và cấu hình riêng của công cụ build. Một ứng dụng có thể chạy được với runtime nhưng build thất bại nếu compiler được tìm thấy từ một JDK khác.

### Bước 4: xem system properties và runtime flags

~~~bash
java -XshowSettings:properties -version
java -XX:+PrintFlagsFinal -version
~~~

Lệnh đầu hiển thị các system properties và thông tin runtime. Trên HotSpot, lệnh sau in các VM flags cuối cùng mà JVM báo cáo cho lần khởi chạy đó. Đây là cách hữu ích để xác nhận một số giá trị như heap size và các thiết lập VM.

### Bước 5: kiểm tra một JVM đang chạy

Nếu có quyền truy cập tiến trình và dùng JDK có công cụ chẩn đoán tương ứng:

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.system_properties
~~~

- **VM.command_line** hiển thị thông tin dòng lệnh khởi chạy mà JVM ghi nhận.
- **VM.flags** hiển thị các VM flags đang áp dụng.
- **VM.system_properties** hiển thị system properties của tiến trình.

Các lệnh này không phải công cụ liệt kê đầy đủ biến môi trường của hệ điều hành. Muốn xác minh JAVA_HOME hoặc các biến môi trường của tiến trình, cần dùng công cụ hệ điều hành phù hợp với quyền truy cập hiện có.

Việc kết hợp jcmd với GC log, thread dump, heap dump hoặc JFR giúp đặt các flags khởi động vào bối cảnh runtime thực tế. Ví dụ, khi điều tra heap không đạt mức mong muốn, hãy xác nhận **-Xms** và **-Xmx** đang có hiệu lực trước khi thay đổi chiến lược GC hoặc phân tích allocation.

## 11. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| JAVA_HOME đúng nhưng java chạy sai phiên bản | PATH ưu tiên một JDK khác | Dùng where.exe java hoặc type -a java, đưa đúng bin lên trước PATH |
| Công cụ báo không tìm thấy JDK | JAVA_HOME trỏ sai thư mục hoặc chỉ tới bin | Kiểm tra thư mục gốc có bin/java và bin/javac |
| java chạy được nhưng javac không có | PATH đang trỏ tới runtime hoặc một cài đặt không có compiler | Kiểm tra JDK đầy đủ và where.exe javac hoặc command -v javac |
| Terminal dùng JDK mới nhưng IDE dùng JDK cũ | IDE có cấu hình JDK riêng hoặc đã chạy trước khi môi trường đổi | Kiểm tra cấu hình Project SDK, Gradle/Maven JVM và khởi động lại IDE nếu cần |
| Thay JAVA_HOME nhưng service không thay đổi | Service manager giữ môi trường riêng hoặc service chưa khởi động lại | Kiểm tra cấu hình service và restart tiến trình theo quy trình vận hành |
| JDK_JAVA_OPTIONS không có tác dụng | Java launcher quá cũ, tiến trình không kế thừa biến hoặc không đi qua launcher đó | Xác nhận phiên bản executable, môi trường của tiến trình và thông báo launcher |
| JAVA_TOOL_OPTIONS tác động tới công cụ không mong muốn | Biến được kế thừa bởi nhiều tiến trình tạo JVM | Giới hạn biến vào một phiên hoặc một service; bỏ biến sau khi chẩn đoán |
| JVM báo tùy chọn không hợp lệ | Tùy chọn không được phiên bản hoặc implementation hỗ trợ, hoặc đặt sai tầng | Kiểm tra tài liệu của JDK đang chạy và loại bỏ option không tương thích |
| Heap thực tế khác kỳ vọng | Có nhiều nguồn cung cấp -Xms hoặc -Xmx | Dùng jcmd <pid> VM.flags và xem cấu hình khởi chạy thực tế |
| Build vẫn dùng JDK cũ sau khi đổi biến | Daemon build cũ còn sống hoặc công cụ chọn JVM riêng | Dừng daemon theo cách của công cụ, kiểm tra JVM được cấu hình cho build rồi chạy lại |

### Lỗi JAVA_HOME trỏ vào bin

Giả sử cấu hình:

~~~text
JAVA_HOME=C:\Program Files\Java\jdk-21\bin
~~~

Một công cụ có thể nối thêm bin/java vào giá trị này và tìm nhầm đường dẫn:

~~~text
C:\Program Files\Java\jdk-21\bin\bin\java
~~~

Sửa JAVA_HOME thành thư mục gốc:

~~~text
JAVA_HOME=C:\Program Files\Java\jdk-21
~~~

Sau đó kiểm tra:

~~~powershell
Test-Path "$env:JAVA_HOME\bin\java.exe"
Test-Path "$env:JAVA_HOME\bin\javac.exe"
~~~

### Lỗi PATH chứa nhiều JDK

Nếu where.exe java trả về nhiều đường dẫn, Windows có thể đang ưu tiên executable đầu tiên. Trên Linux hoặc macOS, type -a java có thể cho thấy nhiều executable hoặc một alias.

Không cần gỡ tất cả JDK để giải quyết tình huống này. Hãy xác định JDK cần dùng, chỉnh thứ tự PATH trong phạm vi phù hợp và xác minh lại bằng java -version.

### Lỗi biến môi trường trong IDE hoặc build daemon

Một IDE thường có thể cấu hình JDK cho project, cho terminal tích hợp và cho build tool theo các mục riêng. Vì vậy, có thể xảy ra tình huống:

- Terminal ngoài IDE chạy JDK 21.
- Project SDK đang chọn JDK 17.
- Gradle daemon vẫn dùng JDK đã được chọn ở lần khởi chạy trước.

Khi điều tra, ghi nhận riêng runtime của IDE, compiler của project và JVM của build daemon. Đừng suy ra cả ba cùng dùng một JDK từ một lệnh java -version duy nhất.

## 12. Phạm vi, bảo mật và vận hành

### Tránh đặt tùy chọn quá rộng

JAVA_TOOL_OPTIONS và JDK_JAVA_OPTIONS có thể tác động tới nhiều ứng dụng nếu được đặt ở phạm vi rộng và các tiến trình đó kế thừa biến môi trường.

Một tùy chọn heap phù hợp với service này có thể không phù hợp với công cụ build khác. Một agent phục vụ profiling có thể làm thay đổi hành vi hoặc overhead của nhiều JVM. Vì vậy, ưu tiên đặt tùy chọn trong script, cấu hình service, cấu hình IDE hoặc một phiên terminal có phạm vi rõ ràng.

### Không đưa bí mật vào biến tùy chọn

Không đặt mật khẩu, token hoặc thông tin xác thực trong system property hoặc chuỗi tùy chọn khởi động. Giá trị cấu hình có thể xuất hiện trong log, thông tin tiến trình, báo cáo chẩn đoán hoặc công cụ quản trị. Hãy dùng cơ chế quản lý secret phù hợp với môi trường triển khai.

### Chọn JDK nhất quán trong môi trường triển khai

Một ứng dụng có thể được build bằng một JDK và chạy trên một runtime khác. Cần xác định rõ:

- JDK dùng để compile.
- JDK dùng để chạy ứng dụng.
- JDK dùng bởi công cụ build hoặc daemon.
- JDK dùng bởi service manager hoặc container runtime.

Sự khác biệt phiên bản có thể làm thay đổi API khả dụng, bytecode target, hành vi launcher, tùy chọn VM hoặc khả năng tương thích của agent.

## 13. Bài tập tự kiểm tra

### Bài 1: JAVA_HOME và PATH khác nhau

Máy có JDK 17 và JDK 21. JAVA_HOME trỏ tới JDK 21 nhưng java -version hiển thị Java 17.

**Câu hỏi:** Vì sao tình huống này có thể xảy ra? Dùng những lệnh nào để xác định executable đang được gọi và sửa thứ tự PATH?

**Gợi ý:** Kiểm tra where.exe java trên Windows hoặc type -a java trên Linux/macOS.

### Bài 2: Chọn biến cho từng mục tiêu

Bạn muốn bổ sung **-Dapp.env=staging** cho những lần gọi java trong một terminal. Một ứng dụng khác lại tạo JVM thông qua JNI và bạn không kiểm soát trực tiếp dòng lệnh tạo VM.

**Câu hỏi:** Trường hợp nào phù hợp với JDK_JAVA_OPTIONS và trường hợp nào có thể dùng JAVA_TOOL_OPTIONS? Giải thích phạm vi của từng biến.

### Bài 3: Vì sao IDE vẫn dùng JDK cũ?

Bạn đã đổi JAVA_HOME và mở terminal mới. Terminal ngoài IDE chạy JDK 21, nhưng build trong IDE vẫn chạy JDK 17.

**Câu hỏi:** Hãy liệt kê những cấu hình cần kiểm tra và giải thích vì sao daemon đã chạy có thể tiếp tục dùng môi trường cũ.

### Bài 4: Kiểm tra heap size

Ứng dụng được kỳ vọng chạy với **-Xmx2g**, nhưng biểu đồ heap của tiến trình không giống mong đợi.

**Câu hỏi:** Bạn sẽ kiểm tra biến môi trường, dòng lệnh, VM flags và system properties bằng công cụ nào? Vì sao không nên chỉ nhìn giá trị JAVA_TOOL_OPTIONS?

### Bài 5: Biến toàn cục gây tác động ngoài ý muốn

Một máy build đặt JAVA_TOOL_OPTIONS ở cấp hệ thống để bật agent profiling. Sau đó IDE và một service Java khác cũng nhận agent này.

**Câu hỏi:** Vì sao các tiến trình này cùng chịu tác động? Hãy đề xuất cách giới hạn cấu hình vào đúng tiến trình cần profiling.

## 14. Ghi nhớ khi cấu hình môi trường Java

Khi một ứng dụng khởi chạy sai JDK hoặc nhận sai JVM options, hãy lần theo quá trình từ ngoài vào trong:

1. Xác định tiến trình khởi chạy là terminal, IDE, service manager hay build tool.
2. Kiểm tra môi trường mà chính tiến trình đó nhận được.
3. Kiểm tra PATH để biết executable nào được gọi.
4. Kiểm tra JAVA_HOME để biết công cụ nào có thể đang chọn JDK từ biến này.
5. Xác định JDK_JAVA_OPTIONS và JAVA_TOOL_OPTIONS có được kế thừa và đọc hay không.
6. Xác minh phiên bản, system properties và VM flags của JVM thực tế.
7. Kiểm tra daemon hoặc service cũ nếu cấu hình mới chưa có hiệu lực.

JAVA_HOME giúp công cụ tìm JDK, PATH giúp hệ điều hành tìm executable, JDK_JAVA_OPTIONS bổ sung tùy chọn ở tầng Java launcher, còn JAVA_TOOL_OPTIONS bổ sung tùy chọn khi JVM được tạo. Xác định đúng thành phần đọc từng biến là bước đầu để cấu hình runtime nhất quán và điều tra chính xác những sai lệch khi khởi động Java.
