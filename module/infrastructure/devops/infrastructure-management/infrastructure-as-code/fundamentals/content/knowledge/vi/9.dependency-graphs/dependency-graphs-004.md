# Thực thi song song và các ràng buộc cần tuần tự

Khi áp dụng Infrastructure as Code (IaC), công cụ cần xác định thao tác nào phải hoàn tất trước và thao tác nào có thể chạy cùng lúc. Tạo mạng phải diễn ra trước khi tạo subnet phụ thuộc vào mạng đó; nhưng hai subnet độc lập trong cùng một mạng có thể được tạo song song. Nếu mọi thao tác đều bị ép chạy tuần tự, triển khai sẽ chậm. Nếu bỏ qua một phụ thuộc thật sự, các thao tác có thể chạy quá sớm, thất bại hoặc tạo ra trạng thái không nhất quán.

Công cụ IaC giải quyết bài toán này bằng cách xây dựng đồ thị phụ thuộc từ cấu hình và trạng thái cần quản lý. Đồ thị cho biết thứ tự hợp lệ, còn bộ thực thi chọn những nút đã sẵn sàng để chạy đồng thời. Hiểu cách đồ thị điều khiển thực thi giúp người viết cấu hình vừa tận dụng được song song hóa, vừa giữ các ràng buộc cần thiết cho tính đúng đắn và độ tin cậy.

Trong module `DEVOPS_IAC_FUNDAMENTALS`, nội dung này gắn trực tiếp với việc mô tả phụ thuộc, quản lý state và rà soát kế hoạch thay đổi. Các ví dụ dùng cú pháp gần Terraform/HCL; chi tiết lập đồ thị và giới hạn thực thi có thể khác giữa các công cụ IaC.

## 1. Đồ thị phụ thuộc điều khiển thứ tự thực thi

Đồ thị phụ thuộc (dependency graph) biểu diễn các thao tác hoặc tài nguyên bằng **nút (node)** và quan hệ cần có trước bằng **cạnh (edge)**. Với quy ước cạnh A → B, thao tác A phải hoàn thành trước khi B có thể bắt đầu.

Trong quy trình IaC, nút có thể đại diện cho việc đọc dữ liệu, tạo tài nguyên, cập nhật tài nguyên, gọi provider hoặc tính toán đầu ra. Đồ thị cho công cụ biết:

- thao tác nào chưa thể bắt đầu vì còn phụ thuộc chưa hoàn tất;
- thao tác nào đã sẵn sàng để thực thi;
- nhóm thao tác nào độc lập và có thể chạy song song;
- thứ tự phù hợp khi cập nhật hoặc hủy tài nguyên.

Một đồ thị phụ thuộc hợp lệ cho triển khai thông thường là đồ thị có hướng không chu trình (Directed Acyclic Graph - DAG): các cạnh có hướng và không tồn tại đường đi nào quay trở lại nút ban đầu. Nếu các phụ thuộc tạo thành chu kỳ, công cụ không thể tìm được thứ tự thực thi thỏa mãn tất cả ràng buộc.

Ví dụ, một ứng dụng cần mạng, hai subnet, hai máy chủ và một bộ cân bằng tải:

```mermaid
flowchart TD
    A[Tạo mạng] --> B[Tạo subnet A]
    A --> C[Tạo subnet B]
    B --> D[Tạo máy chủ A]
    C --> E[Tạo máy chủ B]
    D --> F[Cấu hình nhóm đích]
    E --> F
    F --> G[Kết nối bộ cân bằng tải]
```

Sau khi mạng được tạo, hai subnet có thể được tạo song song. Khi từng subnet sẵn sàng, máy chủ tương ứng có thể được tạo. Bước cấu hình nhóm đích cần cả hai máy chủ nên chỉ bắt đầu sau khi cả hai nhánh hoàn tất.

## 2. Phụ thuộc ngầm được suy ra từ tham chiếu

Phần lớn công cụ IaC có thể tự suy ra phụ thuộc khi một tài nguyên tham chiếu thuộc tính của tài nguyên khác. Trong Terraform, đây là **implicit dependency**.

```hcl
resource "example_network" "main" {
  cidr_block = "10.80.0.0/16"
}

resource "example_subnet" "app" {
  network_id = example_network.main.id
  cidr_block = "10.80.1.0/24"
}

resource "example_server" "app" {
  subnet_id = example_subnet.app.id
  size      = "medium"
}
```

Trong ví dụ:

- `example_subnet.app` tham chiếu `example_network.main.id`, vì vậy mạng phải được tạo trước subnet.
- `example_server.app` tham chiếu ID subnet, vì vậy subnet phải sẵn sàng trước máy chủ.
- Công cụ có thể suy ra chuỗi phụ thuộc từ các tham chiếu mà không cần người viết khai báo thêm thứ tự.

Phụ thuộc ngầm thường là lựa chọn dễ bảo trì nhất vì nó thể hiện quan hệ dữ liệu thực tế. Khi một thuộc tính đầu ra của tài nguyên A được dùng làm đầu vào của B, chính biểu thức tham chiếu vừa truyền dữ liệu vừa cho công cụ biết thứ tự cần thiết.

Không nên thay tham chiếu bằng cách điền cứng ID do nền tảng cấp nếu tài nguyên được quản lý trong cùng cấu hình. ID điền cứng làm mất quan hệ dữ liệu, khiến công cụ khó biết B cần chờ A và làm cấu hình kém tái sử dụng giữa các môi trường.

## 3. Phụ thuộc tường minh khi quan hệ không thể hiện qua dữ liệu

Đôi khi một tài nguyên phải chờ một thao tác khác dù không sử dụng trực tiếp thuộc tính đầu ra của thao tác đó. Trong Terraform, có thể khai báo **explicit dependency** bằng `depends_on`.

Ví dụ, máy chủ cần chờ một liên kết quyền truy cập được tạo xong trước khi khởi tạo:

```hcl
resource "example_service_identity" "app" {
  name = "application-identity"
}

resource "example_access_binding" "app" {
  identity_id = example_service_identity.app.id
  role        = "application-runtime"
}

resource "example_server" "app" {
  subnet_id = example_subnet.app.id

  depends_on = [example_access_binding.app]
}
```

Máy chủ không dùng thuộc tính của `example_access_binding.app` trong cấu hình, nhưng hệ thống cần ràng buộc rằng liên kết quyền phải được tạo trước. `depends_on` bổ sung quan hệ thứ tự đó.

Nên dùng phụ thuộc tường minh khi:

- có quan hệ vận hành thật nhưng không được biểu diễn qua một thuộc tính tham chiếu;
- tài nguyên cần chờ một policy, binding hoặc cấu hình nền được áp dụng;
- cần làm rõ một ràng buộc thứ tự mà công cụ không thể suy ra từ dữ liệu.

Không nên dùng `depends_on` để sắp xếp mọi tài nguyên theo một chuỗi tùy ý. Phụ thuộc quá rộng làm giảm khả năng chạy song song, khiến kế hoạch bảo thủ hơn và có thể làm nhiều giá trị chỉ biết sau khi áp dụng. Hãy ưu tiên tham chiếu dữ liệu trực tiếp và chỉ thêm ràng buộc tường minh khi có lý do kỹ thuật cụ thể.

## 4. Công cụ thực thi song song như thế nào?

Một DAG có thể có nhiều nhánh độc lập. Bộ thực thi thường theo dõi số phụ thuộc chưa hoàn tất của mỗi nút. Khi tất cả phụ thuộc của một nút đã hoàn thành, nút đó trở thành **ready** và có thể được đưa vào hàng đợi thực thi.

Quy trình khái quát:

1. Phân tích cấu hình và trạng thái để xây dựng đồ thị.
2. Xác định các nút không còn phụ thuộc chưa hoàn tất.
3. Chạy các nút sẵn sàng, trong giới hạn tài nguyên và mức song song được cấu hình.
4. Khi một nút hoàn tất, cập nhật trạng thái phụ thuộc của các nút kế tiếp.
5. Tiếp tục cho đến khi mọi nút hoàn tất hoặc có lỗi làm dừng quy trình.

Ví dụ, sau khi mạng hoàn tất, subnet A và subnet B có thể chạy đồng thời. Khi subnet A hoàn tất, máy chủ A có thể bắt đầu dù nhánh subnet B vẫn đang chạy. Bộ thực thi không nhất thiết phải đợi toàn bộ các nhánh cùng cấp kết thúc nếu một nhánh riêng đã đủ điều kiện.

### Điều kiện để hai thao tác chạy song song

Hai thao tác có thể chạy song song khi:

- không có quan hệ phụ thuộc trực tiếp hoặc gián tiếp giữa chúng;
- chúng không cùng sửa một đối tượng bên ngoài theo cách xung đột;
- provider và API cho phép các yêu cầu đồng thời;
- môi trường thực thi còn đủ tài nguyên như CPU, bộ nhớ và kết nối;
- chính sách vận hành không yêu cầu tuần tự hóa chúng.

Không có cạnh phụ thuộc trong đồ thị chỉ có nghĩa công cụ không suy ra ràng buộc thứ tự. Người thiết kế vẫn cần xem xét các tương tác bên ngoài mà mã chưa mô tả, chẳng hạn hai thao tác cùng cập nhật một tệp dùng chung hoặc cùng thay đổi một hệ thống cấu hình.

## 5. Giới hạn mức song song

Số thao tác chạy cùng lúc thường bị giới hạn bởi công cụ, runner, provider và nền tảng đích. Với Terraform, tùy chọn CLI `-parallelism=n` đặt giới hạn số thao tác resource được thực thi đồng thời; giá trị mặc định phổ biến là `10`.

Ví dụ:

```shell
terraform apply -parallelism=5
```

Lệnh minh họa giới hạn tối đa năm thao tác đồng thời trong lượt apply. Giảm giới hạn có thể hữu ích khi API bị giới hạn tốc độ, provider không xử lý tốt nhiều yêu cầu cùng lúc hoặc runner có ít tài nguyên. Tăng giới hạn có thể rút ngắn thời gian khi có nhiều nhánh độc lập và nền tảng đủ khả năng xử lý.

Mức song song cao không bảo đảm triển khai nhanh hơn. Nó có thể làm tăng:

- số yêu cầu đồng thời đến API và nguy cơ gặp rate limit;
- mức sử dụng CPU, bộ nhớ, socket và băng thông trên runner;
- áp lực lên dịch vụ phụ trợ hoặc hệ thống dùng chung;
- số thao tác đang dở dang khi xảy ra lỗi.

Ngược lại, giới hạn quá thấp khiến các nhánh độc lập phải chờ dù không có phụ thuộc kỹ thuật. Chọn mức phù hợp bằng cách đo thời gian, quan sát lỗi API và xem xét giới hạn của nền tảng.

`-parallelism=1` có thể hữu ích để chẩn đoán lỗi liên quan đến chạy đồng thời hoặc tái hiện thứ tự thao tác. Đây không phải cách sửa lâu dài cho đồ thị sai, phụ thuộc bị thiếu hoặc xung đột dữ liệu.

## 6. Khi nào cần tuần tự hóa?

Một số công việc cần chạy theo thứ tự vì có ràng buộc dữ liệu, vận hành hoặc giới hạn của hệ thống ngoài.

| Tình huống | Vì sao cần thứ tự | Cách biểu diễn hoặc kiểm soát |
|---|---|---|
| Tạo mạng trước subnet | Subnet cần ID và cấu hình mạng | Tham chiếu ID mạng trong subnet |
| Tạo subnet trước máy chủ | Máy chủ cần subnet tồn tại | Tham chiếu ID subnet trong máy chủ |
| Cấp quyền trước khi khởi tạo dịch vụ | Dịch vụ cần quyền đã được gắn | Tham chiếu tài nguyên quyền hoặc dùng `depends_on` nếu không có thuộc tính liên kết phù hợp |
| Di chuyển dữ liệu trước khi chuyển lưu lượng | Ứng dụng mới cần dữ liệu đã đồng bộ | Tách các bước migration, xác minh và cutover trong workflow |
| Cập nhật schema trước khi triển khai phiên bản ứng dụng phụ thuộc | Phiên bản mới cần schema tương thích | Điều phối pipeline theo giai đoạn và điều kiện kiểm tra |
| API có giới hạn tốc độ hoặc thao tác độc quyền | Chạy đồng thời có thể bị từ chối hoặc xung đột | Giới hạn concurrency, chia lô hoặc dùng khóa ở hệ thống đích |
| Thay đổi hạ tầng trong cửa sổ bảo trì | Cần kiểm soát tác động và phối hợp vận hành | Dùng approval gate và lịch triển khai |

Không phải mọi ràng buộc đều nên mã hóa bằng `depends_on`. Khi cần kiểm thử sức khỏe, chờ dữ liệu đồng bộ hoặc chuyển lưu lượng giữa nhiều hệ thống, pipeline/workflow có thể là nơi phù hợp hơn để điều phối. Đồ thị của công cụ IaC nên mô tả phụ thuộc giữa tài nguyên mà nó quản lý; workflow cấp cao hơn mô tả các giai đoạn triển khai của hệ thống.

## 7. Thứ tự khi cập nhật và hủy tài nguyên

Phụ thuộc ảnh hưởng đến cả tạo, cập nhật và hủy tài nguyên. Nếu A phải tồn tại trước B, khi tạo thường cần tạo A trước B. Khi hủy, B thường phải được hủy trước A để không còn tài nguyên phụ thuộc vào A.

Ví dụ:

```mermaid
flowchart LR
    A[Mạng] --> B[Subnet] --> C[Máy chủ]
    C -. Khi hủy: trước .-> B
    B -. Khi hủy: trước .-> A
```

Trong Terraform, công cụ thường đảo thứ tự phụ thuộc khi phá hủy để xử lý đối tượng phụ thuộc trước đối tượng mà nó dựa vào. Tuy nhiên, các trường hợp thay thế tài nguyên có thể chịu ảnh hưởng của lifecycle meta-arguments như `create_before_destroy`. Khi bật tùy chọn này, công cụ cố gắng tạo bản thay thế trước rồi mới xóa bản cũ, nếu provider và ràng buộc tài nguyên cho phép.

Trước khi áp dụng một kế hoạch có thay thế hoặc xóa tài nguyên, hãy kiểm tra:

- tài nguyên nào sẽ bị destroy hoặc replace;
- có dịch vụ nào còn phụ thuộc vào tài nguyên đó không;
- có giới hạn tên duy nhất hoặc quota khiến tạo mới trước khi xóa cũ không thể thực hiện không;
- dữ liệu có cần sao lưu hoặc di chuyển trước khi hủy không;
- có cần bước chuyển lưu lượng, kiểm tra sức khỏe hoặc phê duyệt vận hành không.

## 8. Phụ thuộc giữa module và giữa các lượt triển khai

Một module có thể tạo nhiều tài nguyên nội bộ. Module khác có thể nhận output của module đó làm input. Khi output được tham chiếu trực tiếp, công cụ có thể suy ra luồng dữ liệu và quan hệ phụ thuộc giữa hai module.

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source    = "./modules/application"
  subnet_ids = module.network.subnet_ids
}
```

Module ứng dụng cần các subnet ID do module mạng cung cấp, nên quan hệ phụ thuộc được thể hiện qua input. Một số công cụ cho phép khai báo phụ thuộc tường minh ở cấp module, nhưng nên dùng khi module có quan hệ thứ tự không được biểu diễn bằng output/input.

Khi hai phần hạ tầng được quản lý bằng state hoặc workspace độc lập, tham chiếu giữa chúng không phải lúc nào cũng được biểu diễn trong cùng một DAG. Khi đó, pipeline cần điều phối các lượt triển khai: áp dụng nền tảng trước, công bố output cần thiết, sau đó mới chạy phần phụ thuộc. Cần xác định cách truyền output an toàn và cách xử lý khi state nguồn thay đổi.

Không nên tạo một phụ thuộc vòng giữa hai state, ví dụ state mạng chờ output ứng dụng trong khi state ứng dụng lại chờ output mạng. Hãy tách trách nhiệm, xác định lớp nền tảng và lớp ứng dụng, hoặc thiết kế giao diện dữ liệu một chiều.

## 9. Chu kỳ phụ thuộc và phụ thuộc bị thiếu

### Chu kỳ phụ thuộc

Chu kỳ xảy ra khi A cần B hoàn tất trước, B lại cần C, và C cuối cùng cần A. Không có thứ tự tuyến tính nào thỏa mãn tất cả các điều kiện đó.

```mermaid
flowchart LR
    A[Tài nguyên A] --> B[Tài nguyên B]
    B --> C[Tài nguyên C]
    C --> A
```

Khi công cụ báo cycle, không nên chỉ xóa một cạnh để làm plan chạy được. Hãy xác định vì sao các tài nguyên cần nhau và thiết kế lại ranh giới:

- tách một tài nguyên thành phần độc lập hơn;
- tạo tài nguyên nền trước rồi cập nhật phần phụ thuộc ở lượt sau nếu có lý do hợp lý;
- dùng ID hoặc output trung gian để biểu diễn luồng dữ liệu một chiều;
- tách hai state hoặc hai module có vòng đời khác nhau;
- loại bỏ `depends_on` dư thừa nếu nó không phản ánh ràng buộc thật.

### Phụ thuộc bị thiếu

Phụ thuộc bị thiếu xảy ra khi hệ thống thực tế cần một thao tác hoàn tất trước nhưng cấu hình không thể hiện điều đó. Ví dụ, một máy chủ cần policy đã được gắn nhưng cấu hình chỉ tạo role và máy chủ riêng rẽ, không có tham chiếu hay ràng buộc thứ tự. Hai thao tác có thể chạy song song; máy chủ khởi động trước khi quyền có hiệu lực và gặp lỗi.

Để xử lý:

1. Xác định tài nguyên hoặc thao tác nào thực sự cần chờ.
2. Ưu tiên tham chiếu thuộc tính nếu có quan hệ dữ liệu.
3. Nếu không có tham chiếu phù hợp, khai báo phụ thuộc tường minh ở phạm vi nhỏ nhất.
4. Nếu cần chờ điều kiện vận hành thay vì chỉ chờ API tạo tài nguyên trả về, dùng health check hoặc workflow readiness check.
5. Chạy plan và kiểm thử lại để xác nhận thứ tự, đồng thời kiểm tra không tạo chu kỳ mới.

## 10. Phụ thuộc không đồng nghĩa với sẵn sàng phục vụ

Một thao tác tạo tài nguyên hoàn tất không phải lúc nào cũng có nghĩa dịch vụ đã sẵn sàng. API có thể trả về thành công khi máy ảo đã được cấp phát, nhưng hệ điều hành vẫn đang khởi động; một binding có thể đã được tạo nhưng quyền chưa lan truyền đến mọi dịch vụ; cơ sở dữ liệu có thể đã tồn tại nhưng chưa hoàn tất khôi phục dữ liệu.

Đồ thị IaC thường điều khiển thứ tự các thao tác quản lý tài nguyên. Nó không tự động xác nhận mọi điều kiện sức khỏe hoặc tính sẵn sàng của ứng dụng. Khi cần chờ trạng thái thực tế:

- dùng health check hoặc readiness probe phù hợp;
- kiểm tra endpoint, kết nối, trạng thái dịch vụ hoặc điều kiện nghiệp vụ;
- cấu hình retry có giới hạn và backoff khi lỗi có tính tạm thời;
- đặt timeout và thông báo lỗi rõ ràng;
- chỉ chuyển sang bước tiếp theo sau khi điều kiện sẵn sàng đạt.

Tránh thêm lệnh `sleep` cố định như một cách duy nhất để xử lý eventual consistency. Thời gian chờ cố định có thể quá ngắn trong một lần chạy và lãng phí trong lần khác. Kiểm tra điều kiện thực tế có độ tin cậy cao hơn.

## 11. Quan sát và tối ưu thời gian thực thi

Thời gian triển khai không chỉ phụ thuộc số lượng tài nguyên mà còn phụ thuộc chiều dài đường găng (critical path), thời gian phản hồi API và giới hạn song song.

**Đường găng** là chuỗi phụ thuộc có tổng thời gian thực thi dài nhất. Dù có nhiều tài nguyên độc lập, một nhánh tuần tự dài vẫn có thể quyết định thời điểm toàn bộ triển khai hoàn tất. Tăng parallelism không rút ngắn được phần công việc bắt buộc tuần tự trên đường găng.

Để tối ưu:

1. Xem log hoặc đồ thị thực thi để tìm các nút chờ lâu và các nhánh có thể chạy độc lập.
2. Loại bỏ phụ thuộc tường minh không cần thiết.
3. Chia module theo ranh giới có ý nghĩa nhưng tránh tạo quá nhiều tầng state và workflow.
4. Kiểm tra API rate limit, quota và độ trễ của provider.
5. Chọn mức parallelism phù hợp với năng lực runner và nền tảng đích.
6. Dùng readiness check ở đúng nơi cần chờ dịch vụ thay vì tuần tự hóa toàn bộ tài nguyên.
7. Ghi nhận thời gian từng giai đoạn để so sánh sau mỗi thay đổi.

## 12. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Điền cứng ID thay vì tham chiếu tài nguyên | Công cụ không suy ra được phụ thuộc dữ liệu | Tham chiếu thuộc tính output của tài nguyên nguồn |
| Thiếu phụ thuộc cho quan hệ vận hành | Hai thao tác chạy đồng thời dù một thao tác cần chờ | Dùng tham chiếu hoặc `depends_on` ở phạm vi nhỏ |
| Dùng `depends_on` cho mọi tài nguyên | Đồ thị bị tuần tự hóa quá mức, plan có thể kém chính xác | Chỉ khai báo ràng buộc có căn cứ; ưu tiên implicit dependency |
| Tăng parallelism để sửa lỗi thứ tự | Lỗi race condition hoặc phụ thuộc thiếu vẫn còn | Sửa đồ thị và ràng buộc trước khi điều chỉnh concurrency |
| Giảm parallelism xuống 1 như giải pháp lâu dài | Triển khai chậm và che khuất nguyên nhân thực | Chỉ dùng để chẩn đoán; sau đó sửa dependency hoặc xử lý xung đột |
| Coi tạo tài nguyên thành công là dịch vụ đã sẵn sàng | Bước sau có thể chạy trước khi dịch vụ hoạt động | Thêm health/readiness check và retry có giới hạn |
| Bỏ qua chu kỳ phụ thuộc bằng cách xóa tùy tiện một cạnh | Có thể tạo thứ tự sai hoặc lỗi khó tái hiện | Thiết kế lại luồng dữ liệu và ranh giới tài nguyên |
| Cho phép nhiều lượt apply cùng state | Có thể xung đột cập nhật hoặc tranh chấp state | Dùng state locking và giới hạn concurrency theo workspace |

## 13. Quy trình thực hành đề xuất

Khi thiết kế hoặc rà soát một cấu hình IaC, hãy thực hiện:

1. Liệt kê tài nguyên và thao tác cần thực hiện.
2. Xác định dữ liệu đầu vào/đầu ra giữa chúng và tạo tham chiếu trực tiếp.
3. Ghi nhận các ràng buộc thứ tự không thể hiện qua dữ liệu.
4. Kiểm tra đồ thị có chu kỳ hoặc phụ thuộc bị thiếu không.
5. Xác định các nhánh độc lập có thể chạy song song.
6. Đánh giá giới hạn API, quota, runner và chọn parallelism phù hợp.
7. Phân biệt thao tác tạo tài nguyên với điều kiện dịch vụ thực sự sẵn sàng.
8. Rà soát thứ tự tạo, cập nhật, thay thế và hủy trong plan.
9. Áp dụng theo quy trình phê duyệt, sau đó kiểm tra state và trạng thái thực tế.

## 14. Tự kiểm tra

Với một hệ thống gồm mạng, subnet, máy chủ, quyền truy cập và bộ cân bằng tải, hãy trả lời:

- Những tài nguyên nào có phụ thuộc ngầm thông qua tham chiếu thuộc tính?
- Có quan hệ thứ tự nào không được biểu diễn bằng dữ liệu và cần `depends_on` không?
- Sau khi mạng được tạo, những thao tác nào có thể chạy song song?
- Khi nào nên giới hạn parallelism? Làm sao phân biệt rate limit với phụ thuộc bị thiếu?
- Có thao tác nào cần đợi dịch vụ sẵn sàng thay vì chỉ đợi tài nguyên được tạo?
- Nếu hủy hệ thống, thứ tự phụ thuộc sẽ đảo như thế nào và dữ liệu nào cần bảo vệ?
- Nếu xuất hiện cycle, cần thay đổi ranh giới tài nguyên hoặc luồng dữ liệu ra sao?

Khi mô tả đúng các phụ thuộc và chọn giới hạn thực thi phù hợp, công cụ IaC có thể chạy song song những thao tác độc lập, giữ thứ tự cho các thao tác có ràng buộc và tạo ra quá trình triển khai dễ dự đoán hơn.
