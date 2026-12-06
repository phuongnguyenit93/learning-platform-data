# Tách giới hạn truy cập của module khỏi cơ chế bảo mật hệ điều hành

Java Platform Module System (JPMS) giúp tổ chức ứng dụng thành các module có phụ thuộc và API được công bố rõ ràng. Một module có thể đọc module khác, sử dụng các package được export và cho phép framework truy cập sâu bằng reflection qua các package được open. Những quy tắc này tạo ra ranh giới đóng gói ở cấp Java.

Tuy nhiên, module không phải là một tiến trình độc lập và cũng không phải sandbox của hệ điều hành. Các module trong cùng một JVM chạy trong cùng tiến trình, dùng chung không gian địa chỉ và cùng chịu quyền của tài khoản hệ điều hành chạy tiến trình. Nếu một module gọi `Files.readString()`, mở socket hoặc gọi mã native, hệ điều hành kiểm tra quyền của tiến trình đó. JPMS không cấp cho từng module một UID, token, ACL hay vùng nhớ được bảo vệ riêng.

Để bảo vệ ứng dụng đúng cách, cần dùng đúng lớp kiểm soát: JPMS để giới hạn API và đóng gói kiểu Java; hệ điều hành hoặc nền tảng triển khai để giới hạn quyền truy cập tài nguyên, tiến trình, mạng và bộ nhớ. Nếu cần chạy mã plugin không đáng tin cậy, ranh giới bảo mật phải nằm ở một tiến trình hoặc sandbox được hệ điều hành cưỡng chế, thay vì chỉ dựa vào `module-info.java`.

## 1. Hai loại ranh giới phục vụ hai mục đích khác nhau

JPMS và cơ chế bảo mật hệ điều hành giải quyết các câu hỏi khác nhau:

| Câu hỏi | JPMS / Java access control | Hệ điều hành |
|---|---|---|
| Module nào được phép đọc module nào? | `requires`, readability | Không quản lý khái niệm module Java |
| Package nào được công bố cho module khác? | `exports` | Không quản lý package Java |
| Framework có được reflection vào thành viên không public? | `opens`, quyền truy cập reflection | Không quyết định quyền reflection Java |
| Tiến trình có được đọc tệp trên đĩa không? | JPMS không cấp quyền tệp | UID/GID, ACL, token, sandbox và chính sách hệ thống |
| Tiến trình có được mở kết nối mạng không? | Module access không quyết định quyền socket | Firewall, network namespace, policy mạng và quyền OS |
| Mã native có thể đọc/ghi bộ nhớ tiến trình không? | Encapsulation Java không bảo vệ được mọi truy cập native | Ranh giới tiến trình và bảo vệ bộ nhớ của OS |
| Giới hạn CPU và RAM | Không phải chức năng của module descriptor | Cgroup, Job Object, quota và bộ lập lịch OS |

JPMS là cơ chế cấu trúc và đóng gói ở cấp runtime Java. Hệ điều hành áp dụng quyền lên tiến trình và tài nguyên. Hai lớp có thể bổ sung cho nhau, nhưng không thay thế nhau.

~~~mermaid
flowchart TB
    subgraph OS["Hệ điều hành / môi trường triển khai"]
      direction TB
      P["Tiến trình JVM<br/>một PID, một danh tính OS"]
      subgraph JVM["Một JVM"]
        direction LR
        M1["Module A"]
        M2["Module B"]
        M3["Module C"]
        M1 -->|"đọc / truy cập API được export"| M2
        M2 -->|"đọc / truy cập API được export"| M3
      end
      RES["Tệp • socket • CPU • RAM • thiết bị"]
      P --> JVM
      P -->|"dùng quyền của tiến trình"| RES
    end
~~~

Các module trong JVM có thể bị giới hạn khi truy cập kiểu và package của nhau. Nhưng chúng không có PID, tài khoản hệ điều hành hoặc không gian địa chỉ riêng. Quyền OS được áp dụng cho tiến trình JVM khi nó yêu cầu thao tác với tài nguyên.

## 2. JPMS kiểm soát điều gì?

JPMS được giới thiệu chính thức trong Java 9. Mỗi named module có thể khai báo:

- Những module mà nó phụ thuộc bằng `requires`.
- Các package công khai cho module khác bằng `exports`.
- Các package mở cho deep reflection bằng `opens`.
- Các dịch vụ mà module cung cấp hoặc sử dụng bằng `provides` và `uses`.

Ví dụ cấu trúc:

~~~text
src/
  com.acme.billing/
    module-info.java
    com/acme/billing/api/InvoiceService.java
    com/acme/billing/internal/InvoiceRepository.java
  com.acme.application/
    module-info.java
    com/acme/application/Main.java
~~~

Module billing có thể công bố API nhưng giữ package nội bộ đóng:

~~~java
module com.acme.billing {
    exports com.acme.billing.api;
}
~~~

Module ứng dụng khai báo phụ thuộc:

~~~java
module com.acme.application {
    requires com.acme.billing;
}
~~~

Code của application có thể dùng kiểu public thuộc package `com.acme.billing.api`. Package `com.acme.billing.internal` không được export nên module application không thể dùng API công khai của package đó theo cách thông thường.

Điều này tạo ranh giới API rõ ràng, giảm phụ thuộc vào chi tiết triển khai và giúp framework hoặc thư viện phát triển nội bộ mà không phải duy trì mọi lớp như API công khai.

## 3. Readability: module nào đọc được module nào?

Một module chỉ có thể sử dụng các kiểu từ module khác khi module đó đọc được module cung cấp kiểu. Chỉ khai báo `exports` ở module nguồn chưa đủ; module đích cũng cần có quan hệ readability phù hợp.

Chỉ thị:

~~~java
module com.acme.application {
    requires com.acme.billing;
}
~~~

`requires` tạo quan hệ đọc từ `com.acme.application` đến `com.acme.billing`. Nó không tự động mở mọi package của billing.

Một số biến thể:

| Chỉ thị | Ý nghĩa |
|---|---|
| `requires module.name;` | Module hiện tại đọc module được nêu và phụ thuộc vào module đó khi resolution. |
| `requires transitive module.name;` | Module phụ thuộc cũng được đọc bởi các module đọc module hiện tại theo quy tắc transitive. |
| `requires static module.name;` | Phụ thuộc cần lúc biên dịch nhưng có thể không bắt buộc hiện diện ở runtime nếu không được dùng theo yêu cầu liên kết. |

`requires transitive` hữu ích khi API công khai của module hiện tại để lộ kiểu từ một module khác. `requires static` thường dùng cho annotation hoặc API tùy chọn chỉ cần trong giai đoạn biên dịch.

Readability là quy tắc của module graph. Nó không tạo tài khoản hệ điều hành mới, không giới hạn quyền đọc tệp và không cô lập bộ nhớ của module.

## 4. exports: công bố API của package

`exports` công bố một package cho các module đọc module nguồn. Chỉ thị này không làm mọi thành viên trong package trở thành public; quy tắc truy cập Java vẫn áp dụng.

Ví dụ:

~~~java
module com.acme.billing {
    exports com.acme.billing.api;
}
~~~

Trong package API:

~~~java
package com.acme.billing.api;

public class InvoiceService {
    public Invoice createInvoice() {
        return new Invoice();
    }
}
~~~

Module khác có thể truy cập kiểu public và thành viên public theo quy tắc Java. Một thành viên private vẫn là private; `exports` không cấp quyền truy cập private hoặc package-private cho mọi module khác.

### 4.1. Qualified exports

Có thể chỉ công bố package cho một số module cụ thể:

~~~java
module com.acme.billing {
    exports com.acme.billing.spi to com.acme.payment,
                                  com.acme.reporting;
}
~~~

Ở đây, package `com.acme.billing.spi` được export có điều kiện đến hai module đích được nêu. Các module khác không được hưởng quyền truy cập package này chỉ vì chúng đọc module billing.

Qualified export giúp công bố SPI cho một nhóm module tích hợp được kiểm soát, trong khi vẫn giữ package nội bộ đóng với phần còn lại của ứng dụng.

## 5. opens: cho phép deep reflection

`opens` khác với `exports`. Nó cho phép runtime reflection truy cập sâu vào các thành viên của package theo quy tắc module, ví dụ framework cần đọc hoặc ghi field private để ánh xạ object.

Ví dụ:

~~~java
module com.acme.billing {
    exports com.acme.billing.api;
    opens com.acme.billing.model to com.acme.orm;
}
~~~

Module `com.acme.orm` có thể dùng reflection sâu trên package `com.acme.billing.model` nếu các điều kiện truy cập khác được đáp ứng. Package model không vì thế trở thành API source-level công khai cho mọi module.

### 5.1. exports và opens khác nhau

| Chỉ thị | Truy cập từ mã Java thông thường | Deep reflection vào thành viên không public |
|---|---|---|
| `exports p;` | Cho phép kiểu và thành viên public theo quy tắc Java | Không tự động cho phép |
| `opens p;` | Không công bố package cho truy cập source-level thông thường | Cho phép reflection sâu ở runtime |
| `exports p to m;` | Công bố cho module đích được nêu | Không tự động mở private member |
| `opens p to m;` | Không công bố API source-level | Mở reflection sâu cho module đích |
| `open module x { ... }` | Không thay thế các chỉ thị exports | Mở tất cả package của module cho deep reflection |

Một `open module` không tự export package cho mã Java thông thường. Nó mở các package cho deep reflection; nếu cần công bố API source-level, module vẫn phải khai báo `exports` tương ứng.

Ví dụ:

~~~java
Field field = Account.class.getDeclaredField("balance");
field.setAccessible(true);
~~~

Nếu package chứa `Account` không mở cho module đang gọi, `setAccessible(true)` có thể thất bại bằng `InaccessibleObjectException`. Thêm `opens` phù hợp có thể cho phép thao tác reflection đó.

### 5.2. Qualified opens

Chỉ mở package cho framework cần thiết:

~~~java
module com.acme.billing {
    opens com.acme.billing.model to com.acme.orm;
}
~~~

Đây thường là lựa chọn tốt hơn mở toàn bộ module khi chỉ một framework cần deep reflection trên một package cụ thể.

Không nên thêm `opens` rộng chỉ để làm biến mất cảnh báo hoặc lỗi reflection mà chưa hiểu framework đang truy cập package nào. Mỗi package được mở làm giảm mức đóng gói ở ranh giới module.

## 6. Các tùy chọn dòng lệnh có thể nới ranh giới module

JVM có một số tùy chọn cho phép bổ sung quan hệ module khi khởi chạy. Chúng hữu ích cho migration và tích hợp thư viện cũ, nhưng cũng có thể làm yếu đi cấu hình đóng gói dự kiến.

| Tùy chọn | Tác dụng |
|---|---|
| `--add-reads A=B` | Bổ sung quan hệ readability để module A đọc module B. |
| `--add-exports A/p=B` | Export package p của module A cho module B. |
| `--add-opens A/p=B` | Mở package p của module A cho deep reflection từ module B. |
| `--patch-module A=path` | Bổ sung hoặc thay thế nội dung module A bằng nội dung ở path theo quy tắc patch module. |

Ví dụ:

~~~bash
java --add-opens java.base/java.lang=ALL-UNNAMED -jar legacy-app.jar
~~~

Lệnh này mở package `java.lang` của module `java.base` cho các lớp thuộc unnamed module, thường là code chạy từ class path. Đây là một nới lỏng đóng gói ở runtime; nó không cấp quyền đọc mọi tệp hoặc mở mọi socket trên hệ điều hành.

Nên ghi nhận các tùy chọn này trong cấu hình triển khai, loại bỏ khi thư viện đã được cập nhật và giới hạn target module ở phạm vi nhỏ nhất cần thiết.

## 7. Module không tạo sandbox cho mã Java

Giả sử một tiến trình JVM chạy dưới tài khoản `appuser`. Trong tiến trình có hai module:

- `com.acme.web`: xử lý request.
- `com.acme.plugin`: plugin được nạp động.

Module plugin có thể không được phép đọc package nội bộ của module web theo JPMS. Nhưng nếu module plugin gọi được API Java như:

~~~java
Files.readString(Path.of("/srv/app/secrets.txt"));
~~~

thì quyền đọc tệp được quyết định bởi quyền của tiến trình JVM và các cơ chế OS liên quan. Nếu tài khoản `appuser` được phép đọc tệp đó, code plugin trong cùng tiến trình có thể đọc nó nếu không có một lớp kiểm soát khác ngăn thao tác.

Tương tự, nếu tiến trình có quyền mở kết nối đến một máy chủ nội bộ, code trong bất kỳ module nào có thể gọi API mạng được phép và sử dụng quyền mạng của tiến trình. JPMS không tạo một firewall riêng cho từng module.

### 7.1. Module cùng chia sẻ không gian địa chỉ

Các module trong cùng JVM:

- Chạy trong cùng tiến trình và cùng không gian địa chỉ.
- Có thể trao đổi object qua API được truy cập.
- Chia sẻ heap, GC, các luồng runtime và tài nguyên tiến trình.
- Không có UID/GID, access token hoặc file descriptor table riêng theo module.

Một lỗi ghi bộ nhớ trong mã native có thể ảnh hưởng toàn bộ tiến trình. Một vòng lặp vô hạn trong module plugin có thể tiêu thụ CPU của tiến trình. Một module cấp phát đối tượng liên tục có thể làm tăng áp lực GC cho toàn JVM.

Đó là lý do module encapsulation hữu ích cho thiết kế và bảo trì, nhưng không phải ranh giới cô lập tài nguyên hoặc chống mã độc.

## 8. Hệ điều hành áp dụng quyền lên tiến trình như thế nào?

Khi JVM yêu cầu hệ điều hành mở tệp, tạo socket hoặc tạo tiến trình con, OS kiểm tra quyền dựa trên danh tính và chính sách áp dụng cho tiến trình.

### 8.1. Linux và hệ thống Unix-like

Các cơ chế thường gặp:

- **UID/GID:** danh tính người dùng và nhóm của tiến trình.
- **File mode và ACL:** quyền đọc, ghi, thực thi trên tệp và thư mục.
- **Linux capabilities:** chia nhỏ một số quyền đặc biệt của root.
- **SELinux/AppArmor:** chính sách mandatory access control giới hạn hành vi tiến trình.
- **Namespaces:** cô lập một số góc nhìn về PID, mount, network, user và các tài nguyên khác.
- **Seccomp:** giới hạn tập system call mà tiến trình được phép thực hiện.
- **cgroups:** giới hạn hoặc theo dõi CPU, memory, I/O và số lượng tài nguyên.

Ví dụ, chạy JVM dưới tài khoản dịch vụ riêng và chỉ cấp quyền đọc thư mục cấu hình cần thiết sẽ hạn chế khả năng đọc các tệp khác của mọi module trong JVM.

### 8.2. Windows

Các cơ chế thường gặp:

- **Access token:** chứa danh tính, nhóm và quyền của tiến trình/thread.
- **NTFS ACL:** kiểm soát truy cập tệp và thư mục.
- **Integrity levels:** góp phần giới hạn tương tác giữa các mức toàn vẹn.
- **Job Objects:** quản lý và áp giới hạn cho nhóm tiến trình.
- **AppContainer hoặc sandbox phù hợp:** giới hạn quyền của ứng dụng trong môi trường được cấu hình.

Trên cả hai họ hệ điều hành, chính sách OS thường áp dụng ở cấp tiến trình hoặc đối tượng tài nguyên. Chúng không tự hiểu `module-info.java` hay tên package Java.

## 9. Ví dụ: JPMS và quyền đọc tệp

Giả sử ứng dụng có module:

~~~java
module com.acme.report {
    exports com.acme.report.api;
}
~~~

Package API cung cấp:

~~~java
package com.acme.report.api;

import java.nio.file.Files;
import java.nio.file.Path;

public class ReportReader {
    public String read(Path path) throws Exception {
        return Files.readString(path);
    }
}
~~~

JPMS quyết định module nào được dùng kiểu `ReportReader`. Khi phương thức chạy, `Files.readString` yêu cầu OS đọc tệp. Nếu tiến trình không có quyền, thao tác có thể thất bại bằng `AccessDeniedException` hoặc lỗi I/O phù hợp.

Nếu tiến trình có quyền đọc, việc package report được export hay không không thay đổi quyền đọc tệp của OS. Export chỉ quyết định module khác có thể truy cập API Java theo quy tắc module hay không.

Để kiểm soát file access, hãy cấu hình quyền của tài khoản chạy JVM, ACL, sandbox hoặc mount read-only phù hợp. Đừng cố dùng `exports` hoặc `opens` để thay thế các cơ chế này.

## 10. Security Manager: cơ chế lịch sử và tình trạng hiện đại

Java từng có **Security Manager** và policy-based permission model để kiểm tra một số hành động như đọc/ghi tệp, mở socket, nạp thư viện native hoặc truy cập property. Đây là cơ chế bảo vệ trong JVM, khác với JPMS.

Tuy nhiên, Security Manager đã bị deprecated for removal từ JDK 17 theo JEP 411. Từ JDK 24, JEP 486 vô hiệu hóa Security Manager vĩnh viễn: ứng dụng không thể bật lại cơ chế này như một sandbox khả dụng.

Do đó:

- Không thiết kế hệ thống mới dựa vào Security Manager hoặc policy file để sandbox plugin.
- Không xem JPMS là cơ chế thay thế tương đương Security Manager.
- Với ứng dụng cũ, kiểm tra tương thích khi nâng cấp lên JDK 24 trở lên nếu ứng dụng cố bật Security Manager.
- Chuyển việc cô lập mã không đáng tin cậy sang process/container/VM và chính sách OS.

Các API lịch sử như `AccessController` hoặc policy-related code có thể còn xuất hiện trong thư viện cũ, nhưng không nên coi chúng là một cơ chế sandbox có thể dựa vào trên các JDK hiện đại.

## 11. JNI, FFM và native code vượt ra ngoài encapsulation Java

Mã native chạy trong cùng tiến trình với JVM. Khi một thư viện C/C++ được nạp qua JNI hoặc hàm native được gọi qua Foreign Function & Memory API, mã đó thực thi với quyền của tiến trình.

Ví dụ:

~~~java
System.loadLibrary("nativehelper");
~~~

Sau khi thư viện được nạp, các hàm native có thể sử dụng API hệ điều hành, truy cập vùng nhớ của tiến trình và gọi các thư viện native khác. JPMS vẫn kiểm soát một số khía cạnh truy cập kiểu/package ở phía Java, nhưng không thể sandbox mã native tùy ý.

FFM có cơ chế native access riêng. Tùy JDK và module, có thể cần cấp quyền native access bằng `--enable-native-access`. Cấu hình này kiểm soát việc module được phép dùng các API native bị hạn chế theo quy tắc JDK; nó không tạo một tài khoản OS riêng và không giới hạn thư viện native vào một vùng nhớ an toàn.

Nếu plugin không đáng tin cậy có thể nạp native library, hãy coi nó có mức quyền gần với toàn bộ tiến trình JVM. Cách an toàn hơn là không cho plugin nạp native code, hoặc chạy plugin trong một tiến trình riêng với quyền OS bị giới hạn.

## 12. ModuleLayer cũng không phải ranh giới bảo mật

JPMS cho phép tạo module layer động bằng `ModuleLayer`. Framework có thể dùng layer để nạp nhóm module plugin riêng, quản lý phiên bản và service binding.

Ví dụ khái niệm:

~~~java
ModuleLayer layer = ModuleLayer.boot();
~~~

Một layer mới có thể có module graph và class loader riêng theo cấu hình. Tuy nhiên:

- Layer không tạo PID mới.
- Layer không tạo không gian địa chỉ riêng.
- Layer không cấp UID/GID hoặc access token riêng.
- Layer không giới hạn file, network, CPU hoặc native access bằng chính sách OS.
- Lớp và đối tượng giữa các layer vẫn có thể tương tác nếu API và quyền truy cập cho phép.

Vì vậy, ModuleLayer là công cụ tổ chức và nạp module động. Nó không phải container, process sandbox hoặc máy ảo bảo mật.

## 13. Khi nào nên dùng module boundary, khi nào cần process boundary?

Chọn ranh giới theo mức độ tin cậy và loại tài nguyên cần bảo vệ:

| Tình huống | Biện pháp phù hợp |
|---|---|
| Tách API công khai và implementation nội bộ trong ứng dụng do cùng đội phát triển | JPMS với `exports` tối thiểu và package nội bộ không export |
| Framework cần truy cập private field của model | `opens` có giới hạn cho đúng module framework |
| Nạp plugin tin cậy, được kiểm soát và cần chia sẻ object hiệu quả | ModuleLayer hoặc class loader riêng, kèm lifecycle và API rõ ràng |
| Plugin có thể lỗi hoặc gây rò rỉ tài nguyên nhưng vẫn thuộc cùng miền tin cậy | Class loader/module layer để tổ chức; thêm giới hạn executor, timeout và quota ở cấp tiến trình |
| Plugin bên thứ ba không đáng tin cậy, cần giới hạn file hoặc network | Tiến trình riêng với tài khoản OS, ACL, sandbox và chính sách mạng riêng |
| Mã có khả năng thực thi native không đáng tin cậy | Process/container/VM cô lập; tránh nạp vào JVM chính |
| Cần giới hạn CPU, RAM và số process | cgroups, Job Objects hoặc cơ chế quota của nền tảng |

Một nguyên tắc hữu ích: nếu yêu cầu bảo mật diễn đạt bằng “module X không được đọc tệp Y” hoặc “plugin Z không được kết nối mạng”, module descriptor không đủ để thực thi yêu cầu đó. Cần đặt plugin trong một tiến trình có quyền OS được giới hạn hoặc dùng một broker dịch vụ chỉ cung cấp những thao tác được phép.

## 14. Mẫu triển khai: plugin không đáng tin cậy chạy ở tiến trình riêng

Thay vì nạp trực tiếp plugin vào JVM chính:

~~~mermaid
flowchart TB
    subgraph HOST["Host application"]
      HJVM["JVM chính"]
      API["API / IPC client"]
    end
    subgraph SANDBOX["Process sandbox"]
      PJVM["JVM plugin riêng"]
      PLUGIN["Plugin không đáng tin cậy"]
    end
    OS["Hệ điều hành"]
    HJVM --> API
    API <-->|"IPC có xác thực và giới hạn"| PJVM
    PJVM --> PLUGIN
    OS -->|"UID riêng • file ACL • network policy • CPU/RAM quota"| SANDBOX
~~~

Trong thiết kế này:

- Host chỉ gửi những request mà plugin được phép xử lý qua IPC.
- Plugin chạy bằng tài khoản hoặc sandbox riêng.
- File system chỉ mount hoặc cấp ACL cho những thư mục cần thiết.
- Network policy giới hạn đích kết nối.
- CPU, RAM, số process và thời gian thực thi có giới hạn.
- Host kiểm tra và giới hạn dữ liệu nhận lại từ plugin.

IPC cũng cần được thiết kế an toàn: xác thực peer, kiểm tra dữ liệu, giới hạn kích thước message, timeout và kiểm soát quyền gọi. Process boundary tăng mức cô lập nhưng không tự động làm ứng dụng an toàn nếu cấu hình OS quá rộng hoặc IPC cho phép thao tác vượt quyền.

## 15. Các nguyên tắc thiết kế an toàn

1. **Dùng JPMS để đóng gói API:** chỉ export package mà module khác thực sự cần.
2. **Giới hạn deep reflection:** dùng qualified `opens` cho framework cụ thể thay vì mở toàn bộ module.
3. **Không xem module là sandbox:** tất cả module trong một JVM chia sẻ quyền tiến trình.
4. **Chạy với least privilege:** dùng tài khoản dịch vụ riêng, quyền tệp tối thiểu và network policy chặt.
5. **Tách miền tin cậy:** plugin không đáng tin cậy nên chạy trong tiến trình/container/VM riêng.
6. **Kiểm soát native code:** không cho mã không đáng tin cậy nạp JNI/FFM vào JVM chính.
7. **Giới hạn tài nguyên:** đặt CPU, memory, file descriptor/handle, thread và thời gian xử lý.
8. **Quản lý secret:** không đưa secret không cần thiết vào môi trường hoặc filesystem mà plugin có thể đọc.
9. **Ghi nhận cấu hình triển khai:** theo dõi `--add-opens`, `--add-exports`, native access và các quyền OS.
10. **Kiểm thử quyền thực tế:** kiểm tra dưới đúng tài khoản và sandbox production, không chỉ chạy bằng tài khoản developer có quyền rộng.

## 16. Chẩn đoán lỗi truy cập: lỗi module hay lỗi OS?

Hai lớp kiểm soát có thể tạo ra thông báo lỗi khác nhau:

| Dấu hiệu | Lớp kiểm soát liên quan | Hướng kiểm tra |
|---|---|---|
| `package ... is not visible` khi biên dịch | JPMS readability/exports | Kiểm tra `requires`, `exports`, module path |
| `IllegalAccessError` | Runtime access/linkage | Kiểm tra export, access modifier, module graph và phiên bản class |
| `InaccessibleObjectException` | Deep reflection bị module đóng | Kiểm tra `opens`, qualified opens và caller module |
| `AccessDeniedException` khi đọc/ghi tệp | Quyền tài nguyên OS hoặc provider | Kiểm tra user, ACL, mount, SELinux/AppArmor và đường dẫn |
| `java.net.ConnectException` hoặc timeout | Kết nối mạng, dịch vụ đích hoặc policy mạng | Kiểm tra route, firewall, network namespace và trạng thái dịch vụ |
| `UnsatisfiedLinkError` | Nạp thư viện native hoặc resolve symbol | Kiểm tra thư viện, kiến trúc, đường dẫn và native access |
| Process bị kill hoặc container OOM | Giới hạn tiến trình/container | Kiểm tra exit status, kernel event, cgroup hoặc Job Object |

Không nên xử lý `AccessDeniedException` bằng cách thêm `--add-opens`: tùy chọn đó chỉ điều chỉnh deep reflection ở cấp module. Tương tự, thay quyền file ACL không giải quyết lỗi package chưa được export.

### Công cụ kiểm tra module graph

Một số lệnh JDK hữu ích:

~~~bash
# Liệt kê module trong runtime image
java --list-modules

# Xem descriptor của module trong JAR hoặc module path
jar --describe-module --file billing.jar

# Phân tích module graph khi khởi chạy
java --show-module-resolution --module-path mods -m com.acme.app/com.acme.app.Main

# Xem mô tả module trong JDK
jmod describe path/to/module.jmod
~~~

Để kiểm tra quyền OS, dùng công cụ tương ứng: `id`, `getfacl`, `ls -l`, `namei`, `getenforce`, `aa-status` trên Linux khi có; Event Viewer, PowerShell, Process Explorer và ACL inspection trên Windows. Công cụ cụ thể phụ thuộc quyền quản trị và cấu hình hệ thống.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Module không export package thì mã trong đó không thể đọc tệp | Export chỉ kiểm soát truy cập package/type Java; quyền tệp thuộc tiến trình và OS. |
| `opens` cấp quyền hệ điều hành | `opens` cho phép deep reflection trong module system. |
| Mỗi module có quyền người dùng riêng | Các module trong cùng JVM dùng danh tính OS của cùng tiến trình. |
| ModuleLayer là sandbox | Layer tổ chức module graph và loader; không tạo process isolation. |
| Security Manager là sandbox hiện đại thay thế JPMS | Security Manager bị deprecated for removal từ JDK 17 và vô hiệu hóa vĩnh viễn từ JDK 24. |
| JNI vẫn bị giới hạn bởi private/package encapsulation | Native code có thể truy cập bộ nhớ và tài nguyên của tiến trình; module encapsulation không sandbox native code. |
| Thêm `--add-opens` sửa mọi lỗi AccessDenied | Tùy chọn này không cấp quyền đọc tệp, mở socket hay truy cập tài nguyên OS. |

## Ghi nhớ

JPMS kiểm soát quan hệ đọc module, package được export và package được mở cho deep reflection. Nó giúp thiết kế API, giảm phụ thuộc và đóng gói implementation. Các module cùng JVM vẫn dùng chung tiến trình, bộ nhớ và danh tính hệ điều hành.

Quyền đọc/ghi tệp, kết nối mạng, tạo tiến trình, sử dụng CPU/RAM và truy cập thiết bị được quyết định bởi hệ điều hành cùng cấu hình triển khai. Security Manager là cơ chế lịch sử, không còn là sandbox khả dụng trên JDK 24 trở lên. Với mã không đáng tin cậy, hãy dùng process/container/VM riêng, danh tính OS có quyền tối thiểu, filesystem và network policy hạn chế, cùng quota tài nguyên. Dùng module boundary cho cấu trúc Java và OS boundary cho cô lập bảo mật.
