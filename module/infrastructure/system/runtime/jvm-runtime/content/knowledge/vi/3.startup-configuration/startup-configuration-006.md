# Phân biệt tùy chọn chuẩn, -X, -XX và mức hỗ trợ theo triển khai

Khi khởi chạy một ứng dụng Java, ta thường truyền các tùy chọn để chọn classpath, đặt system property, bật assertion, điều chỉnh heap, cấu hình GC hoặc bật ghi log. Các tùy chọn này không có cùng mức độ bảo đảm. Một số thuộc nhóm chuẩn của lệnh java; một số mang tiền tố -X và được xem là tùy chọn mở rộng; nhóm -XX thường chứa các cờ nâng cao phụ thuộc vào JVM và phiên bản cụ thể.

Phân biệt đúng các nhóm giúp cấu hình ứng dụng có thể chuyển giữa các môi trường, tránh lỗi khởi động khi đổi JDK hoặc nhà cung cấp JVM, và hiểu vì sao một cờ chạy được trên máy phát triển nhưng không được runtime production nhận diện. Đây là kiến thức nền tảng của phần khởi động và cấu hình trong module RUNTIME_JVM_RUNTIME, nơi ta tìm hiểu cách JVM nạp lớp, thực thi bytecode, quản lý bộ nhớ, GC và luồng.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích ý nghĩa của nhóm Standard Options, tùy chọn -X và cờ -XX.
- Nhận biết khác biệt giữa tùy chọn của Java launcher, cờ của JVM và tham số của ứng dụng.
- Đánh giá mức độ di động của một cấu hình giữa các JVM, nhà cung cấp và phiên bản JDK.
- Kiểm tra runtime thực tế và xác minh cờ có được hỗ trợ hay không.
- Tổ chức cấu hình khởi chạy sao cho dễ kiểm soát, chẩn đoán và triển khai.

## 1. Trước hết, cần hiểu lệnh java nhận những loại đối số nào

Lệnh java vừa là chương trình khởi chạy ứng dụng, vừa khởi tạo JVM. Vì thế, dòng lệnh có thể chứa nhiều nhóm đối số:

~~~text
java [JVM / launcher options] <main-class | -jar app.jar | -m module>
     [application arguments...]
~~~

Ví dụ:

~~~bash
java -Xms512m -Xmx2g -Dapp.env=production -XX:+UseG1GC -jar service.jar --port=8080
~~~

Trong ví dụ này:

- -Xms512m, -Xmx2g và -XX:+UseG1GC là tùy chọn dành cho runtime JVM.
- -Dapp.env=production đặt một system property mà mã Java có thể đọc bằng System.getProperty("app.env").
- -jar service.jar yêu cầu launcher chạy ứng dụng từ JAR.
- --port=8080 nằm sau tên JAR nên được chuyển cho phương thức main của ứng dụng. Đây là tham số ứng dụng, không phải cờ cấu hình JVM.

Vị trí đối số rất quan trọng. Những tùy chọn JVM phải được đặt trước lớp chính, -jar hoặc lựa chọn khởi chạy module. Nếu đặt một chuỗi sau tên JAR, launcher thường chuyển chuỗi đó cho ứng dụng thay vì dùng nó để cấu hình JVM.

Không phải mọi đối số xuất hiện trên dòng lệnh java đều là cờ của JVM. Chẳng hạn, -cp và --class-path là tùy chọn launcher để tìm lớp; -D thiết lập system property; -Xmx điều chỉnh heap; còn --port trong ví dụ là tham số do ứng dụng tự định nghĩa.

## 2. Nhóm tùy chọn chuẩn (Standard Options)

Trong tài liệu của lệnh java, **Standard Options** là nhóm tùy chọn được định nghĩa để các triển khai Java Virtual Machine nhận biết theo hợp đồng chuẩn của launcher. Đây là lựa chọn nên ưu tiên khi cần cấu hình có tính di động giữa các môi trường Java tương thích.

Một số tùy chọn chuẩn thường gặp:

| Tùy chọn | Mục đích |
|---|---|
| -cp, -classpath, --class-path | Chỉ định classpath để tìm lớp và tài nguyên |
| -Dname=value | Đặt system property |
| -ea, -enableassertions | Bật assertion |
| -da, -disableassertions | Tắt assertion |
| -esa, -enablesystemassertions | Bật assertion trong các lớp hệ thống |
| -dsa, -disablesystemassertions | Tắt assertion trong các lớp hệ thống |
| --module-path, -p | Chỉ định module path |
| --add-modules | Bổ sung module vào tập module gốc |
| -agentlib, -agentpath | Nạp native agent theo cơ chế agent của JVM |
| -javaagent | Nạp Java agent |
| -version, --version | In thông tin phiên bản rồi kết thúc |
| -help, --help, -? | Hiển thị hướng dẫn sử dụng |

Danh sách và cách viết cụ thể có thể được mở rộng theo phiên bản Java. Hãy xem tài liệu lệnh java đi kèm đúng JDK đang triển khai khi cần danh sách đầy đủ.

### 2.1. System property với -D

-D là một ví dụ quan trọng vì nó không có tiền tố -X hay -XX, nhưng vẫn là tùy chọn chuẩn của launcher:

~~~bash
java -Dapp.env=staging -Dfeature.invoice=true -jar service.jar
~~~

Trong mã Java:

~~~java
String environment = System.getProperty("app.env", "local");
boolean invoiceEnabled =
        Boolean.parseBoolean(System.getProperty("feature.invoice", "false"));
~~~

-D chỉ đặt giá trị vào vùng system properties. Nó không tự làm cho JVM hoặc framework hiểu một thuộc tính bất kỳ. Ứng dụng hoặc thư viện phải chủ động đọc và diễn giải thuộc tính đó.

### 2.2. Assertion

Assertion giúp kiểm tra giả định trong mã khi phát triển hoặc kiểm thử:

~~~bash
java -ea -jar service.jar
~~~

Ví dụ trong Java:

~~~java
public int calculateTotal(int quantity, int unitPrice) {
    assert quantity >= 0 : "quantity must not be negative";
    return quantity * unitPrice;
}
~~~

Nếu assertion không được bật, biểu thức assertion không được thực thi. Vì vậy, không dùng assertion để thay thế kiểm tra đầu vào cần thiết trong production hoặc cơ chế xử lý lỗi nghiệp vụ.

## 3. Tùy chọn mở rộng có tiền tố -X

Nhóm -X thường được tài liệu Java launcher gọi là **Extra Options** hoặc tùy chọn không chuẩn. Chúng hữu ích trong vận hành JVM nhưng không có cùng cam kết tương thích như Standard Options. Tên, hành vi hoặc khả năng hỗ trợ có thể thay đổi giữa các phiên bản và triển khai.

Một số ví dụ quen thuộc trên HotSpot:

| Tùy chọn | Mục đích thường gặp |
|---|---|
| -Xms512m | Kích thước heap ban đầu |
| -Xmx2g | Giới hạn heap tối đa |
| -Xss1m | Kích thước stack cho mỗi luồng Java |
| -Xint | Chạy ở chế độ thông dịch, không dùng biên dịch JIT thông thường |
| -Xlog:gc* | Cấu hình unified logging cho GC trên các HotSpot JDK hỗ trợ |
| -XshowSettings:properties | Hiển thị các thiết lập runtime, gồm system properties |

Ví dụ:

~~~bash
java -Xms512m -Xmx2g -Xss1m -jar service.jar
~~~

Trong đó:

- -Xms ảnh hưởng đến kích thước heap ban đầu.
- -Xmx đặt giới hạn heap tối đa.
- -Xss đặt kích thước stack cho mỗi luồng Java; tổng vùng stack của tiến trình còn phụ thuộc số lượng luồng và cách triển khai.

Các cờ trên rất phổ biến trong HotSpot, nhưng tiền tố -X không có nghĩa mọi JVM phải hỗ trợ chúng. Khi chuyển ứng dụng sang một JVM khác, cần xác minh từng cờ trên runtime đích.

### 3.1. Unified logging là ví dụ phụ thuộc phiên bản

Trên HotSpot từ JDK 9, unified logging cung cấp cú pháp thống nhất để chọn tag, mức log và đích ghi. Ví dụ:

~~~bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar service.jar
~~~

Lệnh này yêu cầu ghi các thông điệp thuộc nhóm tag GC vào gc.log, kèm thời gian, uptime, mức log và tag. Cú pháp -Xlog gắn với hệ thống unified logging của HotSpot; không được giả định một JVM khác hoặc một phiên bản cũ hơn sẽ hỗ trợ cùng cú pháp.

Khi cần triển khai trên nhiều phiên bản, hãy kiểm tra tài liệu của JDK đích. Một cấu hình logging của JDK cũ có thể sử dụng các cờ khác và không thể thay thế máy móc bằng một chuỗi -Xlog.

## 4. Cờ nâng cao có tiền tố -XX

Trong HotSpot, nhóm -XX chứa nhiều **advanced options** dùng để điều chỉnh hành vi nội bộ của VM. Chúng có thể tác động đến GC, JIT, heap, Metaspace, locking, compiler và các cơ chế runtime khác.

Các dạng cú pháp thường gặp:

~~~text
-XX:+FlagName
-XX:-FlagName
-XX:FlagName=value
~~~

- Dấu + thường bật một cờ boolean.
- Dấu - thường tắt một cờ boolean.
- =value đặt giá trị cho cờ có tham số.

Ví dụ:

~~~bash
java -XX:+UseG1GC -XX:MaxGCPauseMillis=200 -XX:MaxMetaspaceSize=256m -jar service.jar
~~~

Trong ví dụ:

- UseG1GC yêu cầu sử dụng G1 collector trên HotSpot có hỗ trợ cờ này.
- MaxGCPauseMillis đặt mục tiêu thời gian pause để G1 cân nhắc trong chính sách điều khiển; đây không phải cam kết mọi lần pause đều ngắn hơn 200 ms.
- MaxMetaspaceSize đặt giới hạn cho Metaspace.

Đây là các cờ nâng cao và cần được xác minh trên phiên bản HotSpot đang dùng. Một số cờ -XX chỉ có trong một số phiên bản, có thể bị đánh dấu deprecated, bị loại bỏ, đổi mặc định hoặc đổi cách hoạt động. Một số cờ chẩn đoán và thử nghiệm còn yêu cầu bật quyền tương ứng trước khi sử dụng.

### 4.1. Cờ chẩn đoán và thử nghiệm

HotSpot phân loại một số cờ là diagnostic hoặc experimental. Tùy cờ và phiên bản, có thể cần mở khóa trước:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintFlagsFinal -version
~~~

Để dùng một cờ thử nghiệm, HotSpot có thể yêu cầu:

~~~text
-XX:+UnlockExperimentalVMOptions
~~~

Các cờ mở khóa không làm cho mọi cờ trở nên hợp lệ. Chúng chỉ cho phép truy cập nhóm cờ tương ứng nếu runtime đó có triển khai. Hãy đặt tùy chọn mở khóa trước cờ cần sử dụng và kiểm tra tài liệu của đúng bản JDK.

Không nên bật một cờ diagnostic hoặc experimental trong production chỉ vì tìm thấy ví dụ trên Internet. Trước tiên cần hiểu mục đích, tác động, mức hỗ trợ và cách hoàn tác cấu hình.

## 5. So sánh ba nhóm và mức độ di động

Ba nhóm có thể được phân biệt theo mức độ bảo đảm và phạm vi hỗ trợ:

| Nhóm | Đặc điểm | Mức di động |
|---|---|---|
| Standard Options | Được định nghĩa trong nhóm tùy chọn chuẩn của lệnh Java; dùng cho các tác vụ launcher và JVM phổ biến | Cao nhất giữa các triển khai Java tương thích |
| -X | Tùy chọn mở rộng/không chuẩn; thường phục vụ cấu hình runtime hoặc chẩn đoán | Không được bảo đảm; phụ thuộc JVM và phiên bản |
| -XX | Cờ nâng cao, thường điều khiển chi tiết nội bộ của HotSpot | Thấp; phụ thuộc triển khai, phiên bản và loại cờ |

Mức di động ở đây nói về khả năng nhận diện và ý nghĩa của tùy chọn trên các runtime. Nó không có nghĩa một tùy chọn chuẩn sẽ luôn tạo ra cùng hiệu năng hoặc cùng kết quả vận hành trên mọi máy.

### 5.1. Triển khai JVM khác nhau có thể có tập cờ khác nhau

HotSpot và Eclipse OpenJ9 là hai triển khai JVM có cách tổ chức runtime và tập tùy chọn riêng. Một cờ -XX của HotSpot có thể không tồn tại trong OpenJ9; OpenJ9 có thể cung cấp tùy chọn khác để điều khiển cùng một mục tiêu. Ngay cả các cờ -X phổ biến cũng cần được kiểm tra thay vì suy luận rằng chúng được hỗ trợ đồng nhất.

Tên nhà cung cấp JDK cũng không luôn cho biết đầy đủ loại JVM. Nhiều bản phân phối JDK khác nhau có thể dựa trên cùng một triển khai HotSpot; ngược lại, hai môi trường đều chạy Java nhưng có thể dùng các JVM khác nhau. Vì vậy, cần kiểm tra runtime thực tế thay vì chỉ nhìn tên gói cài đặt.

### 5.2. Cùng một cờ vẫn có thể khác theo phiên bản

Một tùy chọn có thể:

- Có mặt ở phiên bản này nhưng bị loại bỏ ở phiên bản khác.
- Được hỗ trợ nhưng có giá trị mặc định khác.
- Được giữ tên nhưng thay đổi phạm vi hoặc cách diễn giải.
- Trở nên dư thừa vì JVM đã tự chọn cấu hình phù hợp (ergonomics).
- Bị từ chối nếu cờ chỉ dành cho một collector hoặc compiler không được bật.

Ví dụ, mặc định GC thay đổi theo dòng JDK và cấu hình heap. Nếu ứng dụng ép một collector bằng -XX:+UseG1GC, hãy xác nhận collector đó có trong runtime và việc ép chọn có thực sự cần thiết. Cấu hình cũ không nên được sao chép nguyên trạng sang JDK mới mà không kiểm tra.

## 6. Cách kiểm tra một tùy chọn có được hỗ trợ hay không

Không có một lệnh duy nhất liệt kê đầy đủ và thống nhất mọi cờ của tất cả JVM. Hãy dùng công cụ phù hợp với runtime đang chạy.

### Bước 1: Xác định Java đang được gọi

~~~bash
java -version
~~~

Lệnh này hiển thị thông tin phiên bản và thường cho biết nhà cung cấp hoặc loại runtime. Trong môi trường có nhiều JDK, hãy chắc chắn tiến trình triển khai thực sự dùng đúng executable mà bạn vừa kiểm tra.

Có thể đọc thêm thông tin từ bên trong ứng dụng:

~~~java
public class RuntimeInfo {
    public static void main(String[] args) {
        System.out.println("java.version = " +
                System.getProperty("java.version"));
        System.out.println("java.vm.name = " +
                System.getProperty("java.vm.name"));
        System.out.println("java.vm.vendor = " +
                System.getProperty("java.vm.vendor"));
        System.out.println("java.vm.version = " +
                System.getProperty("java.vm.version"));
    }
}
~~~

Các thuộc tính này giúp nhận diện phiên bản Java, tên VM, nhà cung cấp và phiên bản VM mà chính tiến trình đang sử dụng.

### Bước 2: Xem trợ giúp của launcher

~~~bash
java --help
java -X
~~~

java --help hiển thị các lựa chọn chuẩn và cách sử dụng launcher theo JDK hiện tại. java -X thường in ra danh sách các tùy chọn mở rộng mà launcher/runtime hiện tại công bố. Danh sách này hữu ích nhưng không thay thế tài liệu phiên bản và có thể không mô tả mọi cờ nâng cao.

### Bước 3: Kiểm tra cờ HotSpot

Với HotSpot, có thể xem giá trị cuối cùng của các cờ:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Kết quả thường hiển thị tên cờ, kiểu, giá trị và nguồn của giá trị, chẳng hạn giá trị mặc định hoặc do ergonomics chọn. Một số cờ diagnostic cần mở khóa mới xuất hiện. Đây là cách kiểm tra dành cho HotSpot; không nên coi PrintFlagsFinal là giao diện di động cho mọi JVM.

Nếu đang phân tích một tiến trình đã chạy, có thể dùng công cụ chẩn đoán phù hợp với runtime, chẳng hạn jcmd trên HotSpot:

~~~bash
jcmd <pid> VM.flags
~~~

Lệnh này yêu cầu PID của tiến trình Java. Nó giúp kiểm tra các cờ thực tế của tiến trình, tránh nhầm lẫn giữa cấu hình lúc chạy ứng dụng và một lệnh java thử nghiệm khác.

### Bước 4: Thử trên đúng runtime và kiểm tra thông báo lỗi

Khi khởi chạy, JVM có thể báo tùy chọn không nhận diện được, không hợp lệ hoặc không còn được hỗ trợ. Không nên bỏ qua cảnh báo vì có trường hợp runtime bỏ qua một tùy chọn cũ, khiến ứng dụng tiếp tục chạy với cấu hình khác dự kiến.

Một quy trình xác minh tốt là:

1. Ghi lại đường dẫn executable, phiên bản JDK, tên VM và nhà cung cấp.
2. Đối chiếu cờ với tài liệu của đúng nhà cung cấp và phiên bản.
3. Kiểm tra cờ trong danh sách mà runtime công bố.
4. Chạy thử trong môi trường tương đương production và đọc toàn bộ thông báo khởi động.
5. Xác minh giá trị thực tế sau khi JVM khởi tạo, nếu runtime có công cụ hỗ trợ.

## 7. Ví dụ cấu hình theo mục tiêu

### 7.1. Cấu hình ưu tiên tính di động

Khi ứng dụng cần chạy trên nhiều triển khai Java, giữ cấu hình ở các tùy chọn chuẩn khi có thể:

~~~bash
java -Dapp.env=production -cp "lib/*:app.jar" com.example.Main
~~~

Trên Windows, dấu phân cách classpath thường là dấu chấm phẩy thay vì dấu hai chấm:

~~~powershell
java -Dapp.env=production -cp "lib/*;app.jar" com.example.Main
~~~

Các tùy chọn -D và -cp thuộc nhóm chuẩn. Tuy nhiên, nội dung system property và classpath vẫn phải phù hợp với ứng dụng và hệ điều hành.

### 7.2. Cấu hình bộ nhớ trên HotSpot

Một dịch vụ chạy trên HotSpot có thể được khởi chạy với:

~~~bash
java -Xms512m -Xmx2g -Xss1m -jar service.jar
~~~

Đây là các tùy chọn mở rộng phổ biến. Trước khi dùng trong môi trường khác, hãy xác nhận runtime đích hỗ trợ đúng cú pháp và hiểu giới hạn bộ nhớ của container hoặc máy chủ. Heap tối đa không phải toàn bộ bộ nhớ mà tiến trình Java sử dụng: Metaspace, thread stack, code cache, direct buffer và các vùng native khác cũng tiêu thụ bộ nhớ.

### 7.3. Cấu hình GC và log trên HotSpot

~~~bash
java -XX:+UseG1GC -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar service.jar
~~~

Đây là ví dụ gắn với HotSpot và phiên bản hỗ trợ unified logging. Khi triển khai sang runtime khác hoặc JDK cũ, cần chọn tùy chọn tương ứng theo tài liệu của runtime đó. Cũng cần kiểm tra quyền ghi và dung lượng đĩa của vị trí lưu log.

## 8. Quản lý cấu hình trong ứng dụng thực tế

Một ứng dụng thường chạy qua nhiều môi trường: máy phát triển, kiểm thử, staging, container và production. Để giảm lỗi cấu hình:

- **Tách cấu hình ứng dụng khỏi cấu hình JVM:** dùng system properties hoặc cơ chế cấu hình của ứng dụng cho các giá trị nghiệp vụ; dùng tùy chọn JVM cho heap, GC, JIT và chẩn đoán.
- **Ghi nhận phiên bản runtime:** log java.version, java.vm.name, java.vm.vendor và java.vm.version lúc khởi động để việc điều tra có đủ ngữ cảnh.
- **Quản lý cờ theo runtime:** ghi rõ cờ nào là chuẩn, cờ nào dành cho HotSpot, cờ nào chỉ dùng ở một phiên bản nhất định.
- **Tránh tích lũy cờ lỗi thời:** định kỳ rà soát các tùy chọn đã deprecated, bị loại bỏ hoặc không còn tác dụng.
- **Kiểm tra trong môi trường triển khai thật:** môi trường container, script khởi chạy và biến môi trường có thể làm thay đổi lệnh thực tế.
- **Đo trước khi tinh chỉnh:** cờ GC hoặc JIT có thể thay đổi độ trễ, thông lượng và mức tiêu thụ bộ nhớ. Hãy so sánh bằng workload đại diện.

Không nên đưa một danh sách dài các cờ -XX vào mọi môi trường chỉ để tạo cảm giác cấu hình đã được tối ưu. Mỗi cờ cần có mục đích, bằng chứng hỗ trợ và người chịu trách nhiệm duy trì.

## 9. Những nhầm lẫn thường gặp

1. **“Tất cả tùy chọn bắt đầu bằng dấu gạch ngang đều là chuẩn.”** Không đúng. Tiền tố và nhóm tài liệu mới cho biết mức bảo đảm; -X và -XX thường có tính phụ thuộc triển khai.
2. **“-D là một cờ -XX.”** Không đúng. -Dname=value là tùy chọn chuẩn để đặt system property.
3. **“Mọi JVM đều hỗ trợ -Xmx và -Xms giống nhau.”** Đây là các cờ rất phổ biến, nhưng vẫn phải kiểm tra trên runtime đích; không suy luận hỗ trợ chỉ từ tiền tố.
4. **“Một cờ -XX chạy được trên HotSpot thì cũng chạy trên OpenJ9.”** Không đúng. Hai triển khai có tập cờ và cơ chế runtime khác nhau.
5. **“Cờ được nhận diện nghĩa là cờ có hiệu lực như mong muốn.”** Chưa đủ. Cờ có thể bị ghi đè bởi ergonomics, bị giới hạn bởi môi trường, không áp dụng với collector đang dùng hoặc có giá trị mặc định khác.
6. **“Thêm -XX luôn làm JVM nhanh hơn.”** Không đúng. Tinh chỉnh sai có thể tăng pause, giảm throughput, tăng bộ nhớ hoặc làm khởi động thất bại.
7. **“Tên nhà cung cấp JDK cho biết chắc chắn mọi cờ được hỗ trợ.”** Không đủ. Cần xác định loại VM và phiên bản thực tế.

## 10. Checklist khi đưa một cờ vào production

Trước khi thêm một tùy chọn vào lệnh khởi chạy, hãy trả lời:

1. Cờ này thuộc Standard Options, -X hay -XX?
2. Nó được hỗ trợ bởi đúng tên VM và phiên bản JDK đang triển khai không?
3. Nó có bị deprecated, experimental hoặc yêu cầu mở khóa diagnostic không?
4. Giá trị mặc định hiện tại là gì và JVM có tự chọn giá trị theo ergonomics không?
5. Cờ tác động đến heap, Metaspace, stack, GC, JIT hay logging như thế nào?
6. Đã kiểm tra hành vi khi khởi động và đo bằng workload đại diện chưa?
7. Có thể bỏ cờ hoặc quay về cấu hình mặc định an toàn khi cần không?

Một cấu hình tốt có ít cờ cần thiết, mỗi cờ đều có lý do rõ ràng và được kiểm chứng trên runtime đích. Khi đổi JDK hoặc triển khai JVM, hãy xem việc xác minh tùy chọn là một phần của kiểm thử tương thích.

## Kết luận

Standard Options là nhóm có mức bảo đảm di động cao nhất trong tài liệu lệnh java. Các tùy chọn -X mở rộng khả năng cấu hình và chẩn đoán nhưng không có cùng cam kết tương thích. Các cờ -XX thường điều khiển những chi tiết nâng cao của HotSpot và cần được kiểm tra chặt chẽ theo triển khai, phiên bản và trạng thái của từng cờ.

Khi điều tra hoặc tối ưu runtime, hãy bắt đầu bằng việc xác định đúng JVM đang chạy, đọc trợ giúp và tài liệu tương ứng, sau đó xác minh giá trị cờ thực tế. Cách làm này giúp cấu hình khởi động có thể giải thích được và giảm rủi ro khi chuyển ứng dụng giữa các môi trường Java.
