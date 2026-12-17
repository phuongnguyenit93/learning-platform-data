# Kết nối ứng dụng với cơ sở dữ liệu, cache và worker trong môi trường nhiều dịch vụ

> **Trọng tâm bài học:** thiết kế hợp đồng phụ thuộc giữa API Python, DB, cache, broker và worker để xác định đúng điều kiện tiếp nhận công việc. **Nguyên tắc cốt lõi:** chỉ công bố mức thành công đã có bằng chứng, giới hạn tài nguyên và giữ khả năng đối soát khi kết quả chưa rõ.

## Mục tiêu học tập

- Vẽ được ranh giới giữa API, cơ sở dữ liệu, cache, broker và worker.
- Phân biệt tìm thấy dịch vụ, tiến trình đang chạy, readiness và tương thích dữ liệu.
- Viết hợp đồng phụ thuộc có thời hạn chờ, điều kiện lỗi và chủ sở hữu rõ ràng.
- Lý giải vì sao cache hỏng không nhất thiết làm hỏng chức năng chính, còn mất dữ liệu gốc thì không thể giả vờ thành công.
- Phân tích việc giao tác vụ, xử lý trùng và mất kết nối bằng hồ sơ mô phỏng ngoại tuyến.

## Bài toán: một ứng dụng Python không chỉ có một tiến trình

Một ứng dụng Python có thể nhận yêu cầu qua máy chủ WSGI hoặc ASGI, lưu dữ liệu vào cơ sở dữ liệu, dùng cache để giảm số lần đọc và giao việc dài cho worker nền. Container hóa giúp tách các vai trò đó, nhưng không tự giải quyết việc tìm đúng dịch vụ, chờ dịch vụ sẵn sàng hay giữ dữ liệu đúng khi một thành phần tạm thời mất khả dụng.

Trong phạm vi **PYTHON_APPLICATION_DEVELOPMENT**, bài này nối việc đóng gói ứng dụng với thiết kế hợp đồng giữa các dịch vụ: ai phụ thuộc ai, kết quả nào được coi là thành công, có thể suy giảm chức năng đến đâu và khi nào phải dừng an toàn. Những nguyên tắc này áp dụng cho cả công cụ Python tạo tác vụ và ứng dụng web nhận tác vụ; không phụ thuộc riêng vào một web framework.

**Giới hạn thực hành:** mọi tên vai trò, sơ đồ, con số và bản ghi trong bài đều là dữ liệu tổng hợp do nhóm sở hữu cho bài tập. Đây không phải bản sao hệ thống vận hành. Không có địa chỉ dịch vụ thực, giá trị bí mật hay cấu hình công bố cổng. Bài tập chỉ đọc, đối chiếu và sửa hồ sơ thiết kế trên giấy; không khởi động container, kết nối dịch vụ, dò tìm mạng hay thực thi tác vụ.

## Mô hình xuyên suốt: tạo báo cáo danh mục nội bộ

Nhóm đang thiết kế ứng dụng học tập có hai chức năng:

1. Đọc danh mục mẫu. Cơ sở dữ liệu là nguồn chuẩn; cache chỉ tăng tốc. Trong hợp đồng mặc định của bài, chức năng đọc được nhận yêu cầu mới khi phụ thuộc cơ sở dữ liệu đã được xác nhận sẵn sàng.
2. Nhận yêu cầu tạo báo cáo. Yêu cầu phải được lưu bền vững trước khi báo đã tiếp nhận. Việc tính toán báo cáo có thể hoàn tất sau; người dùng không phải giữ yêu cầu web mở để chờ.

Để xem rõ cửa sổ mất việc giữa cơ sở dữ liệu và hàng đợi, mô hình có thêm một **relay**: vai trò chuyển bản ghi tác vụ đã cam kết sang broker. Relay có thể dùng chung bộ mã nguồn với ứng dụng nhưng có trách nhiệm riêng.

```mermaid
flowchart LR
    A[API Python] -->|dữ liệu danh mục và trạng thái job| D[(DB nguồn chuẩn)]
    A -->|bản sao tăng tốc| C[(Cache)]
    A -->|job và outbox cùng giao dịch| D
    R[Relay] -->|đọc outbox đã cam kết| D
    R -->|thông điệp tác vụ| B[Broker]
    B -->|giao thông điệp| W[Worker nền]
    W -->|đọc dữ liệu và ghi kết quả| D
```

Mũi tên biểu thị luồng nghiệp vụ được thiết kế, không phải bằng chứng rằng có kết nối thật và cũng không phải một bộ luật kiểm soát truy cập đã được cài đặt.

| Vai trò | Trách nhiệm trong ví dụ | Không chịu trách nhiệm |
| --- | --- | --- |
| `api` | Kiểm tra đầu vào; đọc danh mục; ghi job và outbox; trả trạng thái tiếp nhận | Không tính báo cáo dài trong vòng đời yêu cầu |
| `db` | Giữ danh mục, job, outbox và dấu vết xử lý trùng | Không thay broker phân phối công việc |
| `cache` | Giữ bản sao có thời hạn của dữ liệu đọc | Không quyết định job đã tồn tại hay đã hoàn tất |
| `broker` | Giữ và chuyển thông điệp theo hợp đồng hàng đợi đã chọn | Không xác nhận báo cáo đã được ghi thành công vào DB |
| `worker` | Xử lý tác vụ tương thích; ghi kết quả và trạng thái | Không được coi mỗi lần nhận thông điệp là một công việc mới |
| `relay` | Chuyển các ý định giao việc đã được lưu trong outbox | Không biến thao tác ghi DB và gửi broker thành một giao dịch chung |

Worker nền khác với **tiến trình worker của máy chủ web**. Tiến trình WSGI/ASGI xử lý yêu cầu web; worker nền nhận công việc ngoài vòng đời yêu cầu. Khi tính tài nguyên, cả hai loại đều có thể tạo kết nối DB, nhưng không được gộp tên gọi rồi bỏ sót một bên.

Container khác nhau cũng không có nghĩa là phải tách thành nhiều sản phẩm microservice. API, relay và worker có thể thuộc cùng một ứng dụng, cùng một lịch phát hành và cùng bộ mô hình dữ liệu; việc tách vai trò trước hết phục vụ vòng đời và tài nguyên.

## Ranh giới kết nối: tên dịch vụ chỉ trả lời một phần câu hỏi

### Tên logic thay cho vị trí nhất thời

Trong mạng mặc định của Docker Compose, các container dịch vụ cùng tham gia mạng và có thể được tìm bằng tên dịch vụ. Khi container được tạo lại, địa chỉ IP có thể thay đổi trong khi tên dịch vụ vẫn giữ nguyên. Vì vậy, hợp đồng kết nối dùng tên vai trò ổn định thay vì ghi cứng IP của một lần chạy. Kết nối đã mở trước đó không nhờ tên ổn định mà tự trở thành kết nối mới. [Docker: Networking in Compose](https://docs.docker.com/compose/how-tos/networking/).

Trong bài tập, `db` chỉ là nhãn logic trong hồ sơ, không phải hostname để người học thử truy cập. Phân biệt ba trường:

| Trường trong hồ sơ thiết kế | Ý nghĩa | Ví dụ tổng hợp |
| --- | --- | --- |
| Vai trò đích | Cần nói chuyện với loại thành phần nào | `db` |
| Phạm vi khám phá | Hai vai trò có thuộc miền kết nối được thiết kế không | `data-plane` |
| Danh tính phiên bản hợp đồng | Hai đầu có hiểu cùng dữ liệu và quy tắc không | `catalog-v1` |

Biết tên dịch vụ không chứng minh được quyền truy cập; cùng mạng cũng không chứng minh tương thích giao thức, quyền dữ liệu hay readiness. Tương tự, nhãn chỉ chính tiến trình hoặc container hiện tại không đại diện cho container DB riêng. Trong hồ sơ, trường đích phải chỉ đúng vai trò, không chỉ đúng một chuỗi ký tự có vẻ quen thuộc.

### Thiết kế miền kết nối tối thiểu

Bảng sau là **ý định phân vùng**, không phải manifest triển khai:

| Miền logic | Thành viên được dự kiến | Mục đích |
| --- | --- | --- |
| `data-plane` | `api`, `db`, `relay`, `worker` | Dữ liệu bền vững và trạng thái tác vụ |
| `cache-plane` | `api`, `cache` | Đọc và cập nhật bản sao tăng tốc |
| `queue-plane` | `relay`, `broker`, `worker` | Chuyển giao tác vụ |

Không thêm `worker` vào miền cache khi hợp đồng không cần cache. Không công bố dịch vụ dữ liệu ra ngoài chỉ để ứng dụng nội bộ có thể gọi nó. Tuy nhiên, danh sách cùng miền chưa đủ cưỡng chế từng mũi tên hay từng quyền đọc/ghi. Thiết kế còn cần danh tính dịch vụ và quyền tối thiểu ở tầng thích hợp; bài này chỉ ghi yêu cầu đó, không thao tác tài khoản hay cơ chế truy cập.

Một thay đổi tên vai trò hoặc thành viên miền là thay đổi hợp đồng triển khai. Cần đánh giá đồng thời hồ sơ của bên gọi và bên được gọi, thay vì sửa riêng một container rồi mong phần còn lại tự thích nghi.

## Hợp đồng phụ thuộc phải mô tả được cả thành công lẫn thất bại

Với mỗi cạnh trong sơ đồ, ghi ít nhất:

- **Chủ sở hữu:** nhóm nào chịu trách nhiệm về bên gọi và bên cung cấp.
- **Vai trò và dữ liệu:** loại thao tác, phiên bản schema và dữ liệu tối thiểu được phép truyền.
- **Điều kiện sẵn sàng:** điều gì phải đúng trước khi nhận công việc mới.
- **Giới hạn:** thời hạn chờ, mức đồng thời, kích thước đầu vào và tuổi tối đa của công việc.
- **Ý nghĩa thành công:** đã lưu DB, đã được broker nhận hay đã xử lý xong.
- **Phân loại lỗi:** lỗi tạm thời, lỗi hợp đồng hoặc kết quả chưa biết chắc.
- **Phản ứng:** bỏ qua thành phần tùy chọn, từ chối, chờ có giới hạn hay đối soát.

### Ma trận phụ thuộc theo năng lực

Không gắn một nhãn “bắt buộc” duy nhất cho toàn bộ ứng dụng. Cùng một broker có thể chưa cần tại lúc API lưu yêu cầu vào outbox, nhưng lại bắt buộc đối với relay.

| Năng lực | Điều kiện để nhận công việc mới trong mô hình | Thành phần có thể vắng tạm thời | Kết quả được phép công bố |
| --- | --- | --- | --- |
| Đọc danh mục | DB sẵn sàng với `catalog-v1`; còn ngân sách đọc | Cache | Dữ liệu đọc được theo hợp đồng |
| Nhận yêu cầu báo cáo | DB hỗ trợ hợp đồng job/outbox; chưa vượt ngưỡng tồn đọng | Broker, worker trong giới hạn tiếp nhận | Đã lưu yêu cầu; đang chờ xử lý |
| Chuyển outbox | DB và broker tương thích; còn ngân sách gửi | Worker trong giới hạn hàng đợi | Đã chuyển, chưa phải đã hoàn tất |
| Xử lý báo cáo | Broker, DB và schema thông điệp tương thích | Cache | Hoàn tất khi kết quả và trạng thái đã được cam kết |

Giả định quan trọng: chức năng nhận báo cáo được thiết kế với outbox bền vững và ngưỡng tiếp nhận. Nếu bỏ outbox, không thể giữ nguyên lời hứa “broker vắng nhưng vẫn tiếp nhận an toàn”. Chính sách suy giảm là hệ quả của thiết kế dữ liệu, không phải một tùy chọn chung bật cho mọi ứng dụng.

### Hồ sơ cấu hình không chứa bí mật

Ví dụ sau chỉ là **bản ghi thiết kế ngoại tuyến**, không phải cấu hình Compose hay cấu hình có thể đưa vào ứng dụng:

```yaml
record_kind: offline_dependency_contract
owner: synthetic_catalog_team
caller_role: api
provider_role: db
discovery_scope: data-plane
schema_contract: catalog-v1
required_for: read_catalog
success_meaning: valid_catalog_read
on_unavailable: refuse_new_catalog_reads
credential_requirement: separate_managed_binding_required
contains_connection_material: false
```

Trường cuối không làm hồ sơ tự an toàn; nó nhắc người rà soát rằng bài không chứa vật liệu kết nối. Khi thiết kế ứng dụng Python, tách các phần sau:

1. Thông số không nhạy cảm: vai trò, schema, thời hạn chờ và giới hạn.
2. Cách cấp quyền cho từng vai trò: chỉ ghi yêu cầu và chủ sở hữu, không ghi giá trị bí mật.
3. Quy tắc kiểm tra cấu hình: thiếu phụ thuộc bắt buộc thì không nhận công việc tương ứng; không tự rơi về một đích khác.
4. Chính sách ghi nhận lỗi: mã nguyên nhân và mã tương quan đủ để đối chiếu, không in chuỗi kết nối hay nội dung nhạy cảm.

Không đóng băng vị trí hoặc quyền truy cập vào mã nguồn chung của image. Trong thiết kế, API và worker có thể dùng cùng mã nhưng không vì thế phải có cùng quyền hoặc cùng giới hạn kết nối.

## Từ “đang chạy” đến “sẵn sàng phục vụ đúng nghiệp vụ”

### Bốn câu hỏi khác nhau

| Câu hỏi | Chứng minh được điều gì? | Chưa chứng minh được điều gì? |
| --- | --- | --- |
| Tên vai trò được phân giải đúng phạm vi? | Hồ sơ khám phá phù hợp với ý định | Dịch vụ chấp nhận công việc |
| Tiến trình đang chạy? | Có tiến trình theo hồ sơ trạng thái | Đã khởi tạo dữ liệu hoặc nạp cấu hình xong |
| Dịch vụ tự báo khỏe? | Điều kiện sức khỏe đã định nghĩa đang đạt ở một thời điểm | Mọi năng lực nghiệp vụ đều dùng được |
| Hợp đồng của bên gọi được đáp ứng? | Có cơ sở nhận loại công việc cụ thể | Công việc tương lai sẽ không bao giờ thất bại |

Docker Compose có thể điều khiển thứ tự bằng `depends_on`. Chỉ chờ container chạy không có nghĩa là phụ thuộc đã sẵn sàng. Điều kiện `service_healthy` chờ healthcheck của phụ thuộc đạt; `service_completed_successfully` biểu diễn một phụ thuộc cần kết thúc thành công. Các điều kiện này không thay thế cách ứng dụng xử lý lỗi sau lúc khởi tạo. [Docker: Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/).

Bài này chỉ đối chiếu ý nghĩa các điều kiện; không định nghĩa hoặc thực hiện healthcheck lên dịch vụ nào.

### Readiness phải gắn với điều được hứa

Đối với mô hình báo cáo:

- DB nhận kết nối chưa chứng minh schema job/outbox đã tương thích.
- API có thể tiếp nhận job khi broker vắng nếu job và outbox vẫn lưu được, đồng thời tồn đọng còn trong giới hạn.
- Relay không sẵn sàng chuyển việc nếu hợp đồng broker chưa đạt.
- Worker không nên nhận thêm việc nếu không thể ghi kết quả bền vững.
- Cache vắng không làm chức năng đọc thất bại ngay nếu DB và ngân sách đọc vẫn đáp ứng.

Phân biệt **liveness** với **readiness** trong hồ sơ. Liveness là khả năng tiến trình còn hoạt động theo tiêu chí riêng; readiness là có nên giao thêm công việc cho năng lực đó. Nếu cứ coi DB gián đoạn là mọi tiến trình chết, thiết kế có thể tạo một loạt khởi động lại nhưng không sửa được nguyên nhân phụ thuộc.

Trạng thái không biết phải được ghi là không biết. Một bản ghi sức khỏe cũ không được tự động coi là bằng chứng cho hiện tại. Hợp đồng cần có tuổi tối đa của bằng chứng và hành vi khi bằng chứng hết hạn; đây là quy tắc đánh giá hồ sơ, không phải yêu cầu người học tự đi thu thập trạng thái mạng.

### Tách thay đổi schema khỏi việc mở nhiều tiến trình

Nếu API, relay và worker cùng yêu cầu một phiên bản schema mới, hồ sơ phát hành phải chỉ rõ ai chịu trách nhiệm thay đổi schema và tiêu chí hoàn tất. Không thiết kế để mọi bản sao API và worker đồng thời tự thực hiện cùng một thay đổi dữ liệu khi bắt đầu.

Một thứ tự logic có thể là: xác nhận thay đổi schema đã hoàn tất, xác nhận phiên bản ứng dụng tương thích, rồi cho phép nhận việc theo từng năng lực. Đây là sơ đồ điều kiện, không phải hướng dẫn thực thi migration. Khi triển khai lệch phiên bản, nên cân nhắc thay đổi tương thích ngược và khoảng thời gian bên cũ, bên mới cùng tồn tại.

## Quản lý kết nối trong ứng dụng Python

### Kết nối có vòng đời riêng

Pool là nhóm kết nối có thể tái sử dụng, không phải một giấy bảo đảm rằng DB luôn sẵn sàng. Đối với yêu cầu web hoặc một lần xử lý tác vụ, thiết kế cần xác định rõ khi mượn kết nối, khi giao dịch kết thúc và khi trả tài nguyên. Không giữ kết nối DB trong lúc chờ một công việc nền dài hoàn thành.

Trong SQLAlchemy 2.0, `pool_pre_ping` kiểm tra kết nối lúc lấy ra khỏi pool; nó không cứu thao tác bị mất kết nối giữa giao dịch. Ứng dụng phải quyết định bỏ thao tác hoặc thử lại toàn bộ giao dịch khi an toàn. Tài liệu cũng cảnh báo không chia sẻ kết nối trong pool sang tiến trình con sau fork. [SQLAlchemy 2.0: Connection Pooling](https://docs.sqlalchemy.org/en/20/core/pooling.html).

Đối với bài này, ta chỉ ghi những yêu cầu đó vào hồ sơ; không tạo engine, mở kết nối hay thực hiện phép kiểm tra kết nối. Client đồng bộ và client bất đồng bộ phải phù hợp với cách ứng dụng WSGI/ASGI xử lý công việc. Không suy luận rằng đổi máy chủ web thành ASGI tự biến một lời gọi DB đồng bộ thành thao tác không chặn.

### Tính ngân sách theo mọi tiến trình

Giả sử nhóm đặt tổng giới hạn thiết kế là **30 kết nối DB**, dành **6** cho công việc quản lý đã được phép và phần dự phòng. Ngân sách ứng dụng còn **24**. Các con số chỉ phục vụ tính toán ngoại tuyến.

| Vai trò | Số container | Tiến trình dùng DB mỗi container | Pool nền mỗi tiến trình | Phần tăng thêm tối đa | Trần kết nối |
| --- | ---: | ---: | ---: | ---: | ---: |
| API | 2 | 2 | 3 | 1 | 16 |
| Worker nền | 2 | 1 | 2 | 0 | 4 |
| Relay | 1 | 1 | 1 | 0 | 1 |
| Tổng ứng dụng | | | | | 21 |

Công thức cho mô hình pool hữu hạn này:

```text
trần_vai_trò = số_container × số_tiến_trình_dùng_DB × (pool_nền + phần_tăng_thêm)
trần_ứng_dụng = tổng trần_vai_trò
điều_kiện_thiết_kế = trần_ứng_dụng <= ngân_sách_ứng_dụng
```

Ta có `21 <= 24`, còn 3 kết nối trong ngân sách ứng dụng. Đây là trần thiết kế, không phải số kết nối lúc rỗi, không phải phép đo hệ thống thật và không phải cấu hình mặc định của bất kỳ thư viện nào.

Nếu tăng API từ 2 lên 3 container mà giữ các hệ số khác, API có trần 24, toàn ứng dụng thành `24 + 4 + 1 = 29`. Thiết kế vượt ngân sách ứng dụng 5 kết nối. Chỉ nhìn “DB cho phép 30” sẽ bỏ quên phần dành riêng 6 kết nối.

Tăng số bản sao ứng dụng không bảo đảm tăng thông lượng khi điểm nghẽn là DB. Hồ sơ còn cần giới hạn số việc đồng thời, thời gian chờ pool hữu hạn và cách từ chối có kiểm soát. Không dùng hàng đợi chờ vô hạn trong tiến trình để che việc thiếu tài nguyên.

### Ngân sách thời gian không chỉ có thời gian truy vấn

Ví dụ chức năng đọc có thời hạn toàn bộ là **800 ms**. Nhóm phân bổ cho một lần xử lý:

| Khoản mục | Ngân sách tổng hợp |
| --- | ---: |
| Chờ mượn kết nối DB | 60 ms |
| Thử đọc cache | 40 ms |
| Thao tác DB | 300 ms |
| Kiểm tra, biến đổi và tạo phản hồi | 100 ms |
| Dự phòng | 100 ms |
| Tổng | 600 ms |

Còn 200 ms so với thời hạn 800 ms, chưa đủ cho một lần DB khác có ngân sách 300 ms. Không thể thêm retry chỉ vì lần đầu gặp timeout. Bên gọi phải mang theo thời gian còn lại; thời gian chờ pool, kết nối, thao tác và khoảng nghỉ thử lại đều tiêu tốn thời hạn đó.

Các con số trên không phải khuyến nghị vận hành. Điều cần học là cách kiểm tra tổng ngân sách và tính đến đường đi xấu nhất, thay vì sao chép một timeout cho mọi phụ thuộc.

## Cache là thành phần tăng tốc, không phải bằng chứng dữ liệu đã được lưu

Redis cho phép chính sách loại bỏ khóa khi bộ nhớ vượt giới hạn đã đặt. Điều đó phù hợp với dữ liệu cache có thể tái tạo từ nguồn lưu bền vững; không được giả định một khóa cache luôn còn tồn tại. [Redis: Key eviction](https://redis.io/docs/latest/develop/reference/eviction/).

Với danh mục tổng hợp, nhóm chọn hợp đồng **cache-aside** sau:

1. Khi chức năng đọc được phép nhận việc, xét bản sao cache còn hạn và đúng phiên bản.
2. Nếu không có bản sao phù hợp hoặc cache không khả dụng trong ngân sách, chuyển sang đọc DB có giới hạn.
3. Kết quả DB hợp lệ vẫn là kết quả đọc hợp lệ dù việc làm mới cache thất bại.
4. Khi dữ liệu gốc thay đổi, chính sách phải chỉ rõ cách làm mất hiệu lực hoặc thay phiên bản bản sao.

Trong bài, bản sao danh mục có tuổi tối đa **30 giây**. Đây là yêu cầu độ tươi do nhóm tự chọn. Một bản sao 31 giây không được dùng theo hợp đồng này. Dữ liệu yêu cầu chính xác tức thời cần hợp đồng khác, không được tự thừa hưởng ngưỡng 30 giây.

Cần tách các loại kết quả:

| Bản ghi tổng hợp | Ý nghĩa | Hành vi theo hợp đồng |
| --- | --- | --- |
| `cache_hit_fresh` | Có bản sao còn hạn, đúng phiên bản | Có thể dùng trong chức năng đã được phép nhận việc |
| `cache_miss` | Không có bản sao phù hợp | Đọc nguồn chuẩn theo ngân sách |
| `cache_timeout` | Chưa biết cache có dữ liệu hay không | Bỏ qua cache trong lần đọc; không coi là dữ liệu rỗng |
| `cache_payload_incompatible` | Bản sao không đúng hợp đồng | Không sử dụng bản sao đó; ghi mã lỗi hợp đồng |
| `db_unavailable` | Nguồn chuẩn không đáp ứng | Không tự bịa dữ liệu hoặc tuyên bố ghi thành công |

Theo ma trận mặc định của bài, chưa có chế độ đọc khi DB không sẵn sàng. Muốn phục vụ bản sao trong tình huống đó phải bổ sung một năng lực suy giảm riêng, nêu rõ độ tươi, phạm vi dữ liệu và cách báo cho bên dùng. Không tự mở rộng quyền phục vụ chỉ vì vẫn thấy một khóa cache.

Khi nhiều cache miss cùng lúc, đường rơi về DB có thể tăng tải mạnh. Hồ sơ nên giới hạn số lần đọc DB đồng thời và có chính sách từ chối khi hết ngân sách. “Cache tùy chọn” không đồng nghĩa với “DB chịu được mọi lượng tải thay thế”.

Đặc biệt, không coi cache và broker là cùng một vai trò chỉ vì một công nghệ có thể đảm nhiệm cả hai. Cache có thể bỏ bản sao rồi dựng lại; ý định giao việc đã được chấp nhận không được phép biến mất theo cùng chính sách. Mô hình tách hai vai trò và hai hợp đồng tài nguyên để tránh nhầm lẫn đó.

## Giao việc cho worker: lời hứa nào đã được thực hiện?

### Ba mốc không được đánh đồng

```text
ACCEPTED_DURABLY  ->  DELIVERY_CONFIRMED  ->  COMPLETED
đã lưu ý định        broker nhận theo       kết quả nghiệp vụ
trong DB            hợp đồng đã chọn       đã được cam kết
```

Đây là các mốc logic, không phải tên trạng thái có sẵn của Celery. Trong khoảng broker gián đoạn, API có thể ở mốc thứ nhất mà chưa ở mốc thứ hai. Worker có thể đang tính toán nhưng chưa được công bố mốc thứ ba.

Thông điệp học tập chỉ mang định danh tổng hợp, không mang dữ liệu tài khoản, chuỗi kết nối hay đối tượng ORM đang mở:

```json
{
  "record_kind": "synthetic_task_message",
  "task_kind": "build_catalog_report",
  "schema_version": 1,
  "job_ref": "JOB-MAU-01",
  "deduplication_key": "REPORT-MAU-01"
}
```

Worker phải kiểm tra tên tác vụ, schema và trường bắt buộc trước khi xử lý. Phiên bản không được hỗ trợ là lỗi hợp đồng; không có lý do để thử lại vô hạn cùng dữ liệu mà mã hiện tại vẫn không hiểu.

### Vì sao chỉ gửi sau commit vẫn chưa giải quyết mọi lỗi?

Một giao dịch PostgreSQL gộp nhiều bước theo tính chất tất cả hoặc không bước nào có hiệu lực. Giao dịch chưa hoàn tất không cung cấp cho phiên khác cùng góc nhìn như dữ liệu đã cam kết. Điều này giải thích vì sao worker có thể chưa thấy bản ghi nếu công việc được giao quá sớm. [PostgreSQL 17: Transactions](https://www.postgresql.org/docs/17/tutorial-transactions.html).

Tài liệu tích hợp Django của Celery 5.5.3 mô tả lỗi giao tác vụ trước khi giao dịch dữ liệu hoàn tất và cách dời việc gửi đến sau commit. Điều đó sửa thứ tự nhìn thấy dữ liệu, không tự gộp gửi broker với commit DB thành một thao tác nguyên tử. [Celery 5.5.3: Trigger tasks at the end of the database transaction](https://docs.celeryq.dev/en/v5.5.3/django/first-steps-with-django.html#trigger-tasks-at-the-end-of-the-database-transaction).

Có hai cửa sổ sai thường gặp trong thiết kế giản lược:

| Thứ tự dự định | Cửa sổ lỗi | Điều có thể xảy ra |
| --- | --- | --- |
| Gửi thông điệp rồi mới commit job | Worker nhận trước khi job tồn tại bền vững | Không thấy dữ liệu hoặc xử lý một ý định sau đó bị hủy |
| Commit job rồi gửi thông điệp | Tiến trình ngừng giữa hai bước | Có job nhưng không có thông điệp để worker nhận |

Không sửa cửa sổ thứ hai bằng cách trả thành công sớm hơn hoặc ghi job vào cache. Cần làm rõ ý định bền vững và cơ chế chuyển giao có thể tiếp tục.

### Outbox trong mô hình học tập

Outbox là tập bản ghi ý định gửi việc được lưu cùng giao dịch với job trong DB của ví dụ:

```text
Giao dịch A:
  lưu job ở trạng thái chờ
  lưu outbox trỏ tới job và phiên bản thông điệp
  cam kết cả hai cùng nhau

Relay, sau đó:
  xét outbox đã cam kết và còn hợp lệ
  gửi thông điệp theo hợp đồng broker
  ghi nhận kết quả chuyển giao khi đã có bằng chứng phù hợp

Worker, sau đó:
  kiểm tra thông điệp và quyền xử lý theo hợp đồng
  tính kết quả cho job tổng hợp
  cam kết kết quả, trạng thái job và dấu xử lý trùng theo thiết kế
```

Đây là mã giả mô tả hồ sơ, không phải chương trình được thực thi. Relay có thể gửi lại nếu chưa biết lần gửi trước có thành công hay không. Vì vậy, outbox không bảo đảm chỉ có một lần giao thông điệp; nó giúp ý định giao việc không bị mất giữa hai nơi lưu trữ trong thiết kế này.

Khi broker vắng, job và outbox còn chờ. Khi tồn đọng đạt ngưỡng tiếp nhận đã định, API phải từ chối yêu cầu mới có kiểm soát thay vì tiếp tục hứa thời gian hoàn tất không thể đáp ứng. Ngưỡng cần tính cả dung lượng lẫn tuổi công việc; không chỉ đếm số thông điệp.

### Xử lý trùng và acknowledgment

Celery 5.5.3 khuyến khích tác vụ idempotent, nghĩa là xử lý lặp không gây hiệu ứng ngoài ý muốn. `acks_late` dời acknowledgment đến sau khi tác vụ trả về, nhưng có ngoại lệ khi tiến trình con kết thúc. Nó không phải bảo đảm xử lý đúng một lần. [Celery 5.5.3: Tasks](https://docs.celeryq.dev/en/v5.5.3/userguide/tasks.html).

Trong ví dụ chỉ ghi kết quả báo cáo vào DB, hợp đồng chống trùng yêu cầu:

- Một khóa nghiệp vụ ổn định đại diện cho cùng một yêu cầu báo cáo.
- Ràng buộc duy nhất hoặc cơ chế tuần tự hóa tương đương cho việc ghi kết quả của khóa đó.
- Dấu đã xử lý và thay đổi nghiệp vụ được cam kết cùng nhau ở nơi lưu trữ có giao dịch.
- Khi nhận lại thông điệp cho job đã hoàn tất, xác nhận kết quả đã có thay vì tạo hiệu ứng lần nữa.

Một thao tác “đọc thấy chưa có dấu rồi mới ghi” ở hai bước độc lập không đủ: hai worker có thể cùng đọc trước khi bên nào ghi. Kiểm tra bằng sơ đồ xen kẽ trên giấy là cách thấy lỗi này mà không cần chạy worker.

Nếu hiệu ứng tác vụ nằm ở hệ thống khác, dấu trong DB không tự làm hiệu ứng đó nguyên tử. Khi ấy phải có hợp đồng chống trùng hoặc đối soát ở nơi thực hiện hiệu ứng. Bài này không mở rộng ra việc liên hệ hay tác động hệ thống bên ngoài.

## Thất bại an toàn: không phải lỗi nào cũng nên retry

| Loại tình huống trong hồ sơ | Điều đã biết | Phản ứng thiết kế |
| --- | --- | --- |
| Phụ thuộc chưa sẵn sàng | Chưa đủ điều kiện nhận việc | Chờ có giới hạn hoặc từ chối năng lực tương ứng |
| Cache hết ngân sách | Cache không đáp ứng kịp | Bỏ qua cache nếu đường DB còn được phép |
| Giao dịch bị hủy chắc chắn do lỗi tạm thời | Chưa có thay đổi được cam kết | Chỉ cân nhắc thử lại cả giao dịch nếu còn hạn và thao tác an toàn |
| Mất xác nhận quanh commit | Chưa rõ thay đổi đã cam kết hay chưa | Đối soát theo khóa nghiệp vụ; không ghi lại mù quáng |
| Schema thông điệp không hỗ trợ | Mã hiện tại không hiểu dữ liệu | Dừng xử lý tự động với mã lỗi hợp đồng; chuyển sang quy trình xem xét đã định |
| Hết mức đồng thời hoặc tồn đọng | Hệ thống đang vượt khả năng đã hứa | Giảm tiếp nhận; không thêm vòng chờ vô hạn |

Với lỗi tạm thời được phép thử lại, hồ sơ cần nêu số lần hữu hạn, thời hạn toàn bộ và khoảng nghỉ có giãn cách. Jitter là sự lệch ngẫu nhiên trong khoảng nghỉ để các bên không đồng loạt thử lại. Các giá trị cụ thể phải đến từ hợp đồng của ứng dụng, không lấy mặc định thư viện làm cam kết nghiệp vụ.

Đặc biệt, chỉ định một tầng làm chủ retry cho mỗi thao tác. Nếu API cho phép tổng cộng 3 lần thử và trong mỗi lần thư viện lại cho phép tổng cộng 3 lần thử, phụ thuộc có thể nhận đến 9 lần thử. Đối với tác vụ nền, còn phải tính riêng lần giao lại từ broker. Không được nhầm “số lần thử thêm” với “tổng số lần thực hiện”.

Một cơ chế tạm ngắt đường gọi khi phụ thuộc liên tiếp lỗi có thể giúp giới hạn tải, nhưng trạng thái ngắt không phải bằng chứng mất dữ liệu và không được đổi kết quả chưa biết thành thất bại chắc chắn. Mọi lối quay lại phục vụ phải tuân thủ hợp đồng tiếp nhận, thay vì để toàn bộ công việc dồn xuống phụ thuộc cùng lúc.

## Đọc hồ sơ ngoại tuyến để phân biệt nguyên nhân

Không cần và không được đi tìm dịch vụ đang chạy cho bài này. Dùng thứ tự xem xét bằng chứng sau, chỉ với hồ sơ được cung cấp:

1. Xác định năng lực nào đang được hỏi: đọc danh mục, tiếp nhận job, chuyển việc hay xử lý.
2. Đối chiếu vai trò đích và miền logic với sơ đồ được sở hữu.
3. Phân biệt trạng thái tiến trình, readiness và phiên bản hợp đồng.
4. Xem giới hạn tài nguyên và thời hạn còn lại.
5. Xác định mốc dữ liệu đã cam kết, mốc broker nhận và mốc hoàn tất.
6. Nếu thiếu bằng chứng, ghi rõ điều chưa biết; không tự bổ sung bằng suy đoán.

Bản ghi hữu ích có thể chứa mã tương quan tổng hợp, vai trò gọi/đích, phiên bản ứng dụng, mã hợp đồng, kết quả phân loại, thời gian chờ và số lần thử. Không cần chứa nội dung thông điệp đầy đủ, chuỗi kết nối hay giá trị bí mật.

### Bộ hồ sơ được cung cấp

Tất cả ca sau độc lập. `yes`, `no`, `unknown` là kết luận đã cho trong hồ sơ mô phỏng, không phải kết quả kiểm tra trực tiếp của người học.

| Ca | Bằng chứng tổng hợp | Kết luận cần xem xét |
| --- | --- | --- |
| H1 | `db`: tên đúng vai trò; tiến trình chạy; readiness `no`; `api` nhận việc vì thấy tiến trình chạy | Điều kiện nhận việc đã dùng sai loại trạng thái |
| H2 | DB ready và đúng schema; cache timeout 40 ms; đường đọc DB còn ngân sách | Cache không bắt buộc; còn đường đọc hợp lệ |
| H3 | Sơ đồ yêu cầu `api -> db`; hồ sơ đích của API lại là vai trò `self` | Sai đích logic trong cấu hình dự định |
| H4 | Job và outbox đã commit; broker chưa sẵn sàng; tồn đọng dưới ngưỡng | Ý định đã lưu nhưng chưa có bằng chứng chuyển giao |
| H5 | Thông điệp có khóa `REPORT-MAU-01`; DB ghi cùng khóa đã hoàn tất; thiết kế bảo vệ duy nhất và giao dịch cùng kết quả | Lần giao lại không được tạo hiệu ứng mới |
| H6 | Worker chỉ hỗ trợ schema 1; thông điệp ghi schema 3 | Lỗi tương thích, không phải lỗi sẵn sàng tạm thời |
| H7 | Vai trò DB không đổi; hồ sơ cho biết container DB đã được thay; client vẫn giữ kết nối từ trước lần thay | Cần chính sách phục hồi kết nối; chưa đủ bằng chứng kết luận sai tên dịch vụ |
| H8 | Job đã commit; kết quả gửi chưa biết; relay chưa có dấu chuyển giao | Có khả năng giao lại; cần chống trùng, không tuyên bố chưa từng gửi |

Hồ sơ “tên đúng” và “tiến trình chạy” không đủ cho kết luận mọi kết nối đều thành công. Ngược lại, một thao tác lỗi không chứng minh toàn bộ mạng hỏng. Giữ kết luận đúng mức bằng chứng là một phần của thiết kế an toàn.

## Sản phẩm mẫu: biên bản quyết định cho một job từ đầu đến cuối

### Đầu vào và sản phẩm cần bàn giao

Nhóm sở hữu bộ ảnh chụp trạng thái tổng hợp của `JOB-MAU-01`, khóa nghiệp vụ `REPORT-MAU-01`, thông điệp schema 1. Yêu cầu đã vượt qua điều kiện tiếp nhận và nằm dưới ngưỡng tồn đọng. Có ba mốc liên tiếp: job/outbox đã commit nhưng broker chưa sẵn sàng; relay mất xác nhận gửi; cuối cùng kết quả và dấu chống trùng cùng được xác nhận đã commit. Không mốc nào là bằng chứng thu từ dịch vụ thật.

Sản phẩm là hàm Python thuần nhận hồ sơ trong bộ nhớ và trả biên bản `{job_ref, stage, action}`. Hàm chỉ phân loại bằng chứng, không thực hiện các hành động được ghi tên. Mã hoàn chỉnh dưới đây để đọc và đối chiếu trên giấy, không có client mạng, địa chỉ, vật liệu kết nối, thao tác tệp hay lệnh khởi động dịch vụ; không thực thi trong bài này.

```python
FLAGS = (
    "db_ready", "broker_ready", "job_committed", "outbox_committed",
    "delivery_confirmed", "result_committed", "dedup_committed",
)


def analyze(snapshot):
    required = set(FLAGS) | {
        "record_kind", "job_ref", "deduplication_key", "schema_version"
    }
    if not isinstance(snapshot, dict) or not required <= snapshot.keys():
        raise ValueError("incomplete_offline_record")
    if snapshot["record_kind"] != "synthetic_offline_snapshot":
        raise ValueError("unsupported_record_kind")
    for key in ("job_ref", "deduplication_key"):
        if not isinstance(snapshot[key], str) or not snapshot[key].strip():
            raise ValueError("missing_stable_identifier")
    if any(snapshot[key] not in ("yes", "no", "unknown") for key in FLAGS):
        raise ValueError("invalid_evidence_value")

    def verdict(stage, action):
        return {"job_ref": snapshot["job_ref"], "stage": stage, "action": action}

    if (type(snapshot["schema_version"]) is not int
            or snapshot["schema_version"] != 1):
        return verdict("UNSUPPORTED_CONTRACT", "stop_for_contract_review")
    if snapshot["db_ready"] != "yes":
        return verdict("UNKNOWN", "defer_new_db_work")
    if any(snapshot[key] != "yes" for key in ("job_committed", "outbox_committed")):
        return verdict("UNKNOWN", "review_acceptance_evidence")
    result = snapshot["result_committed"]
    dedup = snapshot["dedup_committed"]
    if result == "yes" and dedup == "yes":
        return verdict("COMPLETED", "reuse_committed_result")
    if result != "no" or dedup != "no":
        return verdict("UNKNOWN", "reconcile_result_commit")
    if snapshot["delivery_confirmed"] == "yes":
        return verdict("DELIVERY_CONFIRMED", "wait_for_result")
    if snapshot["delivery_confirmed"] == "unknown":
        return verdict("ACCEPTED_DURABLY", "reconcile_delivery_with_dedup")
    if snapshot["broker_ready"] != "yes":
        return verdict("ACCEPTED_DURABLY", "wait_within_backlog_limit")
    return verdict("ACCEPTED_DURABLY", "relay_eligible_with_dedup")


base = {
    "record_kind": "synthetic_offline_snapshot",
    "job_ref": "JOB-MAU-01",
    "deduplication_key": "REPORT-MAU-01",
    "schema_version": 1,
    "db_ready": "yes",
    "broker_ready": "no",
    "job_committed": "yes",
    "outbox_committed": "yes",
    "delivery_confirmed": "no",
    "result_committed": "no",
    "dedup_committed": "no",
}
records = [
    dict(base),
    dict(base, broker_ready="yes", delivery_confirmed="unknown"),
    dict(base, broker_ready="yes", delivery_confirmed="yes",
         result_committed="yes", dedup_committed="yes"),
]
decisions = [analyze(record) for record in records]
```

### Đầu ra đối chiếu và phân tích thiết kế

Bảng sau là kết quả suy luận thủ công từ mã, không phải báo cáo đã chạy thử:

| Mốc của `JOB-MAU-01` | `stage` | `action` | Điều được phép nói |
| --- | --- | --- | --- |
| 1. DB đã lưu, broker chưa sẵn sàng | `ACCEPTED_DURABLY` | `wait_within_backlog_limit` | Đã tiếp nhận bền vững, còn chờ chuyển giao |
| 2. Relay không biết lần gửi đã được nhận chưa | `ACCEPTED_DURABLY` | `reconcile_delivery_with_dedup` | Giữ mốc đã chắc; chưa xác nhận mức chuyển giao |
| 3. DB xác nhận cả kết quả và dấu chống trùng | `COMPLETED` | `reuse_committed_result` | Có thể trả kết quả đã lưu, kể cả khi nhận lại thông điệp |

Ba quyết định thiết kế chính:

1. **Dùng ba giá trị bằng chứng:** `unknown` khác `no`; mốc 2 không biến mất xác nhận thành “chưa từng gửi”. Việc gửi lại nếu được phép vẫn dùng cùng khóa chống trùng, không tạo ý định nghiệp vụ mới.
2. **Tách điều kiện tiếp nhận khỏi mức hoàn tất:** readiness hiện có phục vụ quyết định giao thêm việc, còn job/outbox và kết quả cần bằng chứng commit riêng. Hàm thận trọng trả `UNKNOWN` khi hồ sơ DB chưa đủ; điều này không xóa kết quả lịch sử đã lưu ở nơi khác.
3. **Gộp bằng chứng kết quả và chống trùng:** chỉ tuyên bố `COMPLETED` khi cả hai là `yes`. Đây là kiểm tra hồ sơ; tính nguyên tử và duy nhất thực sự vẫn do hợp đồng DB đảm nhiệm, không phải do một câu `if` trong Python.

**Nhánh biên:** nếu sửa riêng `dedup_committed` của mốc 3 thành `unknown`, biên bản phải là `UNKNOWN` với `reconcile_result_commit`, vì chưa đủ bằng chứng về ghi nhận nguyên tử. Nếu schema là 3 thì trả `UNSUPPORTED_CONTRACT`, không thử lại như lỗi tạm thời; thiếu trường bắt buộc gây `ValueError` và hồ sơ không được coi là đã nghiệm thu.

Tiêu chí chấp nhận của sản phẩm: **Given** hồ sơ mốc 2 còn đúng schema và có job/outbox đã commit, **When** đối chiếu kết quả gửi là `unknown`, **Then** giữ mức tiếp nhận bền vững, yêu cầu đối soát với cùng khóa và không báo hoàn tất. Hàm không mô phỏng giao dịch hay triển khai relay; sản phẩm hoàn chỉnh trong phạm vi này là biên bản quyết định ngoại tuyến.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể trong hồ sơ thiết kế |
| --- | --- | --- |
| Cho API nhận việc ngay vì container DB đang chạy | Nhầm liveness với readiness; schema có thể chưa phù hợp | Sai: `running => nhận việc`. Đúng: xét readiness, schema và ngân sách của từng năng lực theo ma trận |
| Chặn đọc danh mục chỉ vì cache timeout | Đưa thành phần tùy chọn thành điều kiện bắt buộc; mất chức năng dù DB còn đáp ứng | Đặt cache là nhánh tăng tốc, chỉ rơi về DB khi còn ngân sách; timeout không có nghĩa danh mục rỗng |
| Tăng bản sao API mà chỉ tính pool của một tiến trình | Bỏ qua phép nhân container và tiến trình; tổng kết nối vượt ngân sách | Tính lại mọi vai trò; với 3 API, trần là 29, vượt 24 nên phải sửa giới hạn trước khi duyệt thiết kế |
| Đổi tên DB để sửa mọi lỗi kết nối sau khi container được thay | Tên ổn định không sửa được kết nối cũ; đổi tên có thể làm sai thêm hợp đồng | Với H7, giữ vai trò đúng và rà chính sách phục hồi kết nối; không kết luận DNS sai khi hồ sơ chưa chứng minh |
| Coi broker xác nhận là `COMPLETED` | Xác nhận chuyển giao không phải kết quả nghiệp vụ; có thể công bố báo cáo chưa tồn tại | Ghi `DELIVERY_CONFIRMED`; chỉ hoàn tất khi kết quả và trạng thái cùng được cam kết theo hợp đồng |
| Thử lại giao dịch khi mất xác nhận commit hoặc gửi lại với khóa mới | Kết quả còn chưa biết; có thể lặp hiệu ứng và mất khả năng đối soát | Giữ khóa nghiệp vụ ổn định, đối soát trước; lần giao lại dùng cơ chế chống trùng gắn với giao dịch |
| Tự động retry schema không hỗ trợ hoặc xếp retry ở nhiều tầng | Lỗi hợp đồng không tự hết; retry nhân tầng làm tăng tải thay vì phục hồi | Dừng ca schema 3 khi chỉ hỗ trợ 1; chọn một tầng sở hữu retry hữu hạn và kiểm tra tổng thời hạn |

## Bài thực hành

### Đề bài

Dùng đúng mô hình và dữ kiện trong bài; không tạo cấu hình chạy thật.

1. Với H1 đến H8, ghi hành vi tiếp theo của vai trò liên quan và một điều không được khẳng định từ bằng chứng hiện có.
2. Nhóm muốn buộc cache phải ready trước khi API được đọc danh mục, đồng thời giữ yêu cầu “cache hỏng không làm mất chức năng đọc khi DB còn đáp ứng”. Hai ý định này mâu thuẫn ở đâu? Sửa ma trận phụ thuộc, không thay đổi hệ thống thật.
3. Tính lại trần DB khi API có 3 container. So với ngân sách 24, thiếu bao nhiêu? Đề xuất hai hướng sửa thiết kế và điều phải đánh đổi.
4. Với thời hạn 800 ms và phân bổ đã cho, có thể cam kết thêm một lần DB 300 ms trong trường hợp xấu nhất không? Nêu phép tính.
5. Vẽ đường đi của một job khi relay gửi thành công nhưng không lưu được dấu chuyển giao. Vì sao cả outbox và chống trùng đều cần thiết?
6. Một thành viên muốn ghi `COMPLETED` ngay khi broker xác nhận đã nhận. Hãy thay bằng câu trạng thái đúng và nêu bằng chứng còn thiếu.
7. Soạn một hồ sơ phụ thuộc ngắn cho worker với DB: vai trò, schema, điều kiện tiếp nhận, ý nghĩa thành công và phản ứng khi kết quả commit chưa biết. Không thêm vật liệu kết nối.

<details>
<summary>Đáp án gợi ý cho 7 bài thực hành</summary>

1. H1: chưa giao thêm việc cần DB; không khẳng định DB hỏng vĩnh viễn. H2: bỏ qua cache và dùng đường DB có giới hạn; không khẳng định cache rỗng. H3: sửa ý định đích trong hồ sơ; chưa có bằng chứng về trạng thái DB. H4: báo đã lưu, chờ xử lý; chưa báo đã vào broker. H5: dùng kết quả đã hoàn tất và không tạo lại hiệu ứng; không suy ra broker chỉ giao một lần. H6: dừng xử lý tự động theo lỗi hợp đồng; không chờ vô hạn với hy vọng schema tự đổi. H7: đối chiếu chính sách kết nối cũ và phục hồi trong thiết kế; không kết luận DNS sai. H8: giữ khả năng đã gửi, cho phép quy trình giao lại có chống trùng; không tạo một job nghiệp vụ mới chỉ vì thiếu dấu chuyển giao.
2. Một thành phần được tuyên bố tùy chọn nhưng lại chặn điều kiện nhận việc của chức năng là mâu thuẫn. Ma trận đọc chỉ bắt buộc DB và ngân sách; cache là nhánh tăng tốc. Việc chờ cache không được làm vượt thời hạn toàn bộ.
3. Trần mới là `3 × 2 × (3 + 1) + 4 + 1 = 29`, vượt ngân sách ứng dụng 5. Có thể giảm giới hạn pool/đồng thời ở mỗi tiến trình, đổi lại tăng khả năng chờ hoặc từ chối; hoặc giữ số bản sao API thấp hơn, đổi lại giảm mức xử lý song song. Không tự chiếm phần dự phòng 6 kết nối để làm phép tính trông đạt.
4. Tổng hiện tại là 600 ms. Thêm 300 ms thành 900 ms, vượt 800 ms là 100 ms. Không được cam kết thêm lần thử đó theo phân bổ xấu nhất.
5. Outbox vẫn có thể được relay xét lại vì thiếu dấu chuyển giao; broker có thể nhận thông điệp trùng. Outbox giữ ý định bền vững; chống trùng bảo vệ hiệu ứng khi có nhiều lần giao. Hai cơ chế giải quyết hai cửa sổ lỗi khác nhau.
6. Câu đúng là “Đã chuyển giao, đang chờ xử lý” theo mức xác nhận của broker trong hợp đồng. Còn thiếu bằng chứng worker đã cam kết kết quả nghiệp vụ và trạng thái job.
7. Hồ sơ đạt phải yêu cầu schema job tương thích, tài nguyên còn hạn và khả năng ghi kết quả bền vững. Thành công là kết quả cùng dấu xử lý trùng đã cam kết. Commit chưa rõ phải dẫn đến đối soát bằng khóa nghiệp vụ, không tự coi là đã hủy rồi ghi thêm một kết quả khác.

</details>

## Câu hỏi tự kiểm tra

1. Tên dịch vụ ổn định giải quyết vấn đề gì khi container được tạo lại, và vì sao chưa đủ để chứng minh readiness?
2. Liveness và readiness khác nhau ở quyết định nào? Vì sao DB gián đoạn không tự chứng minh mọi tiến trình đều cần khởi động lại?
3. Bản sao danh mục 31 giây tuổi có dùng được theo hợp đồng của bài không? Nếu cache timeout, có thể kết luận khóa không tồn tại không?
4. Vì sao dời việc gửi thông điệp đến sau commit vẫn chưa tương đương với outbox?
5. `acks_late` có đồng nghĩa xử lý đúng một lần không? Cơ chế nào trong thiết kế bảo vệ hiệu ứng nghiệp vụ khi nhận trùng?
6. Phân biệt lỗi tạm thời đã xác nhận rollback, kết quả commit chưa biết và lỗi schema: trường hợp nào có thể cân nhắc retry?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tên logic tránh gắn hợp đồng với IP nhất thời. Nó không chứng minh schema, quyền hay khả năng nhận việc đã đạt, nên vẫn cần điều kiện readiness theo năng lực.
2. Liveness xét hoạt động của tiến trình; readiness quyết định giao thêm công việc. Một tiến trình còn sống có thể chờ phụ thuộc với giới hạn; khởi động lại hàng loạt không làm DB tự phục hồi và có thể tạo tải thêm.
3. Không dùng bản sao 31 giây vì hợp đồng đặt tuổi tối đa 30 giây. Timeout là thiếu kết quả trong ngân sách, không phải xác nhận không có khóa; chỉ rơi về đường DB hợp lệ.
4. Gửi sau commit tránh worker đọc trước dữ liệu, nhưng tiến trình vẫn có thể dừng sau commit và trước gửi. Outbox ghi ý định cùng giao dịch với job để việc chuyển giao có thể tiếp tục; vẫn cần xử lý giao trùng.
5. Không. Thời điểm acknowledgment không loại bỏ mọi khả năng giao lại hoặc ngoại lệ tiến trình. Khóa nghiệp vụ ổn định, ràng buộc duy nhất và commit nguyên tử kết quả cùng dấu đã xử lý mới bảo vệ hiệu ứng trong phạm vi DB của ví dụ.
6. Chỉ lỗi tạm thời đã xác nhận hủy giao dịch mới có thể thử lại toàn giao dịch nếu thao tác an toàn, còn hạn và còn số lần. Commit chưa biết cần đối soát theo khóa; schema sai cần xem xét hợp đồng vì lặp cùng đầu vào không sửa được lỗi đó.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi cạnh API/DB/cache/relay/broker/worker có vai trò đích, chủ sở hữu và phiên bản hợp đồng rõ ràng.
- [ ] Ma trận tiếp nhận phân biệt đọc danh mục, lưu job, chuyển outbox và xử lý; không dùng một readiness chung thay mọi điều kiện.
- [ ] Hồ sơ chỉ dùng dữ liệu tổng hợp được sở hữu; không có địa chỉ thật, giá trị bí mật, cổng công bố hay lệnh khởi động dịch vụ.
- [ ] Cache được ghi là tùy chọn cho đọc danh mục; ca timeout vẫn có đường DB hữu hạn, còn cache 31 giây bị loại theo hợp đồng.
- [ ] Trần kết nối gồm tất cả container và tiến trình; mô hình gốc tính được 21, không chiếm phần dự phòng 6 kết nối.
- [ ] Ngân sách thời gian tính cả chờ pool, cache và xử lý; không duyệt thêm 300 ms khi tổng sẽ thành 900 ms vượt hạn 800 ms.
- [ ] Ý định job và outbox cùng giao dịch; broker vắng chỉ được tiếp nhận trong giới hạn tồn đọng đã định của ứng dụng.
- [ ] Trạng thái công bố tách tiếp nhận, chuyển giao và hoàn tất; không dùng xác nhận broker để chứng minh kết quả DB.
- [ ] Ca giao trùng giữ cùng khóa và có cơ chế duy nhất/commit nguyên tử; ca mất xác nhận chuyển sang đối soát, không ghi lại mù quáng.
- [ ] Ca schema không hỗ trợ dừng theo lỗi hợp đồng; chính sách retry tạm thời có một tầng sở hữu, số lần và thời hạn hữu hạn.
- [ ] Toàn bộ H1–H8, bài thực hành và câu tự kiểm tra có kết luận không vượt bằng chứng; các đáp án được đặt trong khối có thể thu gọn.

## Điều cần giữ khi đóng gói và phát hành

Ranh giới dịch vụ tốt giúp ứng dụng thất bại theo cách có thể hiểu và phục hồi: gọi đúng vai trò, chỉ nhận việc khi hợp đồng đủ điều kiện, giới hạn tài nguyên và không nói quá mức dữ liệu đã xác nhận. Tên dịch vụ giải quyết vị trí; readiness giải quyết điều kiện nhận việc; giao dịch và hợp đồng tác vụ giải quyết ý nghĩa dữ liệu. Không cơ chế nào thay thế toàn bộ các cơ chế còn lại.

Khi rà soát bản thiết kế, hãy tìm một câu trả lời rõ cho mỗi câu hỏi sau:

- Có cạnh phụ thuộc nào chỉ được ngầm hiểu từ mã nguồn mà chưa có hợp đồng không?
- Nếu cache biến mất, đường DB có còn nằm trong ngân sách không?
- Nếu broker hoặc worker vắng, ứng dụng đã hứa điều gì với yêu cầu mới và ngừng tiếp nhận ở ngưỡng nào?
- Nếu một thông điệp được giao lại, hiệu ứng nghiệp vụ có bị lặp không?
- Nếu thiếu xác nhận commit, có định danh ổn định để đối soát không?
- Nếu tăng số container hoặc tiến trình, tổng kết nối và tổng lần thử có còn hữu hạn không?

Các điểm gắn với thư viện trong bài được đối chiếu theo tài liệu Docker Compose, SQLAlchemy dòng 2.0, Celery 5.5.3 và PostgreSQL 17 được dẫn ngay tại nội dung tương ứng. Đây là phạm vi tham chiếu để hiểu hành vi, không phải một bộ phiên bản tương thích đã được cài đặt hoặc chạy thử. Các ma trận, ngưỡng và hồ sơ mô phỏng là lựa chọn thiết kế của bài học, không phải mặc định sản phẩm.

## Tài liệu tham khảo

- [Docker: Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)  
  Tra cứu khám phá dịch vụ bằng tên, mạng mặc định và điều xảy ra khi thay container.
- [Docker: Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)  
  Đối chiếu ý nghĩa `depends_on`, `service_healthy` và `service_completed_successfully`, không xem thứ tự khởi tạo là bảo đảm phục hồi trong lúc chạy.
- [SQLAlchemy 2.0: Connection Pooling](https://docs.sqlalchemy.org/en/20/core/pooling.html)  
  Tra cứu vòng đời pool, giới hạn của `pool_pre_ping`, mất kết nối giữa giao dịch và lưu ý về fork.
- [Redis: Key eviction](https://redis.io/docs/latest/develop/reference/eviction/)  
  Tra cứu việc loại bỏ khóa khi đạt giới hạn bộ nhớ để phân biệt cache tái tạo được với dữ liệu bền vững.
- [Celery 5.5.3: Tasks](https://docs.celeryq.dev/en/v5.5.3/userguide/tasks.html)  
  Đối chiếu idempotency, acknowledgment và các giới hạn của `acks_late` trong xử lý tác vụ nền.
- [PostgreSQL 17: Transactions](https://www.postgresql.org/docs/17/tutorial-transactions.html)  
  Tra cứu tính nguyên tử và khả năng nhìn thấy thay đổi đã commit, nền tảng của thiết kế job/outbox trong bài.
