# Đặt tên, label và tra cứu container theo bộ lọc

Khi một host chạy nhiều container, việc nhớ container nào phục vụ API, container nào thuộc môi trường staging hoặc container nào cần dừng sẽ nhanh chóng trở nên khó khăn nếu chỉ dựa vào ID. Docker cung cấp ba cách nhận diện và phân loại thường dùng: **container name** để gọi một container dễ đọc, **label** để gắn metadata dạng key-value và **filter** để tìm các container phù hợp với điều kiện.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học thực hành chạy và quản lý vòng đời container cùng các thành phần image, runtime, network, storage và tài nguyên. Đặt tên nhất quán, gắn label có cấu trúc và dùng bộ lọc giúp vận hành container có thể dự đoán được, đặc biệt khi viết script, kiểm tra môi trường và xử lý nhiều workload trên cùng Engine.

## 1. Ba cách nhận diện container

Mỗi container có một ID duy nhất do Docker tạo. Người vận hành có thể gán thêm tên và label khi tạo container.

| Cách nhận diện | Ví dụ | Mục đích | Có thể thay đổi sau khi tạo? |
|---|---|---|---|
| Container ID | `a1b2c3d4...` | Định danh duy nhất của đối tượng container | Không; container mới có ID mới |
| Container name | `payments-api` | Tên dễ đọc để gọi container trong lệnh Docker | Có, bằng `docker rename` |
| Label | `com.example.team=payments` | Metadata để phân loại, tìm kiếm và tự động hóa | Không sửa trực tiếp trên container đã tạo; cần tạo lại với label mới |

Có thể hình dung quan hệ như sau:

```mermaid
flowchart TD
    C[Container object]
    C --> ID[ID do Docker cấp]
    C --> N[Name do người vận hành đặt]
    C --> L[Labels: key-value metadata]
    ID --> Q1[Tra cứu chính xác đối tượng]
    N --> Q2[Gọi lệnh dễ đọc]
    L --> Q3[Phân loại và lọc theo thuộc tính]
```

ID phù hợp khi cần định danh chính xác. Name phù hợp với thao tác hằng ngày. Label phù hợp khi cần tìm theo nhóm, môi trường, dịch vụ, chủ sở hữu hoặc mục đích triển khai.

## 2. Đặt tên container khi tạo

Sử dụng tùy chọn `--name` với `docker run` hoặc `docker create`:

```bash
docker run -d --name payments-api nginx:alpine
```

Docker tạo container từ image `nginx:alpine`, đặt tên là `payments-api` và khởi động container ở chế độ detached. Có thể dùng tên này trong các lệnh tiếp theo:

```bash
docker logs payments-api
docker inspect payments-api
docker stop payments-api
docker start payments-api
```

Nếu không chỉ định `--name`, Docker tự sinh tên ngẫu nhiên. Tên tự sinh vẫn có thể dùng để gọi lệnh, nhưng khó nhớ và không thể hiện vai trò của workload.

### 2.1. Quy tắc và phạm vi duy nhất của tên

Tên container phải duy nhất trong phạm vi Docker Engine. Hai container còn tồn tại, kể cả container đã dừng, không thể cùng sử dụng một tên. Nếu tên đã được dùng, lệnh tạo container mới với tên đó sẽ thất bại.

Tên là thuộc tính của container, không phải tên image. Ví dụ:

```bash
docker run -d --name payments-api nginx:1.27-alpine
```

Trong lệnh trên, `payments-api` là tên container; `nginx:1.27-alpine` là tham chiếu image gồm repository và tag. Nhiều container có thể được tạo từ cùng một image, nhưng mỗi container phải có tên riêng.

Một quy ước tên dễ quản lý thường thể hiện dịch vụ và vai trò, ví dụ:

- `payments-api`
- `payments-worker`
- `orders-db`
- `catalog-cache`

Trong môi trường có nhiều bản sao, có thể thêm môi trường hoặc chỉ số instance như `staging-payments-api-1`. Hãy chọn quy ước ngắn, dễ đọc và nhất quán với cách nhóm vận hành tìm workload.

### 2.2. Đổi tên container đã tồn tại

Lệnh `docker rename` đổi tên một container:

```bash
docker rename payments-api payments-api-v2
```

Container có thể đang chạy hoặc đã dừng. Việc đổi tên không tạo container mới, không thay đổi ID, image, writable layer hay cấu hình tiến trình. Các lệnh sau có thể dùng tên mới:

```bash
docker inspect payments-api-v2
docker logs payments-api-v2
```

Tên cũ được giải phóng sau khi đổi tên thành công. Nếu tên mới đã được một container khác sử dụng, thao tác đổi tên sẽ thất bại.

## 3. Gắn label cho container

Label là cặp key-value dạng chuỗi được gắn vào đối tượng Docker. Với container, dùng một hoặc nhiều tùy chọn `--label` khi tạo:

```bash
docker run -d \
  --name payments-api-labeled \
  --label com.example.team=payments \
  --label com.example.environment=production \
  --label com.example.component=api \
  nginx:alpine
```

Trong ví dụ này, container mang ba label:

| Key | Value | Ý nghĩa |
|---|---|---|
| `com.example.team` | `payments` | Nhóm sở hữu workload |
| `com.example.environment` | `production` | Môi trường triển khai |
| `com.example.component` | `api` | Vai trò của container |

Label không làm thay đổi cách tiến trình chạy. Chúng cung cấp metadata để con người, script và công cụ quản lý có thể phân loại đối tượng.

### 3.1. Thiết kế key label

Nên thống nhất schema label trong một nhóm hoặc tổ chức. Dùng tiền tố có namespace, thường theo dạng reverse DNS, để tránh trùng với label của công cụ khác. Ví dụ:

```text
com.example.team
com.example.environment
com.example.service
com.example.component
com.example.owner
com.example.release
```

Một số nguyên tắc thực tế:

- Dùng key ổn định và có ý nghĩa rõ ràng.
- Dùng một tập giá trị chuẩn như `development`, `staging`, `production` thay vì nhiều biến thể viết hoa/thường.
- Không nhét thông tin bí mật như mật khẩu, token hoặc private key vào label.
- Không dùng label làm cơ chế phân quyền hoặc ranh giới bảo mật; label là metadata có thể được người có quyền quản trị Docker đọc và thay đổi khi tạo đối tượng.
- Tránh tạo quá nhiều key gần nghĩa khiến bộ lọc và báo cáo khó thống nhất.

### 3.2. Dùng label file

Khi cần gắn nhiều label, có thể đặt chúng trong file rồi dùng `--label-file`:

```text
com.example.team=payments
com.example.environment=staging
com.example.component=worker
```

Giả sử nội dung được lưu trong `container.labels`, tạo container bằng:

```bash
docker run -d \
  --name payments-worker \
  --label-file container.labels \
  alpine sleep 1d
```

File label giúp tái sử dụng metadata giữa các lệnh và giảm độ dài câu lệnh. Hãy quản lý file này cùng cấu hình triển khai, đồng thời tránh đưa dữ liệu nhạy cảm vào đó.

### 3.3. Xem label của container

`docker inspect` hiển thị label trong cấu hình container:

```bash
docker inspect payments-api-labeled
```

Lấy riêng toàn bộ map label:

```bash
docker inspect --format '{{json .Config.Labels}}' payments-api-labeled
```

Lấy một giá trị cụ thể:

```bash
docker inspect --format '{{index .Config.Labels "com.example.environment"}}' payments-api-labeled
```

Nếu key không tồn tại, kết quả có thể hiển thị giá trị rỗng hoặc thông tin không có tùy template và phiên bản CLI. Có thể kiểm tra toàn bộ map label để xác nhận key đã được gắn.

Label của container được xác định khi tạo đối tượng. Docker không cung cấp thao tác `docker update` để sửa map label của một container đã tồn tại. Muốn thay đổi label, cần tạo container mới với bộ label mong muốn, thường thông qua quy trình triển khai hoặc thay thế container có kiểm soát.

## 4. Liệt kê container với `docker ps`

Lệnh `docker ps` liệt kê container đang chạy:

```bash
docker ps
```

Để xem cả container đã dừng:

```bash
docker ps -a
```

Đây là điểm cần nhớ khi tra cứu: nếu container không xuất hiện trong `docker ps`, nó có thể đang ở trạng thái `exited`, `created` hoặc trạng thái khác không phải running. Dùng `-a` để mở rộng danh sách.

Một số tùy chọn hữu ích:

| Tùy chọn | Tác dụng |
|---|---|
| `-a`, `--all` | Hiển thị tất cả container, gồm cả container đã dừng |
| `-q`, `--quiet` | Chỉ in container ID |
| `--no-trunc` | Không rút gọn ID và một số trường đầu ra |
| `--latest` | Chỉ hiển thị container được tạo gần nhất |
| `-n`, `--last` | Hiển thị số container được tạo gần đây theo giới hạn chỉ định |
| `--format` | Tùy chỉnh các cột đầu ra bằng Go template |

Ví dụ chỉ xem ID và tên:

```bash
docker ps -a --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}'
```

Hoặc chỉ lấy ID để truyền cho script:

```bash
docker ps -q --filter status=running
```

## 5. Tra cứu container bằng `--filter`

`docker ps` hỗ trợ bộ lọc để thu hẹp danh sách theo ID, tên, trạng thái, label, image, network, volume và các thuộc tính khác. Cú pháp tổng quát:

```bash
docker ps [OPTIONS] --filter KEY=VALUE
```

Có thể dùng nhiều tùy chọn `--filter` trong cùng một lệnh. Một số filter thường dùng:

| Filter | Ví dụ | Ý nghĩa |
|---|---|---|
| `id` | `--filter id=a1b2` | Khớp ID container |
| `name` | `--filter name=payments` | Khớp toàn bộ hoặc một phần tên container |
| `label` | `--filter label=com.example.team=payments` | Khớp label có key và value tương ứng |
| `status` | `--filter status=running` | Khớp trạng thái vòng đời |
| `exited` | `--filter exited=1` | Khớp exit code của container đã kết thúc |
| `ancestor` | `--filter ancestor=nginx:alpine` | Khớp container dùng image được chỉ định hoặc image con phù hợp |
| `network` | `--filter network=backend` | Khớp container được kết nối với network |
| `volume` | `--filter volume=app-data` | Khớp container sử dụng volume hoặc mount đích tương ứng |
| `publish` | `--filter publish=8080` | Khớp container công bố cổng được chỉ định |
| `health` | `--filter health=healthy` | Khớp trạng thái health check |
| `before` | `--filter before=payments-api` | Container được tạo trước container tham chiếu |
| `since` | `--filter since=payments-api` | Container được tạo sau container tham chiếu |

Danh sách filter được hỗ trợ có thể khác theo phiên bản Docker và nền tảng. Một số filter như `is-task` hoặc `isolation` chỉ hữu ích trong môi trường cụ thể. Dùng `docker ps --help` trên Engine/CLI đang vận hành để xem danh sách và cú pháp hiện hành.

### 5.1. Lọc theo tên

Tìm container có tên chứa `payments`:

```bash
docker ps -a --filter name=payments
```

Filter `name` hỗ trợ khớp một phần tên, nên có thể trả về nhiều container như `payments-api`, `payments-worker` hoặc `staging-payments-api`. Nếu cần phân biệt chính xác workload, hãy kết hợp với label hoặc kiểm tra ID và tên đầy đủ trong kết quả.

### 5.2. Lọc theo label

Tìm tất cả container thuộc nhóm payments:

```bash
docker ps -a --filter label=com.example.team=payments
```

Tìm container có label `com.example.environment` với giá trị `production`:

```bash
docker ps -a --filter label=com.example.environment=production
```

Chỉ cần kiểm tra key có tồn tại, không cần quan tâm value:

```bash
docker ps -a --filter label=com.example.team
```

Lọc theo label thường ổn định hơn tìm một đoạn tên khi hệ thống có nhiều instance hoặc tên container được sinh tự động. Điều kiện là các container phải được gắn label theo một schema thống nhất ngay từ lúc tạo.

### 5.3. Lọc theo trạng thái

Các trạng thái container thường gặp trong filter `status` gồm:

| Trạng thái | Ý nghĩa |
|---|---|
| `created` | Đã tạo nhưng chưa khởi động thành công |
| `restarting` | Đang trong quá trình khởi động lại |
| `running` | Đang chạy |
| `removing` | Đang được xóa |
| `paused` | Tiến trình container đang bị tạm dừng |
| `exited` | Tiến trình chính đã kết thúc |
| `dead` | Trạng thái lỗi nghiêm trọng trong vòng đời container |

Ví dụ tìm container đã dừng:

```bash
docker ps -a --filter status=exited
```

Tìm container đang chạy:

```bash
docker ps --filter status=running
```

Filter `exited` cho phép lọc theo exit code:

```bash
docker ps -a --filter exited=0
docker ps -a --filter exited=137
```

Exit code `137` thường liên quan đến việc tiến trình nhận `SIGKILL`, nhưng cần xem trạng thái, sự kiện và log để xác định nguyên nhân cụ thể; chỉ riêng mã thoát không chứng minh container bị OOM kill.

### 5.4. Kết hợp nhiều điều kiện

Ví dụ tìm container đang chạy thuộc team payments trong production:

```bash
docker ps -a \
  --filter status=running \
  --filter label=com.example.team=payments \
  --filter label=com.example.environment=production
```

Các filter có key khác nhau được kết hợp theo quan hệ AND: container phải thỏa mãn tất cả điều kiện. Khi truyền nhiều giá trị cho cùng một key filter, các giá trị đó được xem như những lựa chọn thay thế (OR) cho key đó. Ví dụ:

```bash
docker ps -a \
  --filter status=running \
  --filter status=paused
```

Lệnh trên tìm container có trạng thái running hoặc paused. Nếu muốn tìm container thỏa mãn nhiều nhóm điều kiện phức tạp hơn, có thể lấy danh sách bằng `docker ps --format` rồi xử lý bằng script hoặc công cụ truy vấn phù hợp.

## 6. Kết hợp name, label và filter trong quy trình thực tế

Giả sử một nhóm vận hành triển khai API và worker cho dịch vụ payments. Có thể dùng tên để nhận diện instance, label để phân loại workload và filter để truy vấn theo môi trường.

Tạo API:

```bash
docker run -d \
  --name production-payments-api-1 \
  --label com.example.team=payments \
  --label com.example.environment=production \
  --label com.example.component=api \
  nginx:alpine
```

Tạo worker:

```bash
docker run -d \
  --name production-payments-worker-1 \
  --label com.example.team=payments \
  --label com.example.environment=production \
  --label com.example.component=worker \
  alpine sleep 1d
```

Liệt kê toàn bộ container thuộc dịch vụ payments:

```bash
docker ps -a --filter label=com.example.team=payments
```

Chỉ tìm API production:

```bash
docker ps -a \
  --filter label=com.example.team=payments \
  --filter label=com.example.environment=production \
  --filter label=com.example.component=api
```

In bảng ID, tên, trạng thái và label:

```bash
docker ps -a \
  --filter label=com.example.team=payments \
  --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}\t{{.Labels}}'
```

Nếu cần đổi tên API:

```bash
docker rename production-payments-api-1 production-payments-api-blue
```

Các label vẫn gắn với container sau khi đổi tên vì thao tác rename chỉ đổi tên đối tượng.

## 7. Tra cứu sâu hơn sau khi tìm được container

`docker ps` giúp tìm đối tượng. Sau khi có tên hoặc ID, dùng các lệnh chuyên biệt để xem thông tin sâu hơn:

| Mục tiêu | Lệnh |
|---|---|
| Xem toàn bộ cấu hình, label, mount và trạng thái | `docker inspect CONTAINER` |
| Xem riêng label | `docker inspect --format '{{json .Config.Labels}}' CONTAINER` |
| Xem log | `docker logs CONTAINER` |
| Theo dõi log liên tục | `docker logs -f CONTAINER` |
| Xem tiến trình | `docker top CONTAINER` |
| Xem mức sử dụng tài nguyên | `docker stats CONTAINER` |
| Xem cổng được publish | `docker port CONTAINER` |
| Xem sự kiện Docker | `docker events` |

Ví dụ tra cứu một container theo label rồi kiểm tra trạng thái và cấu hình:

```bash
docker ps -a --filter label=com.example.team=payments
docker inspect production-payments-api-1
docker logs --tail 100 production-payments-api-1
```

Nếu script cần xử lý nhiều container, lấy ID thay vì tên hiển thị đã rút gọn:

```bash
docker ps -aq --filter label=com.example.environment=production
```

Sau đó có thể truyền ID cho các lệnh tiếp theo. Hãy kiểm tra số lượng kết quả trước khi chạy thao tác thay đổi hoặc xóa trên hàng loạt container.

## 8. Ví dụ tự động hóa an toàn

Một nhu cầu phổ biến là tìm container đã dừng thuộc một dịch vụ để điều tra:

```bash
docker ps -a \
  --filter status=exited \
  --filter label=com.example.team=payments \
  --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}'
```

Nếu muốn chỉ lấy container có label môi trường staging:

```bash
docker ps -aq \
  --filter label=com.example.environment=staging
```

Kết quả truy vấn nên được xem lại trước khi dùng cho lệnh `docker rm`, `docker stop` hoặc thao tác hàng loạt khác. Bộ lọc sai hoặc label không nhất quán có thể làm chọn nhầm workload.

Khi viết script, ưu tiên ID từ `docker ps -q` hoặc `docker ps -aq` để tránh lỗi do tên có thể đổi. Đồng thời xử lý trường hợp không có kết quả, daemon không kết nối được hoặc một container đã bị xóa giữa thời điểm truy vấn và thời điểm thao tác.

## 9. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Tạo container báo tên đã được sử dụng | Một container khác, kể cả container đã dừng, đang giữ tên đó | `docker ps -a --filter name=payments-api`; đổi tên hoặc xóa đúng container cũ nếu không còn cần |
| `docker ps` không tìm thấy container | Container đã dừng hoặc context trỏ đến Engine khác | Dùng `docker ps -a`, kiểm tra `docker context show` |
| Filter `name` trả về nhiều kết quả | Filter tên khớp một phần | Kết hợp label, xem tên đầy đủ và ID |
| Filter `label` không trả kết quả | Label chưa được gắn, key/value sai hoặc container được tạo trước khi schema label được áp dụng | Dùng `docker inspect` xem `.Config.Labels` |
| Đổi label bằng `docker update` không được | Docker không hỗ trợ cập nhật label của container đã tạo bằng lệnh này | Tạo container mới với label đúng qua quy trình triển khai |
| `docker ps` hiển thị ID rút gọn | Đầu ra mặc định rút gọn một số trường | Dùng `--no-trunc` hoặc `-q` khi cần ID đầy đủ |
| Script thao tác nhầm container | Dựa vào tên gần giống hoặc kết quả filter quá rộng | Kiểm tra ID, label và số lượng kết quả trước thao tác |

Khi kết quả lọc không như mong đợi, hãy kiểm tra context, phạm vi `-a`, label thực tế và cú pháp filter. `docker inspect` là nguồn kiểm tra trực tiếp cấu hình của một container cụ thể.

## 10. Quy ước vận hành nên áp dụng

- Đặt tên container theo dịch vụ và vai trò; thêm môi trường hoặc chỉ số instance khi cần.
- Gắn label ngay từ lúc tạo container, sử dụng schema key-value thống nhất giữa các nhóm.
- Dùng label để phân loại workload; dùng name để gọi container dễ đọc; dùng ID khi cần tham chiếu đối tượng chính xác.
- Dùng `docker ps -a` khi cần tra cứu cả container đã dừng.
- Kết hợp các filter có key khác nhau để thu hẹp kết quả; kiểm tra số lượng và danh tính trước thao tác hàng loạt.
- Dùng `docker inspect` để xác minh label và cấu hình thực tế.
- Không lưu bí mật trong label và không xem label như cơ chế phân quyền.
- Trong script, xử lý trường hợp không có kết quả, context sai hoặc container biến mất giữa các bước.

## 11. Ghi nhớ

- `--name` đặt tên container ngay khi tạo; `docker rename` đổi tên container hiện có mà không tạo đối tượng mới.
- Container name phải duy nhất trên cùng Docker Engine; container đã dừng vẫn giữ tên cho đến khi đổi tên hoặc xóa.
- Label là metadata dạng key-value, phù hợp để phân loại theo team, environment, service hoặc component.
- Xem label bằng `docker inspect`; filter label bằng `docker ps --filter label=key` hoặc `label=key=value`.
- `docker ps` chỉ liệt kê container đang chạy; thêm `-a` để xem mọi trạng thái.
- Filter `name` khớp một phần tên; filter `status`, `exited`, `network`, `volume` và các filter khác hỗ trợ tra cứu theo thuộc tính.
- Các filter có key khác nhau kết hợp theo AND; nhiều giá trị của cùng key là các lựa chọn OR.
- ID thích hợp cho script cần tham chiếu chính xác; name và label giúp con người phân loại và vận hành.

Khi đặt tên rõ ràng, gắn label nhất quán và kết hợp bộ lọc đúng cách, người vận hành có thể tìm đúng container giữa nhiều workload, kiểm tra trạng thái nhanh hơn và xây dựng các thao tác quản trị có thể lặp lại.
