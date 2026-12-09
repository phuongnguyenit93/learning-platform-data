# Nội suy giá trị, tham chiếu chéo và chu kỳ phụ thuộc

Một cấu hình thường được tạo từ nhiều giá trị: tên môi trường, vùng triển khai, image, địa chỉ dịch vụ, giới hạn tài nguyên, thông tin xác thực và các tham số dùng chung. Nếu lặp lại cùng một giá trị ở nhiều nơi, cấu hình dễ mất đồng bộ khi có thay đổi. Nội suy (interpolation) và tham chiếu chéo (cross-reference) cho phép một trường lấy giá trị từ biến, nguồn cấu hình khác hoặc thuộc tính của tài nguyên khác.

Khi một giá trị phụ thuộc vào giá trị khác, hệ thống cấu hình cần xác định thứ tự giải quyết các phụ thuộc. Những quan hệ này tạo thành một đồ thị. Nếu đồ thị không có chu kỳ, engine có thể sắp xếp các nút theo thứ tự phụ thuộc để tính giá trị. Nếu một giá trị phụ thuộc ngược lại chính nó, trực tiếp hoặc gián tiếp, engine có thể không biết phải bắt đầu từ đâu và cần báo lỗi chu kỳ.

Trong lập trình khai báo, người viết mô tả quan hệ giữa các giá trị; engine chịu trách nhiệm phân giải tham chiếu, kiểm tra kiểu, phát hiện phụ thuộc và tạo cấu hình cuối cùng. Hiểu rõ quá trình này giúp cấu hình dễ tái sử dụng, có thể dự đoán và an toàn hơn.

## 1. Nội suy và tham chiếu chéo là gì?

**Nội suy giá trị** là thay một biểu thức hoặc placeholder trong cấu hình bằng giá trị được tính từ biến, môi trường hoặc một biểu thức khác.

Ví dụ minh họa:

~~~text
service_name = "orders-{{environment}}"
~~~

Nếu environment có giá trị production, engine có thể tạo ra chuỗi orders-production. Cú pháp {{environment}} ở đây chỉ là ví dụ minh họa; YAML bản thân nó không định nghĩa cơ chế nội suy. Mỗi công cụ cấu hình có cú pháp và quy tắc riêng.

**Tham chiếu chéo** là khi một trường tham chiếu tới một giá trị đã được định nghĩa ở nơi khác thay vì chép lại giá trị đó.

~~~text
database_host = reference(database.endpoint)
application_url = "https://" + reference(service.public_host)
~~~

Trường application_url phụ thuộc vào service.public_host; nếu địa chỉ dịch vụ thay đổi, URL có thể được tính lại từ tham chiếu. Một số hệ thống giữ tham chiếu dưới dạng biểu thức đến lúc triển khai; một số hệ thống thay tham chiếu bằng giá trị cụ thể khi render cấu hình.

Hai khái niệm thường đi cùng nhau nhưng không hoàn toàn giống nhau:

- Nội suy thường nói về việc xây dựng một giá trị từ nhiều phần hoặc biểu thức.
- Tham chiếu chéo nói về quan hệ phụ thuộc giữa các giá trị được định nghĩa ở những vị trí khác nhau.
- Một phép nội suy có thể chứa nhiều tham chiếu; một tham chiếu cũng có thể trả về nguyên một giá trị mà không cần ghép chuỗi.

## 2. Vì sao không nên sao chép cùng một giá trị ở nhiều nơi?

Giả sử ứng dụng và worker đều cần tên database:

~~~yaml
application:
  database:
    host: db-prod.internal

worker:
  database:
    host: db-prod.internal
~~~

Hai giá trị hiện giống nhau. Nhưng khi chuyển database sang db-primary.internal, người sửa có thể chỉ cập nhật một nơi. Ứng dụng kết nối đúng còn worker tiếp tục dùng địa chỉ cũ.

Có thể khai báo một giá trị dùng chung rồi tham chiếu:

~~~yaml
shared:
  database_host: db-primary.internal

application:
  database:
    host: "{{shared.database_host}}"

worker:
  database:
    host: "{{shared.database_host}}"
~~~

Đây là cú pháp giả định để minh họa ý tưởng, không phải cú pháp nội suy chuẩn của YAML. Một công cụ như Helm, Jsonnet, CUE, Terraform hoặc hệ thống template riêng sẽ có cách định nghĩa và resolve tham chiếu khác nhau.

Việc dùng tham chiếu giúp:

- Giảm lặp và tránh các bản sao bị lệch nhau.
- Thể hiện quan hệ giữa cấu hình và tài nguyên.
- Cho phép thay đổi một giá trị ở một nơi.
- Tạo dependency graph để engine biết thứ tự tính toán hoặc triển khai.
- Hỗ trợ tái sử dụng cấu hình theo môi trường và theo thành phần.

Tuy nhiên, quá nhiều tham chiếu gián tiếp có thể khiến người đọc khó biết giá trị cuối cùng đến từ đâu. Cần giữ cấu trúc tên biến rõ ràng, giới hạn số tầng tham chiếu và cung cấp công cụ hiển thị giá trị đã resolve.

## 3. Các nguồn giá trị thường gặp

Một trường cấu hình có thể nhận giá trị từ nhiều nguồn:

| Nguồn | Ví dụ | Điều cần xác định |
|---|---|---|
| Literal | port = 8080 | Giá trị cố định trong file. |
| Biến đầu vào | region, environment, replica_count | Ai cung cấp và kiểu dữ liệu là gì? |
| Giá trị mặc định | timeout mặc định 30 giây | Khi nào default được áp dụng? |
| Biến môi trường | APP_REGION | Tiến trình nào cung cấp và môi trường nào được đọc? |
| File cấu hình khác | common.yaml, production.yaml | Quy tắc merge và thứ tự nạp file. |
| Secret store | mật khẩu, token, private key | Cách phân quyền, resolve và che giá trị. |
| Thuộc tính tài nguyên | database.endpoint, subnet.id | Tài nguyên phải tồn tại trước hay chỉ cần biểu thức tham chiếu? |
| Giá trị tính toán | concat, join, lower, lookup | Hàm nào được phép và kiểu đầu vào/đầu ra? |

Thứ tự ưu tiên giữa các nguồn không giống nhau ở mọi công cụ. Một hệ thống có thể ưu tiên tham số dòng lệnh hơn biến môi trường, rồi đến file theo môi trường và giá trị mặc định; hệ thống khác có quy tắc khác. Phải đọc đúng hợp đồng của công cụ, không tự giả định rằng biến môi trường luôn thắng file cấu hình.

## 4. Nội suy trong các công cụ có cú pháp khác nhau

YAML là định dạng biểu diễn dữ liệu. Nó không tự quy định rằng chuỗi có dạng placeholder phải được thay bằng biến môi trường hoặc tham chiếu một trường khác. Cơ chế nội suy thuộc về công cụ đọc YAML hoặc lớp template chạy trước/sau parser.

### Biến môi trường trong Docker Compose

Docker Compose hỗ trợ nội suy biến môi trường trong file Compose. Ví dụ:

~~~yaml
services:
  api:
    image: "example/api:$IMAGE_TAG"
    environment:
      APP_ENV: "$APP_ENV"
~~~

Compose thay các biến môi trường trong nội dung file khi xử lý cấu hình. Nó cũng hỗ trợ dạng có default và dạng yêu cầu biến bắt buộc; các toán tử có quy tắc riêng cho trường hợp biến chưa được đặt hoặc có giá trị rỗng. Cần đọc đúng cú pháp của phiên bản Compose đang dùng.

Nội suy của Compose diễn ra khi Compose đọc và xử lý file; nó không phải tính năng nội suy chung của YAML và không đồng nghĩa container sẽ tự đọc mọi biến từ máy host. Phần environment mới là cấu hình biến được truyền vào container.

### Tham chiếu tài nguyên trong Terraform

Terraform dùng biểu thức tham chiếu để lấy thuộc tính từ input variable, local value, data source và resource:

~~~hcl
variable "region" {
  type    = string
  default = "ap-southeast-1"
}

resource "example_network" "main" {
  region = var.region
}

resource "example_subnet" "app" {
  network_id = example_network.main.id
  zone       = "ap-southeast-1a"
}
~~~

Biểu thức example_network.main.id tham chiếu thuộc tính id của tài nguyên mạng. Terraform nhận ra quan hệ phụ thuộc: subnet cần network được tạo hoặc có thông tin phù hợp trước khi có thể hoàn tất thao tác của nó. Quan hệ này được đưa vào đồ thị phụ thuộc để lập kế hoạch và điều phối thực thi.

Trong Terraform, tham chiếu trực tiếp tới thuộc tính thường đủ để tạo dependency ngầm. depends_on được dùng khi có phụ thuộc thực sự nhưng không thể thể hiện qua tham chiếu dữ liệu, chẳng hạn cần đảm bảo một hành động hoặc tài nguyên khác hoàn tất trước.

### Template trong Helm

Helm dùng template dựa trên Go template để render manifest Kubernetes:

~~~yaml
metadata:
  name: {{ .Release.Name }}-api
spec:
  replicas: {{ .Values.api.replicas }}
~~~

.Release.Name và .Values.api.replicas được lấy từ context Helm khi render chart. Đây là quá trình template rendering. Nó không đồng nghĩa với cơ chế dependency graph của Terraform: template có thể thay giá trị trong văn bản, còn quan hệ triển khai giữa các tài nguyên Kubernetes cần được thể hiện và xử lý theo cơ chế của Kubernetes hoặc công cụ triển khai.

Ba ví dụ trên cho thấy cùng một ý tưởng lấy giá trị từ nơi khác nhưng cú pháp, thời điểm resolve và semantics khác nhau. Khi viết tài liệu hoặc debug, luôn xác định công cụ đang xử lý cấu hình.

## 5. Quá trình resolve giá trị

Một engine cấu hình thường thực hiện một số giai đoạn khái quát:

1. **Load:** đọc các file, biến đầu vào, tham số và nguồn cấu hình.
2. **Parse:** chuyển văn bản thành cấu trúc nội bộ.
3. **Merge:** hợp nhất các lớp cấu hình theo quy tắc ưu tiên của công cụ.
4. **Resolve references:** tìm giá trị của biến và tham chiếu chéo.
5. **Evaluate expressions:** thực hiện phép nội suy, nối chuỗi, lookup hoặc tính toán được phép.
6. **Type/schema validation:** xác minh kiểu, trường bắt buộc, miền giá trị và cấu trúc.
7. **Plan/render/apply:** tạo kết quả cuối, kế hoạch thay đổi hoặc cấu hình gửi tới hệ thống đích.

Đây là mô hình khái quát; một công cụ có thể merge trước parse, resolve lười khi cần hoặc lặp lại một số giai đoạn. Điểm quan trọng là xác định giai đoạn nào đọc nguồn nào và thời điểm nào giá trị được cố định.

~~~text
File cấu hình     Biến đầu vào     Secret store
      |                |                |
      +----------------+----------------+
                       |
                       v
                Load và parse
                       |
                       v
                Merge / defaults
                       |
                       v
               Resolve references
                       |
                       v
                Evaluate values
                       |
                       v
                Validate schema
                       |
                       v
                Render / plan
                       |
                       v
                Apply / runtime
~~~

### Eager và lazy resolution

**Eager resolution** tính các giá trị sớm, thường trong lúc load hoặc render cấu hình. Lợi ích là lỗi thiếu biến hoặc chu kỳ có thể được phát hiện trước khi triển khai. Kết quả render cũng dễ lưu lại để review.

**Lazy resolution** chỉ tính giá trị khi một thành phần thực sự cần. Cách này có thể tránh tính những nhánh không dùng, hỗ trợ tham chiếu tới tài nguyên chỉ được biết trong giai đoạn sau. Đổi lại, lỗi có thể xuất hiện muộn hơn, chẳng hạn khi chạy một tác vụ hoặc khi truy cập một trường.

Không nên coi lazy luôn tốt hơn hoặc eager luôn an toàn hơn. Hãy xem yêu cầu về khả năng tái lập, thời điểm lỗi phải xuất hiện và cách engine xử lý giá trị động.

## 6. Dependency graph: biểu diễn quan hệ phụ thuộc

Khi giá trị B cần A để tính, B phụ thuộc vào A. Ta có thể biểu diễn quan hệ đó thành một đồ thị có hướng:

~~~text
region
   |
   v
network
   |
   v
subnet
   |
   v
application
~~~

Trong đồ thị này:

- region là đầu vào cho network.
- network tạo ra hoặc cung cấp ID cần cho subnet.
- subnet cung cấp thông tin mạng cho application.

Nếu vẽ cạnh theo chiều từ dependency tới dependent, cạnh network → subnet nghĩa là subnet cần network. Một thứ tự topo hợp lệ là region, network, subnet, application.

### Thứ tự topo

Với đồ thị có hướng không chu trình (DAG), topological sort tìm một thứ tự sao cho mỗi nút xuất hiện sau các nút mà nó phụ thuộc. Engine có thể dùng thứ tự này để tính giá trị hoặc lập kế hoạch tạo tài nguyên.

Một đồ thị có thể có nhiều thứ tự topo hợp lệ. Nếu hai tài nguyên không phụ thuộc nhau, engine có thể xử lý chúng song song khi các ràng buộc khác cho phép.

Ví dụ:

~~~text
          network
          /     \
         v       v
      subnet   firewall
          \     /
           v   v
        application
~~~

subnet và firewall cùng phụ thuộc network, còn application cần cả hai. Sau khi network sẵn sàng, subnet và firewall có thể được xử lý độc lập; application chỉ bắt đầu khi cả hai dependency đã hoàn tất.

## 7. Chu kỳ phụ thuộc là gì?

Chu kỳ xuất hiện khi một giá trị phụ thuộc trực tiếp hoặc gián tiếp vào chính nó.

### Chu kỳ trực tiếp

~~~text
port = port + 1
~~~

Giá trị port cần chính giá trị hiện tại của nó để tính ra giá trị mới. Nếu không có cơ chế state transition hoặc giá trị khởi tạo được định nghĩa rõ, engine không thể resolve biểu thức như một cấu hình tĩnh.

### Chu kỳ gián tiếp

~~~text
database_url phụ thuộc database_host
database_host phụ thuộc service_endpoint
service_endpoint phụ thuộc database_url
~~~

Đồ thị có chu trình database_url → database_host → service_endpoint → database_url nếu cạnh được vẽ từ giá trị được tham chiếu tới giá trị phụ thuộc. Không có nút nào có thể được tính trước theo cách resolve thông thường.

### Ví dụ trong cấu hình

~~~yaml
services:
  api:
    host: "{{database.host}}"

database:
  host: "{{api.host}}"
~~~

Hai trường tham chiếu lẫn nhau. Nếu engine chỉ hỗ trợ resolve theo đồ thị phụ thuộc tĩnh, nó sẽ phát hiện chu kỳ và báo lỗi thay vì đoán một giá trị.

## 8. Vì sao chu kỳ thường không thể resolve?

Với nội suy cấu hình thông thường, mỗi nút được tính từ các giá trị đầu vào đã có. Nếu A cần B và B cần A, không có thứ tự topo nào thỏa mãn cả hai quan hệ.

~~~text
   +---------+
   |    A    |<------+
   +---------+       |
        |            |
        v            |
   +---------+       |
   |    B    |-------+
   +---------+
~~~

Một số hệ thống toán học có thể giải vòng phụ thuộc bằng cách tìm fixed point hoặc giải hệ phương trình. Nhưng đây là cơ chế khác với nội suy cấu hình thông thường. Không nên giả định engine template hoặc IaC sẽ tự tìm nghiệm cho chu kỳ.

Nếu một hệ thống hỗ trợ fixed-point evaluation, cần có ngữ nghĩa xác định:

- Miền giá trị và thứ tự của miền (nếu dùng lattice).
- Hàm chuyển đổi có đơn điệu không.
- Điều kiện dừng hoặc hội tụ là gì.
- Cách xử lý nhiều nghiệm hoặc không có nghiệm.
- Giới hạn số vòng lặp và tài nguyên.

Nếu không có các bảo đảm này, vòng lặp giải quyết có thể không kết thúc hoặc cho kết quả không ổn định.

## 9. Phát hiện và chẩn đoán chu kỳ

Engine thường xây dependency graph rồi dùng thuật toán duyệt đồ thị hoặc topological sort. Nếu không thể sắp xếp toàn bộ nút theo thứ tự topo, đồ thị có chu kỳ.

Các thuật toán thường dùng:

- DFS với trạng thái chưa thăm, đang thăm và đã hoàn tất. Nếu gặp lại một nút đang thăm, đã phát hiện chu kỳ.
- Kahn's algorithm: liên tục lấy nút có indegree bằng 0; nếu còn nút nhưng không lấy được thêm, phần còn lại chứa chu kỳ hoặc phụ thuộc vào chu kỳ.
- Strongly connected components (SCC): tìm các thành phần liên thông mạnh; một SCC có nhiều nút hoặc một self-loop cho biết có chu kỳ.

### Thông báo lỗi nên chỉ ra đường đi

Thông báo chung như "circular dependency" chưa đủ để sửa. Một engine tốt nên hiển thị đường đi:

~~~text
Circular dependency detected:
module.api.url
  -> module.database.endpoint
  -> module.network.private_dns
  -> module.api.url
~~~

Người phát triển có thể lần theo từng tham chiếu để xác định quan hệ nào không cần thiết hoặc nên chuyển thành đầu vào bên ngoài.

### Phân biệt chu kỳ thật và phụ thuộc không rõ

Một tham chiếu không tồn tại không phải chu kỳ. Ví dụ service.endpoint tham chiếu database.host nhưng không có trường database.host, đó là missing reference. Nếu engine không đủ quyền đọc secret store hoặc API provider, đó là lỗi quan sát/resolve. Cần phân loại riêng:

| Lỗi | Ý nghĩa | Hướng xử lý |
|---|---|---|
| Missing reference | Tên biến hoặc thuộc tính không tồn tại. | Kiểm tra tên, scope, file và nguồn đầu vào. |
| Unresolved/unknown value | Giá trị chưa có ở giai đoạn hiện tại. | Kiểm tra thời điểm resolve và nguồn cung cấp. |
| Type mismatch | Giá trị có nhưng không đúng kiểu mong đợi. | Chuyển kiểu có kiểm soát hoặc sửa schema/đầu vào. |
| Cycle | Có đường phụ thuộc quay về nút ban đầu. | Tách phụ thuộc, đưa một giá trị thành input hoặc thiết kế lại mô hình. |
| Permission/lookup failure | Không thể đọc nguồn tham chiếu. | Kiểm tra quyền, kết nối và trạng thái nguồn. |

## 10. Cách phá chu kỳ phụ thuộc

Không nên phá chu kỳ bằng cách bỏ qua kiểm tra hoặc hard-code một giá trị ngẫu nhiên. Hãy xác định vì sao hai thành phần cần nhau và đưa quan hệ về dạng có thể giải quyết.

### Tách một giá trị thành input độc lập

Nếu database cần hostname của API nhưng API lại cần endpoint của database, có thể một trong hai giá trị thực ra nên đến từ DNS hoặc service registry độc lập:

~~~text
dns_name (input độc lập)
   |             |
   v             v
database      application
   |             ^
   +---- endpoint+
~~~

Thay vì để database và application tự suy ra địa chỉ của nhau, khai báo một tên dịch vụ ổn định do DNS/service discovery quản lý. Mỗi thành phần tham chiếu tới tên đó hoặc endpoint được công bố theo một chiều rõ ràng.

### Chuyển một dependency thành đầu vào được cung cấp từ bên ngoài

Nếu một module cần ID của tài nguyên do module khác tạo, hãy truyền ID qua input/output contract. Không nên để hai module tham chiếu chéo toàn bộ cấu hình của nhau.

Ví dụ:

~~~text
Module network tạo subnet_id
          |
          v
Module application nhận subnet_id làm input
~~~

Quan hệ một chiều làm rõ thứ tự triển khai và giảm liên kết chặt.

### Tách giai đoạn bootstrap và runtime

Một số hệ thống có phụ thuộc vòng vì tài nguyên cần endpoint của nhau ngay lúc tạo, nhưng thực tế chỉ cần endpoint sau khi cả hai đã tồn tại. Có thể chia thành hai giai đoạn:

1. Tạo tài nguyên nền tảng với địa chỉ hoặc tên ổn định.
2. Sau khi tài nguyên tồn tại, cập nhật cấu hình runtime để các thành phần biết endpoint của nhau.

Ví dụ, tạo database và service discovery trước, rồi triển khai ứng dụng với địa chỉ database đã được công bố. Cần đảm bảo giai đoạn thứ hai có thể chạy lại an toàn và xử lý được trạng thái một phần.

### Dùng một nguồn điều phối chung

Nếu hai thành phần cần cùng một quyết định, hãy đưa quyết định đó vào module hoặc policy chung. Hai phía đọc cùng một giá trị thay vì suy ra lẫn nhau. Cách này phù hợp khi quan hệ thực chất là một cấu hình dùng chung, không phải phụ thuộc tài nguyên.

## 11. Kiểu dữ liệu, giá trị mặc định và lỗi resolve

Nội suy chuỗi có thể làm mất kiểu dữ liệu. Ví dụ, giá trị số 3 nếu được nối vào chuỗi sẽ trở thành văn bản "3". Nếu trường replicas yêu cầu integer, engine cần biết biểu thức trả về số chứ không phải chuỗi.

~~~text
replicas = 3                 # số nguyên
replicas = "{{count}}"       # có thể là chuỗi tùy engine
replicas = reference(count)  # biểu thức có thể giữ kiểu số
~~~

Đây là ký pháp khái niệm. Cú pháp và hành vi kiểu phụ thuộc công cụ. Khi có thể, dùng tham chiếu có kiểu hoặc biểu thức trả về kiểu đích thay vì nội suy mọi thứ thành chuỗi.

### Giá trị mặc định và tham chiếu chưa được cung cấp

Một cấu hình có thể cho phép biến tùy chọn với default. Nhưng cần phân biệt:

- Không được cung cấp biến.
- Được cung cấp biến với giá trị rỗng.
- Được cung cấp null.
- Tham chiếu tới tên không tồn tại.
- Giá trị chỉ có thể biết sau khi tạo tài nguyên.

Các trường hợp này có thể có hành vi khác nhau. Ví dụ, default chỉ được dùng khi biến không được đặt; giá trị rỗng có thể được coi là giá trị hợp lệ và không kích hoạt default. Một số engine có kiểu optional hoặc unknown để thể hiện trạng thái chưa thể xác định.

### Không che giấu lỗi bằng default quá rộng

Nếu endpoint bắt buộc nhưng tham chiếu bị thiếu, tự động thay bằng localhost có thể làm ứng dụng khởi động với cấu hình sai mà không báo lỗi rõ ràng. Default nên phản ánh một giá trị thực sự an toàn và hợp lệ cho môi trường đó.

Với trường bắt buộc, nên fail fast và hiển thị:

- Tên trường không resolve được.
- Nguồn tham chiếu dự kiến.
- Scope hoặc module chứa tham chiếu.
- Giá trị đầu vào còn thiếu (không in secret).
- Giai đoạn resolve gặp lỗi.

## 12. Scope, tên biến và khả năng tái sử dụng

Tham chiếu chéo cần có quy tắc định danh rõ ràng. Một tên như endpoint có thể xuất hiện trong nhiều module, nhiều môi trường hoặc nhiều instance tài nguyên. Engine cần biết đang tham chiếu tới endpoint nào.

Các mô hình scope thường gặp:

- Global/module scope: biến dùng chung trong phạm vi cấu hình.
- Environment scope: giá trị khác nhau giữa dev, staging và production.
- Resource scope: thuộc tính của một tài nguyên cụ thể.
- Module input/output: giao diện dữ liệu giữa các module.
- Runtime scope: giá trị chỉ tồn tại khi ứng dụng hoặc controller đang chạy.

Nên dùng tên có ngữ cảnh, ví dụ database.primary.endpoint thay vì endpoint chung chung. Khi module được tái sử dụng, truyền giá trị qua input/output contract thay vì tham chiếu tới tên toàn cục không rõ nguồn.

### Hạn chế tham chiếu gián tiếp quá sâu

Ví dụ:

~~~text
app.url
  -> local.public_host
      -> module.gateway.hostname
          -> environment.edge_domain
              -> global.domain
~~~

Chuỗi tham chiếu dài khiến việc tìm nguồn giá trị cuối cùng khó hơn. Một thay đổi ở global.domain có thể ảnh hưởng nhiều thành phần mà người sửa không nhận ra. Nên có lệnh hoặc báo cáo hiển thị giá trị đã resolve và toàn bộ nguồn phụ thuộc, đồng thời giữ số tầng tham chiếu ở mức dễ hiểu.

## 13. Secret và dữ liệu nhạy cảm trong nội suy

Nội suy có thể đưa secret vào file cấu hình cuối, command line, log hoặc output render. Đây là rủi ro nếu công cụ không kiểm soát nơi giá trị được ghi.

Các nguyên tắc quan trọng:

- Tham chiếu secret từ secret manager hoặc nguồn được bảo vệ thay vì lưu plaintext trong repository.
- Không in secret khi hiển thị dependency graph, plan, diff hoặc lỗi resolve.
- Tránh đưa secret vào command-line argument nếu hệ điều hành hoặc công cụ có thể ghi lại process list.
- Kiểm tra file render và artifact trung gian có được lưu lâu dài, backup hoặc đưa vào log không.
- Dùng quyền tối thiểu cho identity đọc secret.
- Xoay vòng secret và xác định cách cấu hình mới được nạp vào runtime.
- Không nội suy secret vào trường không cần thiết hoặc vào metadata dễ bị hiển thị.

Một số công cụ đánh dấu giá trị là sensitive để che trong output. Che hiển thị không có nghĩa secret không xuất hiện trong state hoặc file trung gian. Hãy đọc đúng mô hình lưu trữ và bảo vệ của công cụ.

## 14. Kiểm thử cấu hình có nội suy và tham chiếu

Một cấu hình có thể parse thành công nhưng vẫn lỗi khi resolve hoặc khi áp dụng. Nên kiểm tra theo từng giai đoạn:

### Kiểm thử đầu vào và merge

- Giá trị mặc định có được dùng đúng khi biến không được cung cấp không?
- Giá trị từ file môi trường, biến môi trường và CLI có đúng thứ tự ưu tiên không?
- Trường rỗng, null và trường bị bỏ qua có khác nhau như yêu cầu không?
- Cấu hình môi trường này có vô tình kế thừa secret hoặc endpoint của môi trường khác không?

### Kiểm thử tham chiếu

- Mọi tham chiếu có nguồn tồn tại không?
- Scope có trỏ đúng module, resource và environment không?
- Giá trị trả về có đúng kiểu và đơn vị không?
- Tham chiếu tới tài nguyên chưa tạo có được xử lý theo đúng giai đoạn không?
- Có self-reference hoặc chu kỳ gián tiếp không?

### Kiểm thử kết quả render

- Giá trị cuối có đúng như mong đợi không?
- Placeholder nào còn sót lại?
- Chuỗi có được escape đúng trong YAML, JSON, shell hoặc template đích không?
- Secret có bị lộ trong output hoặc artifact không?
- Thay đổi một input ảnh hưởng tới những trường nào?

### Kiểm thử dependency graph

- Đồ thị có thể sắp xếp topo không?
- Các tài nguyên độc lập có thể được thực thi song song an toàn không?
- Khi một dependency thất bại, các nút phụ thuộc có dừng đúng cách không?
- Thông báo chu kỳ có chỉ ra đường phụ thuộc để sửa không?
- Kết quả có ổn định khi thứ tự file hoặc thứ tự khai báo thay đổi không?

## 15. Quy trình debug một tham chiếu bị lỗi

Khi một cấu hình không resolve được, hãy đi theo trình tự:

1. Xác định chính xác trường bị lỗi và biểu thức tham chiếu.
2. Xác nhận cú pháp thuộc đúng công cụ và đúng phiên bản.
3. Kiểm tra nguồn giá trị: input, environment, file, output resource hoặc secret store.
4. Kiểm tra scope và tên định danh; phân biệt tên không tồn tại với giá trị chưa sẵn sàng.
5. Kiểm tra kiểu dữ liệu, default, null và quy tắc merge.
6. Xem dependency graph hoặc đường đi tham chiếu.
7. Nếu có chu kỳ, xác định strongly connected component và chọn một giá trị làm input độc lập hoặc tách giai đoạn.
8. Render/plan lại trong môi trường an toàn và xem diff.
9. Xác minh secret không xuất hiện trong log hoặc artifact.
10. Chạy kiểm thử để đảm bảo cấu hình sau sửa có thể resolve và hội tụ ổn định.

Không nên sửa bằng cách hard-code ngay giá trị cuối nếu chưa hiểu nguồn gốc. Làm vậy có thể che giấu quan hệ phụ thuộc và tạo thêm bản sao cấu hình.

## Ghi nhớ

Nội suy thay biểu thức bằng giá trị; tham chiếu chéo tạo quan hệ giữa các trường hoặc tài nguyên. Các quan hệ này hình thành dependency graph mà engine dùng để resolve và lập thứ tự thực thi. Với cấu hình thông thường, đồ thị cần không có chu kỳ để có thể sắp xếp topo; tham chiếu thiếu, giá trị chưa biết, lỗi kiểu và lỗi quyền là những loại lỗi khác nhau cần được chẩn đoán riêng. Hãy dùng cú pháp đúng của từng công cụ, giữ kiểu dữ liệu, quản lý scope và secret rõ ràng, đồng thời kiểm tra đồ thị cùng kết quả render trước khi apply.
