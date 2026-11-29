# Phân biệt nhánh phiên bản, tính năng và bản vá

Khi chọn Apache Tomcat cho một ứng dụng Java, cần xác định ba điều khác nhau: **nhánh phiên bản** mà hệ thống sẽ theo, **tập tính năng và chuẩn API** mà nhánh đó triển khai, và **bản phát hành cụ thể** đang cài đặt. Ba khái niệm này liên quan với nhau nhưng không thể thay thế cho nhau.

Ví dụ, `10.1.62` là một bản phát hành cụ thể thuộc nhánh `10.1.x`. Nhánh `10.1.x` triển khai Servlet 6.0 và yêu cầu Java 11 trở lên. Bản `10.1.62` chứa trạng thái mã nguồn, các sửa lỗi và thay đổi đã được đưa vào tới lần phát hành đó. Khi có `10.1.63`, ứng dụng vẫn ở nhánh `10.1.x`, nhưng đã chuyển sang một bản sửa đổi mới hơn.

Chọn đúng nhánh giúp ứng dụng tương thích với Java, Servlet API và thư viện đang sử dụng. Theo dõi đúng bản phát hành giúp hệ thống nhận được các sửa lỗi và cập nhật bảo mật. Nếu chỉ ghi nhận “đang dùng Tomcat 10” mà không ghi nhánh và số bản phát hành, thông tin đó chưa đủ để đánh giá tương thích hoặc rủi ro vận hành.

## 1. Cách đọc số phiên bản Tomcat

### 1.1. Cấu trúc `X.Y.Z`

Tomcat dùng dạng số phiên bản `X.Y.Z`. Theo cách gọi trong tài liệu nâng cấp chính thức của dự án, `X.Y` là số phiên bản chính (major version number), còn `Z` là số sửa đổi (revision number) trong phiên bản đó.

Ví dụ:

```text
11.0.29
│  │  └── Z: lần sửa đổi/phát hành trong nhánh 11.0
│  └───── Y: thành phần của phiên bản chính
└──────── X: thành phần của phiên bản chính

Nhánh phát hành: 11.0.x
Bản phát hành cụ thể: 11.0.29
```

Các ví dụ sau giúp phân biệt loại nâng cấp:

| Chuyển đổi | Cách phân loại theo tài liệu Tomcat | Ý nghĩa |
|---|---|---|
| `9.0` → `10.1` | Major upgrade | Chuyển sang phiên bản chính khác; phải xem migration guide và kiểm tra tương thích ứng dụng/cấu hình |
| `10.1.20` → `10.1.21` | Minor upgrade | Nâng cấp trong cùng phiên bản chính `10.1`, thường nhằm nhận sửa lỗi và cập nhật mới của nhánh |
| `10.1.61` → `10.1.62` | Nâng bản phát hành trong cùng nhánh | Giữ nhánh `10.1.x`, chuyển sang revision mới hơn |

Không nên áp dụng máy móc quy ước Semantic Versioning của một số thư viện JavaScript hoặc Maven để diễn giải số Tomcat. Tài liệu Tomcat gọi việc chuyển `10.1` sang `11.0` là major upgrade, còn chuyển `10.1.20` sang `10.1.21` là minor upgrade. Khi lập kế hoạch, hãy dùng thuật ngữ và migration guide của chính Tomcat.

### 1.2. Nhánh phiên bản là gì?

Nhánh phiên bản (release branch hoặc release line) là dòng phát hành có cùng `X.Y`, ví dụ:

- `9.0.x`: các bản `9.0.120`, `9.0.123`, `9.0.124` thuộc cùng nhánh.
- `10.1.x`: các bản `10.1.60`, `10.1.61`, `10.1.62` thuộc cùng nhánh.
- `11.0.x`: các bản `11.0.27`, `11.0.28`, `11.0.29` thuộc cùng nhánh.

Một nhánh có baseline API, mức Java tối thiểu, hành vi mặc định và chính sách hỗ trợ riêng. Các bản phát hành `Z` tiếp theo cập nhật nhánh đó theo changelog. Vì vậy, nhánh là lựa chọn kiến trúc và tương thích dài hạn; số `Z` là mức cập nhật cụ thể cần theo dõi thường xuyên.

### 1.3. Bản phát hành, bản vá và mã nguồn vá

Trong trao đổi vận hành, từ “patch” thường được dùng theo hai nghĩa:

1. **Patch release / revision:** phần `Z` trong số phiên bản, chẳng hạn nâng từ `10.1.61` lên `10.1.62`.
2. **Source patch:** một thay đổi mã nguồn cụ thể (diff hoặc commit) khắc phục lỗi hay lỗ hổng.

Hai khái niệm này khác nhau. Apache Tomcat thông thường không phát hành file binary patch riêng cho từng lỗ hổng. Để nhận bản sửa ở dạng binary, người vận hành phải nâng lên một bản Tomcat có chứa bản sửa đó. Dự án có thể công bố tham chiếu source patch/commit để tổ chức tự xây dựng bản Tomcat tùy chỉnh, nhưng việc tự áp dụng và kiểm thử bản vá nguồn là trách nhiệm của tổ chức.

Không nên nhìn số `Z` rồi kết luận rằng bản phát hành chỉ chứa security fix. Changelog của một bản phát hành có thể liệt kê bug fix, security fix, cải tiến, tính năng, thay đổi mặc định và API bị deprecated. Cần đọc changelog của nhánh và các security advisory liên quan trước khi triển khai.

## 2. Nhánh phiên bản quyết định baseline tính năng và API

Tomcat là implementation của một tập con các công nghệ Jakarta EE/Java EE, tập trung vào Servlet, Pages (JSP), Expression Language, WebSocket, Annotations và Authentication. Tomcat không phải một Jakarta EE application server đầy đủ. Khi chọn phiên bản, hãy kiểm tra đúng các specification mà ứng dụng cần.

### 2.1. Các nhánh đang được hỗ trợ

**Thông tin trong bảng** được đối chiếu với trang Apache Tomcat “Which Version Do I Want?” ngày 28/11/2026. Số bản phát hành mới nhất thay đổi theo thời gian; cần kiểm tra lại trước mỗi lần cài đặt hoặc nâng cấp.

| Nhánh | Servlet | Pages (JSP) | EL | WebSocket | Authentication | Java tối thiểu được hỗ trợ | Bản phát hành mới nhất tại thời điểm đối chiếu |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tomcat `11.0.x` | 6.1 | 4.0 | 6.0 | 2.2 | 3.1 | Java 17 | `11.0.29` |
| Tomcat `10.1.x` | 6.0 | 3.1 | 5.0 | 2.1 | 3.0 | Java 11 | `10.1.62` |
| Tomcat `9.0.x` | 4.0 | 2.3 | 3.0 | 1.1 | JASPIC 1.1 | Java 8 | `9.0.124` |

Ý nghĩa khi chọn nhánh:

- **Tomcat 11.0.x:** triển khai các specification thuộc Jakarta EE 11. Đây là nhánh phát triển hiện tại trong bảng hỗ trợ, yêu cầu Java 17 trở lên và phù hợp khi framework, thư viện cùng mã ứng dụng đã tương thích Jakarta Servlet 6.1.
- **Tomcat 10.1.x:** triển khai các specification thuộc Jakarta EE 10, yêu cầu Java 11 trở lên. Đây là lựa chọn cho ứng dụng cần baseline Jakarta EE 10 hoặc cần thời gian chuẩn bị trước khi chuyển lên Tomcat 11.
- **Tomcat 9.0.x:** triển khai các specification thuộc Java EE 8, yêu cầu Java 8 trở lên và vẫn dùng namespace `javax.*` cho các API Java EE tương ứng. Nhánh này hữu ích cho ứng dụng legacy chưa thể chuyển sang Jakarta, nhưng thời điểm kết thúc hỗ trợ 9.0.x đã được công bố là 31/03/2027.

Các con số Java trong bảng là mức Java tối thiểu theo bảng hỗ trợ của dự án Tomcat, không phải khuyến nghị rằng mọi ứng dụng production nên dùng đúng phiên bản Java tối thiểu đó. Tổ chức còn phải xét chính sách hỗ trợ Java của nhà cung cấp, framework, driver, thư viện và hệ điều hành.

### 2.2. Tomcat 9 và Tomcat 10+ khác nhau ở namespace

Ranh giới quan trọng giữa Tomcat 9 và Tomcat 10 là quá trình chuyển từ Java EE sang Jakarta EE. Các API được triển khai chuyển namespace chính từ `javax.*` sang `jakarta.*`.

Ví dụ:

| API trên Tomcat 9 / Java EE | API trên Tomcat 10+ / Jakarta EE |
|---|---|
| `javax.servlet.Servlet` | `jakarta.servlet.Servlet` |
| `javax.servlet.http.HttpServlet` | `jakarta.servlet.http.HttpServlet` |
| `javax.servlet.Filter` | `jakarta.servlet.Filter` |
| `javax.servlet.ServletContext` | `jakarta.servlet.ServletContext` |
| `javax.websocket.Session` | `jakarta.websocket.Session` |

Đây là thay đổi ở tên package và binary API. Một class đã biên dịch để triển khai `javax.servlet.Servlet` không tự động trở thành implementation của `jakarta.servlet.Servlet`. Do đó, một WAR chạy trên Tomcat 9 thường không thể được chép nguyên trạng sang Tomcat 10 hoặc 11 rồi kỳ vọng chạy bình thường.

Không được thay thế hàng loạt mọi chuỗi `javax` thành `jakarta`. Nhiều package `javax.*` thuộc Java SE vẫn giữ nguyên, ví dụ `javax.sql.DataSource`, `javax.naming.InitialContext`, `javax.crypto` và `javax.net`. Chỉ chuyển các API thuộc Java EE/Jakarta EE đã đổi namespace, cùng dependency, descriptor và cấu hình liên quan.

Tomcat cung cấp Apache Tomcat Migration Tool for Jakarta EE để hỗ trợ chuyển ứng dụng. Với các phiên bản Tomcat 10 có hỗ trợ cơ chế chuyển đổi khi triển khai, ứng dụng Java EE có thể được đặt trong thư mục `$CATALINA_BASE/webapps-javaee` để Tomcat chuyển đổi rồi chép sang `webapps`. Cơ chế này giúp giảm thao tác thủ công, nhưng không thay thế việc kiểm thử framework, thư viện, reflection, cấu hình XML, serialized data và tích hợp bên ngoài.

### 2.3. Tomcat 10.0 và 10.1 không phải cùng trạng thái hỗ trợ

Tên “Tomcat 10” chưa đủ cụ thể. Nhánh `10.0.x` triển khai Jakarta EE 9 / Servlet 5.0, nhưng đã hết vòng đời hỗ trợ (EOL) ngày 31/10/2022. Nhánh `10.1.x` triển khai Jakarta EE 10 / Servlet 6.0 và là nhánh được hỗ trợ trong bảng hiện tại.

Khi hệ thống ghi “đã nâng lên Tomcat 10”, cần xác minh đầy đủ là `10.0.x` hay `10.1.x`. Không chọn nhánh `10.0.x` cho triển khai mới chỉ vì số major bắt đầu bằng 10.

## 3. Vòng đời hỗ trợ và trạng thái phát hành

### 3.1. Supported, superseded, archived và EOL

Trang phiên bản của Apache phân loại các nhánh đang được hỗ trợ và các nhánh đã hết vòng đời. Trạng thái này ảnh hưởng trực tiếp đến khả năng nhận bản phát hành sửa lỗi và security fix.

| Nhánh | Trạng thái theo thông tin đối chiếu 28/11/2026 | Mốc cần nhớ |
|---|---|---|
| `11.0.x` | Đang được hỗ trợ | Nhánh phát triển hiện tại; Java 17+ |
| `10.1.x` | Đang được hỗ trợ | Jakarta EE 10; Java 11+ |
| `9.0.x` | Đang được hỗ trợ, đã công bố ngày kết thúc | Hết hỗ trợ dự kiến/công bố ngày 31/03/2027 |
| `10.0.x` | Superseded, EOL | 31/10/2022 |
| `8.5.x` | Archived, EOL | 31/03/2024 |
| `8.0.x` | Superseded, EOL | 30/06/2018 |
| `7.0.x` | Archived, EOL | 31/03/2021 |

“Có thể tải xuống” không đồng nghĩa “đang được hỗ trợ”. Những bản cũ có thể vẫn nằm trong kho archive để phục vụ khôi phục hoặc nghiên cứu, nhưng không nên hiểu rằng dự án tiếp tục phát hành sửa lỗi cho chúng.

Đối với Tomcat 9, dự án đã thông báo kết thúc hỗ trợ nhánh `9.0.x` vào 31/03/2027 và dự kiến cung cấp hỗ trợ mở rộng qua nhánh `9.1.x` sau khi `9.0.x` kết thúc. Tại thời điểm đối chiếu, không nên coi `9.1.x` là nhánh stable hiện hành nếu trang phiên bản chưa liệt kê nó trong danh sách đang được hỗ trợ. Hãy kiểm tra thông báo mới nhất trước khi lập kế hoạch dài hạn.

### 3.2. Alpha, Beta và Stable

Khi một nhánh major mới bắt đầu, các bản phát hành có thể đi qua những mức trưởng thành khác nhau:

- **Alpha:** đang phát triển, có thể còn thay đổi lớn và chưa phù hợp cho production.
- **Beta:** đã trưởng thành hơn nhưng vẫn có thể còn chức năng chưa hoàn thiện hoặc lỗi cần xử lý; không nên mặc định ổn định cho production.
- **Stable:** mức phát hành mà dự án định hướng sử dụng production. Stable vẫn có thể chứa lỗi nhỏ và tiếp tục được cập nhật bằng các bản phát hành tiếp theo.

Trạng thái stable không có nghĩa nhánh sẽ không còn thay đổi. Một nhánh stable vẫn có thể nhận bản phát hành mới để sửa lỗi, cập nhật bảo mật, bổ sung cải tiến hoặc đánh dấu API cũ là deprecated.

### 3.3. EOL ảnh hưởng gì tới production?

Khi một nhánh hết hỗ trợ:

1. Dự án có thể ngừng phát hành bản sửa chính thức cho nhánh đó.
2. Lỗ hổng mới có thể được sửa ở nhánh còn hỗ trợ mà không có binary tương ứng cho nhánh EOL.
3. Việc tuân thủ chính sách bảo mật hoặc kiểm toán có thể yêu cầu nâng cấp.
4. Framework, thư viện và hệ sinh thái mới có thể ngừng kiểm thử với nhánh cũ.
5. Đội vận hành phải tự chịu rủi ro duy trì hoặc sử dụng hỗ trợ từ nhà cung cấp bên ngoài.

EOL không tự động làm máy chủ ngừng chạy. Ứng dụng có thể tiếp tục hoạt động về mặt kỹ thuật, nhưng rủi ro bảo mật và chi phí bảo trì tăng lên. Cần lập kế hoạch chuyển nhánh trước ngày EOL thay vì đợi đến khi xuất hiện lỗ hổng hoặc thư viện ngừng hỗ trợ.

## 4. Tính năng của nhánh và thay đổi trong từng bản phát hành

### 4.1. Phân biệt ba tầng thay đổi

Khi đọc release note, hãy phân loại nội dung thành ba tầng:

| Tầng | Ví dụ | Ảnh hưởng thường gặp |
|---|---|---|
| Thay đổi của nhánh | Chuyển từ Servlet 4.0 sang 6.0; đổi `javax.servlet` sang `jakarta.servlet` | Có thể yêu cầu sửa mã nguồn, dependency, descriptor, framework và quy trình build |
| Tính năng/cải tiến trong bản phát hành | Bổ sung hoặc cải tiến connector, TLS, HTTP/2, quản lý tài nguyên, logging hoặc clustering | Có thể cần cấu hình mới, kiểm thử tương thích và đánh giá hiệu năng |
| Bug fix/security fix trong bản phát hành | Sửa lỗi xử lý request, JDBC pool, lỗi memory hoặc lỗ hổng bảo mật | Có thể cần nâng bản phát hành, regression test và kiểm tra hành vi liên quan |

Ranh giới này giúp đọc thông tin chính xác. Nhánh thường xác định baseline specification và mức API lớn. Tuy nhiên, không được giả định rằng mọi tính năng đều chỉ xuất hiện ở major branch mới: changelog của từng bản phát hành có thể ghi nhận feature, enhancement hoặc deprecation trong cùng một nhánh.

### 4.2. Tính năng có thể phụ thuộc môi trường

Một tính năng được nhánh Tomcat hỗ trợ chưa chắc tự động hoạt động trong mọi cài đặt. Khả năng sử dụng có thể phụ thuộc:

- Phiên bản Java runtime và API mà JVM cung cấp.
- Connector đang dùng, ví dụ NIO, NIO2 hoặc cấu hình protocol cụ thể.
- Thư viện native như Tomcat Native/OpenSSL nếu tính năng hoặc cách triển khai yêu cầu.
- Cấu hình trong `server.xml`, Context descriptor và cấu hình ứng dụng.
- Proxy/load balancer, TLS termination và giao thức mà client thương lượng.
- Phiên bản framework, driver JDBC và thư viện bên thứ ba.

Ví dụ, Tomcat 9 hỗ trợ HTTP/2; từ Tomcat 9.0.0.M18, có thể dùng Java 9 trở lên hoặc cài Tomcat Native để đáp ứng yêu cầu triển khai HTTP/2. Tương tự, khả năng dùng OpenSSL, JSSE hoặc một giao thức TLS cụ thể phụ thuộc connector, native library và cấu hình. Vì vậy, khi đánh giá một feature, cần kiểm tra đồng thời release note, tài liệu cấu hình và môi trường runtime.

### 4.3. Deprecation không đồng nghĩa bị xóa ngay

Một API hoặc cơ chế được đánh dấu deprecated có nghĩa dự án khuyến cáo chuyển sang cách khác và có thể loại bỏ nó trong phiên bản tương lai. Trong thời gian chuyển tiếp, tính năng đó có thể vẫn hoạt động, nhưng không nên xây dựng tính năng mới phụ thuộc vào nó nếu đã có phương án thay thế.

Khi thấy một mục deprecated trong changelog:

1. Xác định chính xác thành phần bị deprecated: API, class, cấu hình, connector hay cơ chế bảo mật.
2. Đọc ghi chú về phiên bản dự kiến loại bỏ nếu có.
3. Tìm phương án thay thế được dự án khuyến nghị.
4. Kiểm tra ứng dụng và cấu hình có sử dụng thành phần đó không.
5. Lập kế hoạch thay thế trước khi nâng lên nhánh có thể xóa thành phần.

Ví dụ trong thông báo phát hành Tomcat tháng 11/2026, JAAS Realm được đánh dấu deprecated và thông báo sẽ bị loại bỏ trong Tomcat 12. Đây là thông tin cần đưa vào kế hoạch nâng cấp nếu hệ thống đang dùng Realm này.

### 4.4. Ví dụ đọc release note của bản phát hành

Tại thời điểm đối chiếu 28/11/2026, các bản phát hành mới nhất trên ba nhánh được Apache công bố gồm:

| Nhánh | Bản mới nhất được công bố | Ngày công bố trên trang dự án |
|---|---|---|
| `11.0.x` | `11.0.29` | 13/11/2026 |
| `10.1.x` | `10.1.62` | 16/11/2026 |
| `9.0.x` | `9.0.124` | 13/11/2026 |

Các thông báo phát hành này nêu những nội dung như nhiều sửa lỗi cho `jdbc-pool`, deprecate JAAS Realm và deprecate EncryptInterceptor để chuyển sang TLS-PSK cho mã hóa lưu lượng cluster. Các bản phát hành cũng liên kết tới changelog riêng của từng nhánh để liệt kê đầy đủ thay đổi.

Ví dụ, nếu một hệ thống đang chạy `10.1.61`, không nên chỉ đọc tiêu đề “10.1.62 released” rồi triển khai ngay. Hãy mở changelog từ `10.1.61` tới `10.1.62`, xác định sửa lỗi có liên quan tới JDBC pool, Realm, cluster encryption hoặc cấu hình đang dùng, rồi chạy kiểm thử phù hợp.

## 5. Chọn nhánh Tomcat cho một ứng dụng Java

### 5.1. Thu thập điều kiện trước khi chọn

Trước khi quyết định nhánh, cần có các thông tin sau:

| Thông tin | Câu hỏi cần trả lời |
|---|---|
| Java runtime | Ứng dụng đang chạy Java nào? Có thể nâng JDK lên mức tối thiểu của nhánh mới không? |
| Servlet namespace | Mã nguồn đang dùng `javax.servlet` hay `jakarta.servlet`? |
| Servlet/JSP specification | Framework và ứng dụng cần mức specification nào? |
| Framework | Spring, Struts, JSF hoặc framework khác có hỗ trợ nhánh Tomcat dự kiến không? |
| Dependency | Driver, thư viện xác thực, logging, WebSocket và thư viện tích hợp có tương thích không? |
| Cấu hình server | Có connector tùy chỉnh, Realm, Valve tùy biến, JNDI hoặc cấu hình cluster cần di chuyển không? |
| Hỗ trợ | Nhánh dự kiến còn được Apache hỗ trợ trong thời gian vận hành mong muốn không? |
| Môi trường | Có reverse proxy, native library, container image hoặc Tomcat embedded cần nâng cấp riêng không? |

Không chọn nhánh chỉ dựa trên số Java mới nhất hoặc số Tomcat lớn nhất. Tương thích ứng dụng và thời gian hỗ trợ phải được đánh giá cùng nhau.

### 5.2. Ma trận quyết định minh họa

| Tình huống | Nhánh nên đánh giá | Lý do và việc cần làm |
|---|---|---|
| Ứng dụng mới, framework đã hỗ trợ Jakarta Servlet 6.1 và Java 17+ | `11.0.x` | Chọn nhánh phát triển hiện tại; xác minh dependency và chạy kiểm thử tích hợp |
| Ứng dụng cần Jakarta EE 10 / Servlet 6.0 hoặc framework chưa sẵn sàng cho 11 | `10.1.x` | Nhánh stable hỗ trợ Servlet 6.0, Java 11+; theo dõi lịch hỗ trợ và chuẩn bị bước nâng tiếp |
| Ứng dụng legacy dùng `javax.servlet` và chưa thể chuyển đổi ngay | `9.0.x` trong thời gian chuyển tiếp | Còn hỗ trợ tại ngày đối chiếu nhưng đã có ngày EOL 31/03/2027; phải có kế hoạch chuyển Jakarta |
| Hệ thống đang dùng `10.0.x` | Chuyển sang `10.1.x` hoặc nhánh mới hơn phù hợp | `10.0.x` đã EOL; kiểm tra migration guide và tương thích Jakarta EE 9 → 10 |
| Hệ thống đang dùng `8.5.x` | Đánh giá đường nâng qua `9.0.x`, `10.1.x` hoặc `11.0.x` | `8.5.x` đã EOL; cần đọc migration guide của các nhánh đi qua và xử lý `javax` → `jakarta` nếu chuyển lên 10+ |

Đối với ứng dụng đang ở Tomcat 9, lựa chọn tiếp tục chạy `9.0.x` chỉ nên là phương án chuyển tiếp có kiểm soát nếu chưa thể migrate ngay. Thời gian còn lại tới ngày kết thúc hỗ trợ phải được đưa vào kế hoạch release và ngân sách kỹ thuật.

### 5.3. Phân biệt Tomcat cài độc lập và Tomcat embedded

Tomcat cài độc lập (standalone) thường được nâng bằng cách thay distribution Tomcat và điều chỉnh cấu hình trong `CATALINA_BASE`. Tomcat embedded được đóng gói như dependency trong ứng dụng hoặc framework, nên phiên bản cần được quản lý qua build file, dependency management hoặc BOM.

Ví dụ dependency embedded trong Maven:

```xml
<dependency>
    <groupId>org.apache.tomcat.embed</groupId>
    <artifactId>tomcat-embed-core</artifactId>
    <version>10.1.62</version>
</dependency>
```

Đây là ví dụ minh họa cho một artifact và một phiên bản; ứng dụng thực tế có thể dùng Spring Boot BOM để quản lý đồng bộ nhiều module Tomcat. Không nên chỉ nâng `tomcat-embed-core` bằng tay nếu các module embed khác vẫn ở phiên bản không tương thích. Kiểm tra dependency tree để xác nhận các artifact Tomcat được căn chỉnh cùng một release line.

Tài liệu nâng cấp Tomcat standalone không bao quát đầy đủ việc nâng Tomcat embedded. Với embedded, cần kiểm tra tài liệu framework, release notes của dependency và cấu hình build của ứng dụng.

## 6. Cách đọc changelog và security advisory

### 6.1. Đọc changelog đúng nhánh

Mỗi nhánh có changelog riêng. Khi đang chạy `10.1.61`, ưu tiên đọc changelog Tomcat 10.1 từ bản đang dùng tới bản dự kiến nâng. Khi đánh giá chuyển nhánh, đọc migration guide và changelog của từng phiên bản liên quan.

Khi rà changelog, tìm các nhóm từ khóa:

- **Security:** CVE, vulnerability, denial of service, information disclosure, authentication, authorization, request smuggling.
- **Connector/network:** HTTP, HTTP/2, TLS, OpenSSL, NIO, NIO2, AJP, WebSocket, proxy.
- **Runtime:** memory leak, thread, classloader, lifecycle, shutdown, startup.
- **Application APIs:** Servlet, JSP, EL, WebSocket, authentication, annotation, deprecation.
- **Resources:** JNDI, JDBC pool, session, clustering, logging và quản lý tài nguyên.

Không chỉ đọc phần “Notable changes”. Phần này thường tóm tắt một số thay đổi nổi bật; changelog chi tiết mới liệt kê toàn bộ thay đổi của bản phát hành.

### 6.2. Tra cứu security advisory

Trang bảo mật Apache Tomcat liệt kê lỗ hổng đã được xử lý theo các nhánh đang hỗ trợ và nhánh EOL. Với mỗi advisory, cần xác định:

1. Phiên bản hoặc dải phiên bản bị ảnh hưởng.
2. Điều kiện để khai thác, ví dụ connector, cấu hình, ứng dụng hoặc tính năng phải được bật.
3. Mức độ tác động và khả năng ảnh hưởng tới môi trường thực tế.
4. Phiên bản đầu tiên đã có bản sửa trên nhánh đang sử dụng.
5. Biện pháp giảm thiểu tạm thời nếu chưa thể nâng cấp ngay.

Nếu một CVE được sửa ở bản phát hành cụ thể, hãy kiểm tra advisory để biết phiên bản đã sửa. Không giả định rằng cài đặt một bản mới ở nhánh khác sẽ tự động tương thích với ứng dụng hiện tại.

### 6.3. Không nhầm bản vá upstream với bản vá của nhà cung cấp hệ điều hành

Một số hệ điều hành hoặc nhà cung cấp hỗ trợ có thể backport bản sửa vào package của họ mà không thay đổi số phiên bản upstream theo cách dễ nhận biết. Vì vậy, nếu Tomcat được cài bằng package manager, hãy kiểm tra:

- Phiên bản upstream mà package dựa trên.
- Release/revision riêng của package do nhà cung cấp phát hành.
- Security advisory và changelog của nhà cung cấp.
- Chính sách hỗ trợ và thời gian cung cấp bản sửa của package đó.

Không so sánh riêng chuỗi `9.0.x` hoặc `10.1.x` rồi kết luận package của hệ điều hành có hay không có bản vá. Cần kiểm tra nguồn phát hành thực tế.

## 7. Quy trình nâng cấp trong cùng một nhánh

Nâng từ `10.1.61` lên `10.1.62` giữ nguyên nhánh `10.1.x`, nhưng vẫn cần kiểm tra release note và xác minh sau triển khai.

### 7.1. Trước khi nâng cấp

1. Ghi nhận phiên bản Tomcat, Java, hệ điều hành, connector, native library và cách cài đặt.
2. Xác định Tomcat standalone hay embedded.
3. Đọc changelog từ phiên bản hiện tại tới phiên bản đích và các security advisory mới.
4. Xác định thay đổi ảnh hưởng cấu hình, dependency hoặc hành vi ứng dụng.
5. Lưu artifact hiện tại, cấu hình đã chỉnh sửa, secret reference và phương án rollback.
6. Kiểm thử trên môi trường staging có Java và cấu hình tương đương production.

### 7.2. Nâng cấp Tomcat standalone

Với cài đặt có phân tách `CATALINA_HOME` và `CATALINA_BASE`, có thể giữ dữ liệu cấu hình riêng trong `CATALINA_BASE` và cập nhật distribution ở `CATALINA_HOME` theo quy trình của tổ chức. Cách bố trí thực tế cần được kiểm tra trước khi thay thế file.

Ví dụ kiểm tra phiên bản trên Linux:

```bash
"$CATALINA_HOME/bin/version.sh"
java -version
```

Trên Windows:

```bat
"%CATALINA_HOME%\bin\version.bat"
java -version
```

Các lệnh này giúp xác minh phiên bản Tomcat và JVM mà script đang sử dụng. Nếu service được khởi chạy bằng một service wrapper, container image hoặc systemd unit riêng, cần kiểm tra đúng đường dẫn và biến môi trường của tiến trình thực tế.

Sau khi triển khai bản mới:

- Khởi động Tomcat và kiểm tra log startup.
- Xác minh đúng Java runtime, Tomcat version và connector.
- Kiểm tra ứng dụng đã được deploy và Context ở trạng thái hoạt động.
- Chạy health check, smoke test và test các luồng quan trọng.
- Kiểm tra access log, exception, thread, connection pool, memory và latency.
- Giữ bản cũ và cấu hình rollback cho tới khi hệ thống ổn định theo thời gian quan sát đã định.

### 7.3. Cập nhật package hoặc container image

Nếu Tomcat được cài bằng package manager, cập nhật theo repository và chính sách của nhà cung cấp. Kiểm tra package changelog và security advisory để biết package có chứa bản sửa upstream nào.

Nếu chạy bằng container image, cập nhật tag hoặc digest image theo quy trình build/deploy. Không dùng tag `latest` như một cơ chế kiểm soát phiên bản production. Nên khóa phiên bản hoặc digest, kiểm tra base image, JDK, Tomcat và cấu hình entrypoint trong cùng một artifact phát hành.

### 7.4. Khi nào cần rollback?

Rollback nếu bản mới gây lỗi nghiêm trọng về startup, request routing, TLS, authentication, session, database hoặc hiệu năng vượt ngưỡng vận hành. Khi rollback, khôi phục cả artifact và các thay đổi cấu hình/dependency tương ứng; chỉ thay binary mà giữ cấu hình đã đổi có thể không đưa hệ thống về trạng thái cũ.

Không rollback một bản sửa bảo mật để quay lại trạng thái dễ bị khai thác mà không có quyết định rủi ro được phê duyệt. Nếu bản mới có vấn đề, tìm bản phát hành kế tiếp đã khắc phục hoặc phương án giảm thiểu phù hợp.

## 8. Quy trình nâng cấp giữa các nhánh

Nâng từ Tomcat 9 lên 10.1 hoặc 11 là thay đổi lớn vì vừa đổi nhánh, vừa thay đổi nền tảng API từ Java EE sang Jakarta EE. Nâng từ 10.1 lên 11 cũng là major upgrade theo cách gọi của Tomcat, dù cả hai đều dùng namespace `jakarta.*`.

### 8.1. Không sao chép nguyên cấu hình cũ sang distribution mới

Tài liệu nâng cấp khuyến nghị bắt đầu từ một bản cài đặt Tomcat mới (stock installation), sau đó điều chỉnh các file cấu hình mới để đáp ứng môi trường. `server.xml` là file quan trọng cần rà soát vì cấu trúc và thuộc tính có thể thay đổi qua các phiên bản.

Các file thường cần so sánh và chuyển cấu hình có chọn lọc gồm:

- `conf/server.xml`
- `conf/web.xml`
- `conf/context.xml`
- `conf/tomcat-users.xml`
- `conf/logging.properties`
- `bin/setenv.sh` hoặc `bin/setenv.bat` nếu có
- `conf/catalina.properties`
- `conf/catalina.policy`
- `conf/jaspic-providers.xml` nếu phiên bản và ứng dụng còn sử dụng

Hãy phân biệt cấu hình mặc định của distribution mới với phần tùy chỉnh của tổ chức. Chỉ chuyển các thay đổi còn cần thiết và kiểm tra thuộc tính đã bị loại bỏ, deprecated hoặc đổi ý nghĩa.

### 8.2. Đọc tất cả migration guide đi qua

Nếu nâng qua nhiều nhánh, hãy đọc migration guide của các phiên bản nằm giữa. Ví dụ, từ Tomcat 8.5 lên Tomcat 10.1 cần xem migration guide của Tomcat 9.0, Tomcat 10.0 và Tomcat 10.1. Nếu nâng tiếp lên 11.0, cần xem thêm migration guide 11.0.

Lý do là thay đổi có thể được giới thiệu ở một nhánh trung gian, dù phiên bản đích không nhắc lại toàn bộ chi tiết. Đọc tuần tự giúp phát hiện API bị loại bỏ, cấu hình không còn được hỗ trợ, thay đổi mặc định và yêu cầu Java mới.

### 8.3. Các lớp cần kiểm thử khi chuyển nhánh

| Khu vực | Kiểm tra |
|---|---|
| Java runtime | JDK có đạt mức tối thiểu và tương thích với framework/driver không? |
| Servlet API | `javax.*` hay `jakarta.*`; dependency nào cần nâng? |
| Build | Compiler, Maven/Gradle plugin, BOM và dependency tree có thống nhất không? |
| WAR | Descriptor, annotation, web fragment, JSP và tag library có chạy không? |
| Security | Realm, authentication, authorization, TLS và cookie/session có giữ hành vi đúng không? |
| Connector | HTTP, HTTP/2, AJP, proxy, TLS và timeout có hoạt động không? |
| Resource | JNDI, DataSource, JDBC driver, pool và transaction có hoạt động không? |
| Logging/monitoring | Access log, JULI, JMX, metric và cảnh báo có còn hoạt động không? |
| Clustering/session | Replication, route, serialization và failover có tương thích không? |
| Vận hành | Startup/shutdown, deploy/redeploy, health check, backup và rollback có hoàn chỉnh không? |

### 8.4. Lộ trình chuyển `javax` sang `jakarta`

Với ứng dụng đang ở Tomcat 9:

1. Kiểm kê toàn bộ API `javax.servlet`, `javax.websocket` và API Java EE liên quan trong mã nguồn, dependency, JSP và descriptor.
2. Xác minh framework phiên bản mới có hỗ trợ Jakarta EE tương ứng.
3. Nâng dependency và plugin build sang phiên bản Jakarta-compatible.
4. Chuyển package/import, annotation, XML descriptor và cấu hình tích hợp cần thiết.
5. Chạy migration tool nếu phù hợp, sau đó rà soát kết quả bằng diff.
6. Biên dịch lại và chạy test trên Tomcat 10.1 hoặc 11 theo nhánh mục tiêu.
7. Kiểm thử chức năng, xác thực, session, upload/download, WebSocket, JNDI và các luồng production quan trọng.

Migration tool hỗ trợ chuyển đổi một số nội dung bytecode và cấu hình, nhưng không thể tự giải quyết mọi khác biệt về hành vi, dependency chưa tương thích hoặc logic nghiệp vụ. Luôn kiểm thử WAR đã chuyển đổi trên đúng phiên bản Tomcat đích.

## 9. Theo dõi phiên bản sau khi triển khai

### 9.1. Ghi nhận phiên bản chính xác

Trong inventory hoặc CMDB, nên ghi tối thiểu:

| Trường | Ví dụ |
|---|---|
| Product | Apache Tomcat |
| Release line | `10.1.x` |
| Exact version | `10.1.62` |
| Java runtime | `17.0.x` |
| Install type | Standalone / OS package / Container / Embedded |
| Connector | NIO HTTP/1.1, HTTP/2, AJP nếu có |
| Native library | Không dùng / Tomcat Native phiên bản cụ thể |
| Configuration baseline | Commit hoặc artifact cấu hình đã kiểm soát |
| Deployment date | Ngày triển khai bản phát hành |
| Support/EOL | Trạng thái và ngày kết thúc hỗ trợ theo nguồn Apache/vendor |

Thông tin này giúp đối chiếu advisory, tái hiện lỗi và lập kế hoạch nâng cấp. Nếu dùng package của nhà cung cấp, cần lưu cả phiên bản upstream và revision package.

### 9.2. Theo dõi nguồn thông tin chính thức

Nên theo dõi các nguồn sau:

- Trang **Which Version Do I Want?** để biết nhánh nào đang được hỗ trợ, Java tối thiểu và specification tương ứng.
- Trang **Upgrading Apache Tomcat** để phân biệt major/minor upgrade và xem hướng dẫn chuyển cấu hình.
- Changelog riêng của từng nhánh để rà soát feature, bug fix, deprecation và thay đổi mặc định.
- Trang **Security** để theo dõi CVE, phiên bản bị ảnh hưởng và bản phát hành đã sửa.
- Migration guide của từng nhánh khi chuyển major version.

Không nên chỉ dựa vào bài viết cũ, blog hoặc số phiên bản trong một image tag. Trạng thái hỗ trợ và latest patch có thể thay đổi; trang dự án Apache là nguồn chuẩn cho trạng thái upstream.

### 9.3. Lịch nâng cấp định kỳ

Một quy trình vận hành có thể chia thành ba nhịp:

1. **Theo dõi:** định kỳ kiểm tra changelog và security advisory của nhánh đang chạy.
2. **Đánh giá:** phân loại thay đổi theo mức độ ảnh hưởng, xác định bản sửa có áp dụng với cấu hình thực tế không và ưu tiên các security fix.
3. **Triển khai:** kiểm thử staging, cập nhật production theo rollout có giám sát và lưu bằng chứng readback phiên bản sau deploy.

Không đợi đến kỳ bảo trì lớn mới kiểm tra lỗ hổng. Với security advisory nghiêm trọng, cần đánh giá mức độ phơi nhiễm và thời gian xử lý theo chính sách ứng phó sự cố của tổ chức.

## 10. Thực hành: đánh giá nâng cấp từ `10.1.61` lên `10.1.62`

Giả sử một ứng dụng đang chạy Tomcat standalone `10.1.61`, Java 17, dùng Jakarta Servlet 6.0, JDBC DataSource và TLS tại reverse proxy.

**Bước 1 — Ghi nhận baseline.** Xác minh phiên bản thực tế bằng `version.sh`/`version.bat`, Java runtime, cách cài đặt và cấu hình `CATALINA_BASE`.

**Bước 2 — Kiểm tra nhánh.** Cả `10.1.61` và `10.1.62` đều thuộc `10.1.x`; đây là nâng cấp trong cùng nhánh, không phải chuyển từ Java EE sang Jakarta EE.

**Bước 3 — Đọc changelog và advisory.** Xem thay đổi từ `10.1.61` tới `10.1.62`, tập trung vào JDBC pool, Realm, cluster encryption và các lỗi bảo mật mới được công bố. Xác minh ứng dụng có sử dụng các thành phần liên quan hay không.

**Bước 4 — Chuẩn bị bản thử nghiệm.** Dùng distribution `10.1.62` và cấu hình tương đương production. Giữ nguyên Java và dependency để cô lập tác động của thay đổi Tomcat trong lượt kiểm thử đầu tiên.

**Bước 5 — Kiểm thử.** Khởi động, triển khai WAR, gọi health endpoint, kiểm tra database, session, authentication, proxy header, TLS ở chặng liên quan, access log và graceful shutdown.

**Bước 6 — Triển khai có kiểm soát.** Cập nhật theo từng instance hoặc từng nhóm nhỏ, theo dõi lỗi startup, HTTP 5xx, latency, pool usage và log. Dừng rollout nếu vượt ngưỡng đã định.

**Bước 7 — Xác minh và lưu inventory.** Chạy lại lệnh kiểm tra version trên tiến trình thực tế, lưu phiên bản `10.1.62`, thời gian triển khai và kết quả smoke test. Giữ artifact cũ để rollback trong thời gian quan sát.

Trường hợp này không cần chuyển `javax` sang `jakarta` vì ứng dụng đã chạy trên nhánh 10.1. Tuy nhiên, vẫn phải đọc changelog và kiểm thử vì bản phát hành mới có thể thay đổi hành vi hoặc sửa lỗi ở thành phần mà ứng dụng đang sử dụng.

## 11. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Tomcat 10” là đủ để xác định phiên bản | Cần phân biệt `10.0.x` đã EOL với `10.1.x` đang được hỗ trợ tại ngày đối chiếu |
| `10.1.62` là một nhánh mới | Đây là bản phát hành cụ thể trong nhánh `10.1.x` |
| Patch release chỉ sửa CVE | Changelog có thể chứa bug fix, feature, enhancement, deprecation và security fix |
| Nâng Tomcat 9 lên 10 chỉ cần thay file cài đặt | Cần xử lý namespace `javax` → `jakarta`, framework, dependency, descriptor và cấu hình |
| Tomcat stable sẽ không còn thay đổi | Stable vẫn nhận các bản phát hành sửa lỗi và cập nhật |
| Tải được bản cũ nghĩa là bản đó còn hỗ trợ | Archive chỉ cung cấp artifact cũ; cần kiểm tra trạng thái support/EOL |
| Apache cung cấp binary patch riêng cho từng CVE | Thông thường cần nâng lên bản Tomcat có chứa bản sửa; source patch có thể được công bố riêng |
| Mọi tính năng đều có sẵn ngay khi đổi nhánh | Feature còn phụ thuộc Java, connector, native library, cấu hình và client |
| Có thể nâng embedded Tomcat như standalone | Embedded cần nâng dependency/BOM và kiểm thử theo framework |
| Có thể thay mọi `javax` thành `jakarta` | Chỉ các API Java EE/Jakarta EE đã đổi namespace; nhiều package Java SE vẫn thuộc `javax` |

## 12. Những điểm cần nhớ

- Nhánh Tomcat có dạng `X.Y.x`; bản phát hành cụ thể có dạng `X.Y.Z`. Trong tài liệu Tomcat, `X.Y` là major version number và `Z` là revision.
- Nhánh quyết định baseline specification, Java tối thiểu, API và vòng đời hỗ trợ; bản phát hành `Z` quyết định mức sửa lỗi/cải tiến đang cài.
- Tomcat 11.0.x triển khai Servlet 6.1 và yêu cầu Java 17+; 10.1.x triển khai Servlet 6.0 và yêu cầu Java 11+; 9.0.x triển khai Servlet 4.0 và yêu cầu Java 8+.
- Tomcat 9 và cũ hơn thuộc Java EE, dùng namespace `javax` cho các API tương ứng; Tomcat 10+ thuộc Jakarta EE, dùng namespace `jakarta`.
- Tomcat 10.0.x và 8.5.x đã EOL; Tomcat 9.0.x có ngày kết thúc hỗ trợ được công bố là 31/03/2027.
- Changelog và security advisory là nguồn để xác định bản phát hành nào chứa sửa lỗi; Apache thường yêu cầu nâng phiên bản đầy đủ thay vì cung cấp binary patch riêng.
- Nâng trong cùng nhánh vẫn cần đọc changelog và kiểm thử; chuyển nhánh cần đọc migration guide và chuyển cấu hình có chọn lọc.
- Sau triển khai, phải xác minh phiên bản của tiến trình thực tế và lưu inventory để lần nâng cấp tiếp theo có dữ liệu đáng tin cậy.

## Tài liệu tham chiếu chính thức

Thông tin nhánh, specification, Java tối thiểu và latest release trong bài được đối chiếu ngày **28/11/2026**. Các số phiên bản và trạng thái hỗ trợ có thể thay đổi sau ngày này.

- [Apache Tomcat — Which Version Do I Want?](https://tomcat.apache.org/whichversion)
- [Apache Tomcat — Upgrading](https://tomcat.apache.org/upgrading.html)
- [Apache Tomcat — Security](https://tomcat.apache.org/security.html)
- [Apache Tomcat 11.0 Changelog](https://tomcat.apache.org/tomcat-11.0-doc/changelog.html)
- [Apache Tomcat 10.1 Changelog](https://tomcat.apache.org/tomcat-10.1-doc/changelog.html)
- [Apache Tomcat 9.0 Changelog](https://tomcat.apache.org/tomcat-9.0-doc/changelog.html)
- [Apache Tomcat Migration Tool for Jakarta EE](https://tomcat.apache.org/download-migration.cgi)
