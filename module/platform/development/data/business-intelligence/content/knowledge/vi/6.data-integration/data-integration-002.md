# Lựa chọn nạp toàn bộ, nạp tăng dần và ghi nhận dữ liệu thay đổi

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích sự khác nhau giữa **nạp toàn bộ (full load)**, **nạp tăng dần (incremental load)** và **ghi nhận dữ liệu thay đổi (change data capture – CDC)**.
2. Chọn chiến lược nạp dữ liệu phù hợp với dung lượng nguồn, loại thay đổi, độ mới yêu cầu của báo cáo, chi phí và khả năng của hệ thống nguồn.
3. Thiết kế bước nạp tăng dần với **watermark**, khóa nghiệp vụ, xử lý trùng lặp, cập nhật muộn và thao tác **upsert**.
4. Mô tả cách CDC theo dõi **INSERT, UPDATE, DELETE**, áp dụng thay đổi đúng thứ tự và đồng bộ bảng phục vụ BI.
5. Đề xuất kiểm tra đối soát, khôi phục sau lỗi và lịch cập nhật an toàn cho báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

## 1. Vì sao phải chọn cách nạp dữ liệu?

Trong module **BUSINESS_INTELLIGENCE**, một báo cáo phục vụ quyết định kinh doanh cần số liệu được chuẩn hóa, mô hình dữ liệu tin cậy, bảng tính hoặc dashboard nhất quán và quy trình cập nhật rõ ràng. Để làm được điều đó, nhóm BI phải quyết định **lấy dữ liệu mới từ nguồn bằng cách nào**.

Giả sử doanh nghiệp có bảng đơn hàng trong hệ thống bán hàng:

- Ban đầu có 1 triệu đơn; mỗi ngày phát sinh thêm 10.000 đơn.
- Một số đơn cũ đổi trạng thái, số tiền hoặc địa chỉ giao.
- Một số bản ghi có thể bị hủy theo nghiệp vụ hoặc bị xóa vật lý ở nguồn.
- Dashboard doanh thu cần được cập nhật trước cuộc họp hằng ngày.

Nếu đọc lại toàn bộ 1 triệu đơn sau mỗi lần làm mới, việc triển khai dễ hiểu nhưng có thể tốn chi phí và gây tải nguồn. Nếu chỉ lấy đơn mới theo ngày tạo, báo cáo sẽ bỏ sót sửa đổi đối với đơn cũ. Nếu dùng luồng thay đổi từ nhật ký giao dịch, hệ thống có thể biết cả thao tác thêm, sửa, xóa, nhưng cần quản lý trạng thái luồng và vận hành phức tạp hơn.

Điểm mấu chốt: **full load, incremental load và CDC là những cách nhận biết hoặc lấy thay đổi từ nguồn**. Chúng chưa quyết định toàn bộ cách tính KPI; sau khi nạp vẫn cần xử lý trạng thái đơn, định nghĩa doanh thu, chất lượng dữ liệu, phân quyền và lịch công bố báo cáo.

## 2. Phân biệt ba chiến lược

| Phương án | Ý tưởng | Dữ liệu cần đọc mỗi lần | Xử lý thay đổi bản ghi cũ | Nhận biết xóa vật lý | Điều kiện và chi phí chính |
|---|---|---|---|---|---|
| **Nạp toàn bộ (full load)** | Đọc toàn bộ tập nguồn trong phạm vi xác định, dựng lại dữ liệu đích | Toàn bộ tập hoặc toàn bộ phân vùng đã chọn | Có, vì đọc lại trạng thái hiện tại | Có thể phát hiện nếu đối chiếu tập khóa hoặc thay thế trọn ảnh chụp đúng phạm vi | Đơn giản về logic; tốn đọc/chuyển dữ liệu khi nguồn lớn |
| **Nạp tăng dần (incremental load)** | Chỉ đọc phần mới/thay đổi kể từ mốc đã xử lý | Những dòng khớp điều kiện tăng dần | Có nếu nguồn có tín hiệu cập nhật đáng tin cậy và đích **upsert** | Thường **không** với bản ghi bị xóa vật lý nếu chỉ lọc `updated_at` | Hiệu quả cho nguồn lớn; đòi hỏi mốc tiến độ, khóa và chiến lược xử lý muộn/xóa |
| **CDC (change data capture)** | Thu và phát các sự kiện INSERT/UPDATE/DELETE hoặc tương đương | Luồng thay đổi sau một vị trí đã lưu | Có, tùy cơ chế CDC ghi được thay đổi | Thường có sự kiện DELETE nếu nguồn/connector hỗ trợ và cấu hình đúng | Hỗ trợ đồng bộ trễ thấp; phức tạp về vị trí log, thứ tự, snapshot ban đầu và vận hành |

**CDC là một cách thực hiện nạp tăng dần dựa trên sự kiện thay đổi.** Trong thực tế, cụm “incremental load” thường dùng cho truy vấn theo timestamp, ID, phân vùng hoặc trạng thái; “CDC” thường nhấn mạnh theo dõi sự kiện thay đổi, chẳng hạn qua transaction log. Không nên xem ba nhãn là ba nhóm hoàn toàn tách biệt.

### 2.1. Chọn đúng câu hỏi kinh doanh trước

Đối với bảng giao dịch và báo cáo, hỏi ít nhất:

1. Người dùng cần số liệu mới đến **cuối ngày, mỗi giờ hay vài phút**?
2. Bảng nguồn lớn đến mức nào? Có thể đọc toàn bộ mà không ảnh hưởng giao dịch nghiệp vụ không?
3. Dòng cũ có thể bị sửa không? Trường `updated_at` có được cập nhật với **mọi thay đổi liên quan** không?
4. Nguồn xóa bản ghi **mềm** (đổi `is_deleted`/trạng thái) hay **vật lý** (không còn dòng)?
5. Nguồn có khóa ổn định, chỉ mục, snapshot nhất quán, log CDC hoặc API thay đổi không?
6. Khi nạp lỗi hoặc gián đoạn, cần **nạp lại** bao lâu mà không mất và không đếm trùng dữ liệu?
7. BI cần **trạng thái hiện tại** hay lịch sử mọi phiên bản để phân tích diễn biến?

Không có một phương án tốt nhất cho tất cả bảng. Một hệ thống BI thường dùng **full load cho danh mục nhỏ**, **incremental load cho giao dịch có mốc cập nhật tin cậy** và **CDC cho bảng cần đồng bộ thay đổi đầy đủ với độ trễ thấp**.

## 3. Nạp toàn bộ (full load)

Nạp toàn bộ đọc lại toàn bộ phạm vi nguồn rồi cập nhật dữ liệu đích. Hai cách phổ biến:

- **Thay thế ảnh chụp (replace):** dựng tập dữ liệu mới và thay tập hiện tại sau khi kiểm tra. Thích hợp cho bảng tham chiếu nhỏ hoặc bảng chỉ cần trạng thái hiện tại.
- **Đối chiếu toàn bộ (full comparison):** so sánh khóa và nội dung của snapshot mới với snapshot đang có để xác định thêm/sửa/xóa; có thể giữ lịch sử nếu thiết kế yêu cầu.

Ví dụ: bảng `dim_store` có 80 cửa hàng, mỗi ngày chỉ vài thay đổi về tên/vùng phụ trách. Đọc lại 80 dòng mỗi sáng, chuẩn hóa và **thay phiên bản được công bố** có thể hợp lý hơn vận hành một pipeline CDC riêng.

~~~mermaid
flowchart LR
    A["Nguồn: toàn bộ bảng"] --> B["Đọc snapshot nhất quán"]
    B --> C["Staging"]
    C --> D["Kiểm tra khóa, số dòng, dữ liệu"]
    D --> E["Dựng phiên bản đích mới"]
    E --> F["Chuyển sang phiên bản mới"]
~~~

### Điều kiện để full load an toàn

- **Đọc nhất quán:** nếu nguồn thay đổi trong lúc trích xuất, một lần nạp nhiều trang có thể nhìn thấy trạng thái pha trộn. Nên dùng snapshot/cơ chế nhất quán mà nguồn hỗ trợ.
- **Không xóa đích trước khi xác minh:** nếu làm rỗng bảng rồi tải lỗi giữa chừng, báo cáo có thể hiển thị số thiếu. Hãy nạp vào staging, kiểm tra rồi thay phiên bản công bố một cách nguyên tử khi hạ tầng cho phép.
- **Quản lý phụ thuộc:** khi đổi bảng chiều như vùng/cửa hàng, kiểm tra các fact và KPI đang liên kết bằng khóa ổn định.
- **Hiểu phạm vi:** full load **theo một phân vùng tháng** không phải toàn bộ lịch sử. Việc xóa hoặc sửa dữ liệu ngoài phân vùng đó sẽ không được phát hiện.

**Ưu điểm:** dễ lập luận và tái tạo một ảnh chụp hiện tại; thuận tiện đối soát tổng số dòng/tập khóa. **Giới hạn:** chi phí tỷ lệ với tổng dữ liệu được quét, thời gian nạp kéo dài và nguồn có thể chịu tải lớn.

## 4. Nạp tăng dần (incremental load)

Nạp tăng dần tránh đọc lại dữ liệu không thay đổi. Tuy nhiên, phải định nghĩa **thế nào là thay đổi** và làm sao biết lần trước đã xử lý đến đâu.

### 4.1. Các cách xác định phần tăng dần

| Tín hiệu | Áp dụng khi | Hạn chế |
|---|---|---|
| **ID tăng đơn điệu** | Bảng chỉ chèn mới; ID phản ánh đáng tin vị trí bổ sung | Bỏ sót UPDATE/DELETE; ID cấp trước khi giao dịch commit có thể làm lọt dòng đến muộn |
| **Thời điểm tạo `created_at`** | Chỉ cần các dòng mới; trường được lưu đáng tin và không thay đổi | Không bắt được chỉnh sửa dòng đã tồn tại |
| **Thời điểm sửa `updated_at`** | Mọi sửa đổi quan trọng cập nhật trường này; có khóa dòng | Không thấy xóa vật lý; timestamp có thể trùng, lệch giờ hoặc cập nhật muộn |
| **Phân vùng ngày/tháng** | Nguồn phân vùng và một phạm vi gần đây có thể được xử lý lại | Dữ liệu chỉnh ở phân vùng xa hơn cửa sổ có thể bị bỏ sót |
| **Bảng thay đổi/audit hoặc API delta** | Nguồn cung cấp danh sách dòng thay đổi và mã thao tác | Phụ thuộc tính đầy đủ, giới hạn lưu và thứ tự của nguồn |

**Watermark** là mốc đã xử lý thành công, ví dụ thời điểm sửa cuối cùng, khóa sự kiện kết hợp hoặc một vị trí log. Nó phải phản ánh **tiến độ đã ghi bền vững vào đích**, không chỉ mốc mới nhất mà hệ thống nguồn vừa thấy.

### 4.2. Quy trình tăng dần bằng `updated_at`

Giả sử ta có bảng nguồn `orders` gồm `order_id`, `status`, `net_amount_vnd` và `updated_at`. Bảng đích `bi_orders_current` cần **một dòng hiện hành cho mỗi `order_id`**.

Quy trình minh họa:

1. Đọc **mốc đã hoàn tất** `last_successful_watermark` từ bảng điều khiển pipeline.
2. Chọn **mốc trên** `upper_bound` theo thời gian/phiên bản nguồn đã ổn định để đọc; bảo đảm nguồn hỗ trợ việc xác định nhất quán các thay đổi trước mốc đó.
3. Trích xuất các dòng thay đổi trong khoảng đã xác định. Với trường hợp cho phép, đọc chồng lại một khoảng thời gian nhỏ để bắt thay đổi đến muộn.
4. Tại staging, kiểm tra khóa, kiểu thời gian, phiên bản và loại bỏ các bản trùng do chồng cửa sổ/đọc lại.
5. Dùng **upsert**: `order_id` chưa có thì INSERT, đã có thì UPDATE bằng **phiên bản mới hơn** theo quy tắc đã thống nhất.
6. Kiểm tra số dòng và các tổng đối soát. **Chỉ sau khi dữ liệu đích ghi thành công** mới lưu watermark mới.
7. Ghi run ID, phạm vi truy vấn, số dòng đọc/chèn/sửa/lỗi, giờ kết thúc và trạng thái lần chạy.

~~~mermaid
flowchart TD
    A["Watermark đã hoàn tất"] --> B["Chọn mốc trên ổn định"]
    B --> C["Trích xuất thay đổi vào staging"]
    C --> D["Kiểm tra + khử trùng + chọn phiên bản mới"]
    D --> E["Upsert vào dữ liệu đích"]
    E --> F{"Đối soát và commit thành công?"}
    F -- "Có" --> G["Lưu watermark mới + công bố báo cáo"]
    F -- "Không" --> H["Giữ watermark cũ; sửa lỗi, chạy lại"]
~~~

Ví dụ SQL lấy dữ liệu theo thời điểm sửa:

~~~sql
-- Ví dụ khái niệm; hai giá trị biên phải được truyền an toàn
-- và tính theo cùng quy ước múi giờ / độ chính xác timestamp.
SELECT order_id, status, net_amount_vnd, updated_at
FROM source_orders
WHERE updated_at >= :lower_bound
  AND updated_at <  :upper_bound;
~~~

Nếu dùng khoảng **[lower, upper)**, trường hợp có `updated_at` đúng mốc biên sẽ được xử lý ở lần nạp phù hợp; các lần đọc chồng nhau có thể mang cùng dòng nhưng upsert phải **idempotent** (chạy lại không làm thay đổi kết quả cuối hoặc đếm hai lần). Cần chọn `lower_bound` theo mốc đã xử lý và quy tắc chồng cửa sổ thực tế.

**Cảnh báo:** `updated_at` do ứng dụng tự gán trước khi giao dịch commit có thể không đồng bộ với thời điểm bản ghi trở nên nhìn thấy được. Một giao dịch commit trễ có timestamp nằm **trước mốc đã lưu** có thể bị bỏ qua, ngay cả khi các lần đọc có điểm chốt. Cửa sổ đọc lùi giúp giảm rủi ro nhưng không bảo đảm tuyệt đối nếu độ trễ không được giới hạn; khi yêu cầu không mất thay đổi, cần cơ chế commit sequence/CDC đáng tin hoặc đối soát toàn bộ định kỳ.

### 4.3. Vì sao cần upsert thay vì chỉ append?

Giả sử đơn `O102` đang `PENDING`, sau đó chuyển thành `COMPLETED`. Nếu bảng trạng thái hiện tại chỉ **append** thêm dòng mới mà không có cách chọn phiên bản, một phép SUM hoặc COUNT có thể tính cả phiên bản cũ và mới.

Trong bảng trạng thái hiện tại, dùng khóa `order_id` duy nhất và thay dữ liệu bằng trạng thái mới nhất đã được xác nhận. Nếu mục tiêu là **phân tích lịch sử thay đổi trạng thái**, hãy lưu **bảng sự kiện/phiên bản riêng**, có thời điểm hiệu lực và quy tắc chọn trạng thái tại từng mốc; đừng nhầm bảng lịch sử với bảng hiện hành.

Mẫu giả mã:

~~~text
FOR each changed order in a successfully extracted batch:
    IF order_id does not exist in current target:
        INSERT new order
    ELSE IF incoming source_version is newer:
        UPDATE existing order with incoming values
    ELSE:
        IGNORE duplicate or stale version

COMMIT target changes and checkpoint consistently
~~~

Nếu nguồn không cung cấp `source_version`, có thể áp dụng quy tắc dựa trên `updated_at` và khóa phụ cho trường hợp trùng thời điểm, nhưng phải xác minh quy tắc ấy có phản ánh đúng thứ tự thay đổi. Không thể mặc định đồng hồ máy ứng dụng và timestamp luôn tạo thứ tự tuyệt đối.

### 4.4. Bài toán xóa và dữ liệu đến muộn

Với **xóa mềm** (ví dụ `is_deleted = true` hoặc `status = 'CANCELLED'`), incremental theo `updated_at` có thể lấy được thay đổi **nếu** thao tác xóa mềm thực sự sửa timestamp. Đích có thể giữ bản ghi đánh dấu xóa để truy vết, rồi loại khỏi KPI theo quy tắc nghiệp vụ.

Với **xóa vật lý**, dòng không còn trong bảng nguồn nên truy vấn `WHERE updated_at ...` sẽ **không trả ra dấu vết gì**. Các lựa chọn gồm:

- Dùng CDC/audit log có sự kiện DELETE.
- Thêm cơ chế xóa mềm ở hệ thống nguồn khi nghiệp vụ cho phép.
- Định kỳ so sánh tập khóa toàn bộ hoặc các phân vùng có thể xóa với snapshot nguồn.
- Duy trì danh sách tombstone/mã đã xóa và áp dụng vào dữ liệu đích.

Một báo cáo tính sai vì còn bản ghi đã xóa có thể không được phát hiện nếu chỉ so sánh **số dòng mới nhận**. Cần kiểm tra chênh lệch tập khóa và tổng nghiệp vụ trên mẫu hoặc toàn phạm vi phù hợp.

## 5. CDC – ghi nhận dữ liệu thay đổi từ nguồn

**CDC (Change Data Capture)** thu các thao tác làm thay đổi dữ liệu (thêm, sửa, xóa) để hệ thống khác cập nhật theo. CDC có thể được triển khai theo nhiều cách:

| Cơ chế | Cách hoạt động | Ưu điểm | Giới hạn cần kiểm soát |
|---|---|---|---|
| **Đọc transaction log (log-based CDC)** | Đọc luồng thay đổi đã commit từ log của CSDL | Thường nắm được INSERT/UPDATE/DELETE và thứ tự giao dịch với độ trễ thấp | Cần quyền, cấu hình, vị trí log, thời hạn lưu, xử lý thay đổi cấu trúc |
| **Trigger + bảng audit** | Trigger ghi sự kiện vào bảng theo dõi khi nguồn đổi | Có thể chủ động chọn trường và ngữ cảnh cần lưu | Tăng công việc trên nguồn; trigger lỗi/cấu hình thiếu có thể làm mất sự kiện |
| **Ứng dụng phát sự kiện / outbox** | Ứng dụng ghi sự kiện miền nghiệp vụ kèm giao dịch, hệ thống khác đọc | Gắn ý nghĩa nghiệp vụ rõ, hỗ trợ tích hợp event-driven | Phải thiết kế tính nhất quán giữa giao dịch và sự kiện; sự kiện có thể khác thay đổi bảng thô |
| **So sánh snapshot (diff)** | So hai ảnh chụp để suy ra dòng thêm/sửa/mất | Dùng được khi không có log thay đổi | Phải quét/so toàn bộ phạm vi; khó biết thứ tự và các thay đổi trung gian |

**CDC không đồng nghĩa với streaming tức thời tuyệt đối.** Sự kiện có thể đến chậm vì nguồn, connector, hàng đợi, mạng hoặc job xử lý. Cần đo độ trễ thực tế từ **nguồn commit → nhận sự kiện → áp dụng vào đích → báo cáo công bố**.

### 5.1. Nội dung một sự kiện CDC

Một cấu trúc minh họa:

~~~json
{
  "source": "OMS.orders",
  "operation": "UPDATE",
  "key": {"order_id": "O102"},
  "after": {"status": "COMPLETED", "net_amount_vnd": 700000},
  "commit_time": "2026-11-10T09:05:00+07:00",
  "transaction_id": "tx-204",
  "source_position": "lsn-000204"
}
~~~

Các trường trên là **ví dụ khái niệm**, không phải định dạng chuẩn bắt buộc. Tùy connector, sự kiện có thể chứa giá trị trước/sau (`before`/`after`), chỉ chứa trường bị đổi hoặc chỉ chứa khóa; `source_position` có thể là LSN, offset hay một dạng định danh khác. Một thay đổi được xem là đáng tin cậy khi cơ chế nguồn xác nhận **đã commit** và người tiêu thụ biết cách lưu tiến độ xử lý.

### 5.2. Áp dụng các loại sự kiện

| Thao tác | Đích trạng thái hiện tại | Nếu cần lưu lịch sử |
|---|---|---|
| INSERT | Thêm dòng mới theo khóa nguồn | Ghi sự kiện/phiên bản tạo mới |
| UPDATE | Cập nhật dòng theo **phiên bản/độ mới** đã được xác minh | Kết thúc phiên bản trước, tạo phiên bản mới hoặc lưu event |
| DELETE | Xóa dòng hiện hành hoặc đánh dấu đã xóa theo chính sách | Lưu tombstone/sự kiện xóa để có thể giải thích lịch sử |

Trong luồng thực tế, cần bảo toàn **thứ tự các thay đổi cùng khóa**, nhận diện sự kiện đã xử lý và tránh một UPDATE cũ tái tạo dòng vừa bị DELETE. Nếu connector hoặc hạ tầng có thể gửi lại sự kiện, người tiêu thụ phải được thiết kế để áp dụng lại **không làm sai kết quả**.

**Exactly-once** cần được hiểu theo ranh giới hệ thống: một nền tảng có thể hỗ trợ xử lý đúng một lần trong một phần pipeline, nhưng không tự đảm bảo ghi cuối cùng vào mọi cơ sở dữ liệu hoặc dashboard. Cách triển khai thực tế thường kết hợp **at-least-once delivery + idempotent apply + checkpoint bền vững**; muốn bảo đảm mạnh hơn phải xem giao dịch và cơ chế của nguồn–đích cụ thể.

### 5.3. Snapshot ban đầu và tiếp nối thay đổi

Khi bắt đầu CDC cho bảng đã có dữ liệu, chỉ nghe sự kiện mới sẽ **thiếu toàn bộ bản ghi tồn tại trước đó**. Một quy trình khởi tạo thường gồm:

1. Xác định **mốc log/commit** có thể tiếp nối và khả năng lưu log đủ lâu.
2. Chụp **snapshot ban đầu nhất quán** của bảng nguồn.
3. Đọc/đệm các thay đổi phát sinh trong thời gian snapshot theo cơ chế connector hỗ trợ.
4. Áp dụng snapshot và thay đổi đúng thứ tự, khử trùng bản ghi trùng ranh giới.
5. Xác nhận đích khớp nguồn tại một điểm kiểm tra, rồi chuyển sang cập nhật liên tục.

Nếu chụp snapshot xong mới bắt đầu đọc log mà không có mốc nối tiếp, những thay đổi diễn ra giữa hai bước có thể **bị mất**. Ngược lại, nếu đọc chồng nhưng không khử trùng, có thể áp dụng sự kiện nhiều lần.

### 5.4. Những giới hạn cần hỏi trước khi chọn CDC

- CSDL nguồn/phiên bản triển khai có cho đọc log và nhận sự kiện DELETE không?
- Log chỉ giữ trong bao lâu? Nếu consumer dừng lâu hơn thời hạn lưu log, có cần snapshot lại không?
- Connector xử lý đổi schema, thay khóa, các giao dịch lớn và sự kiện đến muộn như thế nào?
- Một giao dịch gồm nhiều bảng cần được áp dụng nhất quán tới đâu để KPI không thấy trạng thái nửa chừng?
- Nguồn có dữ liệu nhạy cảm không? CDC có đang phát trường không được phép sao chép hay không?
- Ai chịu trách nhiệm theo dõi lag, lỗi, dung lượng hàng đợi, retry và khởi tạo lại?

## 6. Tình huống số liệu: thêm, sửa và xóa một đơn hàng

Xét hệ thống quản lý đơn hàng giả định; đây là **dữ liệu học tập độc lập**, không phải số liệu doanh nghiệp thật. Mục tiêu là giữ bảng `bi_orders_current` phản ánh **trạng thái hiện tại tại thời điểm chốt**, rồi tính KPI **tổng giá trị đơn COMPLETED**. Tất cả thời gian theo múi giờ **Asia/Ho_Chi_Minh (UTC+07:00)**; đơn vị tiền là **VND**.

### 6.1. Ảnh chụp lúc 08:00 ngày 10/11/2026

| order_id | status | net_amount_vnd | updated_at |
|---|---|---:|---|
| O101 | COMPLETED | 1.000.000 | 10/11 07:00 |
| O102 | PENDING | 700.000 | 10/11 07:10 |
| O103 | COMPLETED | 500.000 | 10/11 07:30 |

**KPI ban đầu** = 1.000.000 + 500.000 = **1.500.000 VND**. Dòng PENDING chưa đóng góp vào KPI theo định nghĩa của ví dụ.

### 6.2. Những thay đổi đã commit sau 08:00

| Thời điểm | Thao tác | order_id | Nội dung thay đổi |
|---|---|---|---|
| 09:05 | UPDATE | O102 | Chuyển PENDING → COMPLETED; tiền vẫn 700.000 |
| 09:10 | INSERT | O104 | Đơn mới COMPLETED; 1.200.000 |
| 09:12 | UPDATE | O101 | Điều chỉnh giá trị hiện hành 1.000.000 → 900.000 |
| 09:15 | DELETE | O103 | Dòng bị **xóa vật lý** khỏi bảng nguồn |

Mốc xem báo cáo tiếp theo là **10:00 ngày 10/11/2026**, sau khi các thay đổi trên đã commit và pipeline hoàn tất.

**Trạng thái đích đúng:**

| order_id | status | net_amount_vnd | Có trong bảng hiện hành? |
|---|---|---:|---|
| O101 | COMPLETED | 900.000 | Có |
| O102 | COMPLETED | 700.000 | Có |
| O103 | — | — | Không |
| O104 | COMPLETED | 1.200.000 | Có |

Do đó:

~~~text
Tổng đơn COMPLETED ban đầu = 1.000.000 + 500.000
                           = 1.500.000 VND

Tổng đúng sau thay đổi     = 900.000 + 700.000 + 1.200.000
                           = 2.800.000 VND

Độ chênh KPI                = +1.300.000 VND
~~~

Lưu ý: đây là **KPI của trạng thái hiện hành**. Nếu bài toán cần “doanh thu đã hạch toán trong kỳ” hay lịch sử hoàn tiền, phải thiết kế bảng sự kiện và quy tắc kế toán khác; không thể mặc nhiên lấy tổng đơn COMPLETED ở trạng thái hiện tại làm doanh thu tài chính.

### 6.3. Ba cách nạp và hậu quả

| Phương án | Cách cập nhật | Kết quả nếu triển khai đúng | Rủi ro quan trọng |
|---|---|---|---|
| **Full load** | Đọc lại cả bảng nguồn tại 10:00 và thay đích sau khi đối soát | Có O101, O102, O104; KPI **2.800.000** | Chi phí đọc toàn bộ; cần snapshot nhất quán |
| **Incremental theo `updated_at`** | Nhận sửa O101, O102 và thêm O104; upsert theo khóa | Nếu không có tín hiệu xóa, O103 vẫn còn; KPI **3.300.000** (*sai*) | Không bắt được DELETE vật lý |
| **CDC có sự kiện DELETE** | Phát UPDATE O102, INSERT O104, UPDATE O101 và DELETE O103; áp dụng đúng thứ tự | Có O101, O102, O104; KPI **2.800.000** | Cần xử lý replay, thứ tự sự kiện, checkpoint và log retention |

Nếu incremental có bổ sung **xóa mềm, bảng tombstone hoặc đối chiếu tập khóa toàn bộ**, nó cũng có thể cho kết quả đúng **2.800.000 VND**. Ngược lại, CDC cấu hình lỗi, bỏ qua DELETE hoặc áp dụng thiếu sự kiện vẫn có thể cho kết quả sai. **Chiến lược chỉ là cơ chế; chất lượng phụ thuộc vào thiết kế và kiểm chứng.**

## 7. Ma trận lựa chọn cho hệ thống BI

| Bối cảnh | Cách thường phù hợp | Điều phải kiểm chứng |
|---|---|---|
| Danh mục 100–1.000 dòng, cập nhật mỗi ngày | **Full load** | Đọc nhất quán và thay phiên bản đích an toàn |
| Hàng triệu đơn, chủ yếu thêm mới, chỉ cần báo cáo hằng đêm | **Incremental** theo mốc nguồn ổn định | Cập nhật đơn cũ, xóa, mốc thời gian và đối soát |
| Nhiều cập nhật/xóa vật lý, cần dashboard mới trong vài phút | **CDC** | Đủ quyền/log, DELETE, độ trễ, chi phí và khả năng phục hồi |
| Dữ liệu phân vùng theo tháng, chỉ tháng gần đây thường sửa | **Nạp lại phân vùng gần đây** + kiểm tra lịch sử | Thay đổi muộn ngoài cửa sổ cần cơ chế xử lý |
| Hệ thống nguồn không có log/timestamp sửa đáng tin | **Full snapshot + diff** theo lịch hoặc thay đổi thiết kế nguồn | Chi phí quét, trường hợp đổi khóa, lịch sử cần giữ |
| Cần dựng lại một bảng đã bị hỏng hoặc đối soát định kỳ | **Full rebuild/reconciliation** ngay cả khi thường ngày dùng incremental/CDC | Khả năng phát lại lịch sử, nhất quán dữ liệu và kế hoạch chuyển đổi |

### Cây quyết định ngắn

~~~mermaid
flowchart TD
    A["Bảng nguồn và SLA báo cáo"] --> B{"Bảng nhỏ, đọc toàn bộ an toàn?"}
    B -- "Có" --> C["Ưu tiên full load đơn giản"]
    B -- "Không" --> D{"Có cập nhật và xóa cần đồng bộ?"}
    D -- "Chỉ thêm mới" --> E["Incremental theo mốc ổn định"]
    D -- "Có sửa/xóa" --> F{"Nguồn hỗ trợ log/CDC tin cậy?"}
    F -- "Có" --> G["Đánh giá CDC với yêu cầu độ trễ"]
    F -- "Không" --> H["Incremental + soft delete / snapshot diff / đối soát"]
    C --> I["Kiểm tra, công bố, giám sát"]
    E --> I
    G --> I
    H --> I
~~~

Khi chọn, cần cân bằng **độ mới (freshness)**, **độ đúng (correctness)**, **khả năng khôi phục**, **tác động lên nguồn**, **chi phí vận hành** và **mức phức tạp mà đội ngũ có thể duy trì**. Chẳng hạn, yêu cầu báo cáo hằng ngày thường chưa đủ lý do để triển khai CDC phức tạp nếu incremental có kiểm soát đã đáp ứng cả sửa/xóa và kiểm tra đối soát.

## 8. Thiết kế pipeline nạp an toàn

Một pipeline phục vụ BI nên phân biệt **dữ liệu đã trích xuất**, **dữ liệu đã ghi vào đích** và **phiên bản đã công bố cho người dùng**.

| Khâu | Cần ghi hoặc kiểm tra | Ví dụ |
|---|---|---|
| Nguồn | Hệ thống, bảng, grain, khóa chính, múi giờ, quyền và thời gian giữ dữ liệu | `OMS.orders`, khóa `order_id` |
| Tiến độ | Watermark/offset/LSN đã hoàn tất, phạm vi từ–đến, run ID | `last_committed_offset` hoặc `updated_at` đã xác nhận |
| Trích xuất | Số dòng/sự kiện đọc, số trùng, lô thất bại, phạm vi kỳ | 120 INSERT, 40 UPDATE, 3 DELETE |
| Chất lượng | Khóa NULL/trùng, trạng thái hợp lệ, tổng theo nguồn, số xóa | Không nhân dòng do JOIN, không bỏ sót DELETE |
| Áp dụng | Upsert/tombstone có phiên bản, tính idempotent, xử lý transaction | Một khóa chỉ có một trạng thái hiện hành |
| Công bố | Version/snapshot của bảng báo cáo, mốc dữ liệu, trạng thái hoàn tất | Chỉ chuyển dashboard sang dữ liệu mới sau khi kiểm tra |
| Theo dõi | Lag, lỗi, retry, số dòng bất thường, lệch đối soát | Cảnh báo khi mốc dữ liệu cũ hơn SLA |

### 8.1. Kiểm soát mốc và giao dịch

- **Không đẩy watermark tiến trước dữ liệu đích.** Nếu nguồn đã đọc đến 10:00 nhưng đích lỗi lúc ghi, cập nhật checkpoint sớm sẽ khiến lần chạy sau bỏ qua sự kiện.
- **Tái chạy phải an toàn.** Cần khóa duy nhất, upsert, logic chọn phiên bản và ghi trạng thái đã xử lý để không nhân dữ liệu khi job retry.
- **Chọn mốc theo nguồn.** Đồng hồ máy BI khác đồng hồ nguồn có thể làm rơi bản ghi khi cắt theo thời gian. Với CDC, dùng vị trí commit/offset do nguồn cung cấp.
- **Giữ thứ tự cập nhật cùng khóa.** Khi nhiều worker chạy song song, một bản cập nhật cũ không được ghi đè bản mới.
- **Công bố phiên bản hoàn chỉnh.** Nếu bảng fact và dimension phải cùng kỳ dữ liệu, hãy có cơ chế snapshot/version hoặc điểm kiểm tra chung để dashboard không đọc dữ liệu nửa chừng.

### 8.2. Đối soát sau mỗi lần nạp

Không thể chỉ kiểm tra “job thành công”. Tùy loại bảng, nên:

1. So số dòng hoặc số khóa **mới/sửa/xóa** theo lô và so với nguồn khi có thể.
2. Kiểm tra **tính duy nhất** của khóa hiện hành và tính hợp lệ của giá trị quan trọng.
3. So tổng KPI hoặc tổng số tiền tại cùng thời điểm và cùng phạm vi trên nguồn/đích; xử lý khác biệt do quy tắc chốt dữ liệu trước khi kết luận.
4. Kiểm tra **độ mới**: nguồn commit cuối, sự kiện cuối đã nhận, mốc đã áp dụng và giờ báo cáo công bố.
5. Định kỳ chạy **full reconciliation** cho tập khóa hoặc tổng theo phân vùng để phát hiện sai lệch tích lũy mà incremental/CDC có thể đã bỏ sót.

Với dữ liệu nhạy cảm, metadata và log chỉ nên lưu khóa kỹ thuật hoặc thông tin cần thiết; tránh sao chép mật khẩu/token hay dữ liệu cá nhân vào log.

### 8.3. Xử lý lỗi và hồi phục

| Lỗi | Cách phát hiện | Hướng xử lý |
|---|---|---|
| Job ngắt giữa lúc upsert | Checkpoint chưa chuyển, một phần dữ liệu đích đã đổi | Chạy lại lô bằng upsert idempotent; nếu cần, rollback hoặc nạp staging rồi commit |
| CDC consumer ngừng quá thời hạn giữ log | Offset cũ không còn đọc được | Xác minh phạm vi thiếu, tạo lại snapshot nhất quán và nối luồng ở mốc mới |
| Dữ liệu đến muộn ngoài cửa sổ incremental | Chênh lệch khi full reconciliation | Mở lại phân vùng, truy xuất theo phiên bản nguồn hoặc thiết kế CDC/audit |
| Cột nguồn đổi kiểu/tên | Lỗi schema, kiểm tra chuyển đổi thất bại | Dừng công bố phần bị ảnh hưởng, sửa mapping, kiểm thử và phát hành phiên bản |
| DELETE bị bỏ qua | Đích còn khóa không có ở nguồn | Dùng tombstone/CDC DELETE hoặc so tập khóa để đồng bộ xóa |
| Sự kiện đến đảo thứ tự hoặc bị gửi lặp | Version/offset không tăng theo khóa | Kiểm tra version và loại bản cũ; replay theo thứ tự phù hợp |

Không nên tự động coi mọi thay đổi schema là tương thích. Khi cột tiền chuyển từ đồng sang nghìn đồng hoặc ý nghĩa trạng thái đổi, nạp thành công về mặt kỹ thuật vẫn có thể làm KPI sai nghiêm trọng.

## 9. Gắn chiến lược nạp với mô hình dữ liệu và dashboard

Chọn cách nạp là quyết định ở **lớp tích hợp dữ liệu**; mô hình BI và công cụ hiển thị có yêu cầu riêng.

| Lớp | Trách nhiệm | Điểm cần nhớ |
|---|---|---|
| **Extract/CDC** | Lấy snapshot hay thay đổi từ nguồn; lưu tiến độ | Bắt đủ INSERT/UPDATE/DELETE theo SLA |
| **Staging/warehouse** | Khử trùng, chuẩn hóa, upsert hoặc lưu lịch sử, kiểm thử | Giữ khóa và phiên bản nguồn, không nhân bản fact |
| **Semantic model/KPI** | Định nghĩa doanh thu, số đơn, tỷ lệ và chiều phân tích | KPI có thể cần tính lại khi đơn sửa/hủy hoặc khi dữ liệu lịch sử đến muộn |
| **Excel / Power BI / Tableau / Looker** | Làm mới mô hình/nguồn dữ liệu và trình bày báo cáo | Lịch refresh dashboard không thể nhanh hơn phần dữ liệu đầu nguồn sẵn sàng; hiển thị thời điểm dữ liệu đã chốt |

Ví dụ, pipeline CDC cập nhật kho dữ liệu lúc 08:05 nhưng semantic model của dashboard chỉ refresh lúc 12:00 thì **người dùng vẫn xem số cũ** đến khi refresh thành công. Ngược lại, dashboard làm mới mỗi 5 phút không tự bảo đảm “real time” nếu nguồn chỉ trích xuất mỗi ngày.

Với báo cáo doanh thu, nếu đơn đã hoàn tất rồi bị hủy hoặc điều chỉnh, cần xác nhận **kỳ ghi nhận nghiệp vụ**: tính lại kỳ cũ, tạo sự kiện điều chỉnh trong kỳ hiện tại hay lưu hai thước đo khác nhau. Kỹ thuật nạp đúng không thay thế quyết định định nghĩa KPI.

## 10. Bài thực hành: thiết kế kế hoạch nạp cho một hệ thống bán hàng

Giả sử một nhóm BI vận hành ba bảng nguồn:

| Bảng | Quy mô và thay đổi | Nhu cầu BI |
|---|---|---|
| `store_catalog` | 120 dòng; đổi tên hoặc vùng vài lần mỗi tháng | Cập nhật trước 07:30 hằng ngày |
| `orders` | 5 triệu dòng; thêm 30.000 dòng/ngày; một số đơn cũ sửa trạng thái; có `updated_at` nhưng đôi khi xóa vật lý | KPI đơn đã hoàn tất trước 08:00 hằng ngày |
| `inventory_current` | 200.000 dòng; cập nhật và xóa dòng thường xuyên; CSDL có log CDC | Cảnh báo tồn kho gần thời gian thực, mục tiêu chậm không quá 10 phút |

Nguồn dữ liệu và mọi thông số là **giả định học tập**. Chưa có cam kết độ tin cậy của `updated_at`, thời hạn giữ log hay thời gian chạy thực tế.

**Yêu cầu người học:**

1. Chọn full, incremental hoặc CDC cho từng bảng và giải thích dựa trên kích thước, loại thay đổi, dữ liệu xóa và độ mới báo cáo.
2. Với `orders`, nêu một cách **không bỏ sót xóa vật lý** dù dùng `updated_at` cho phần sửa.
3. Viết các bước cần có để cập nhật watermark an toàn khi job có thể thất bại và chạy lại.
4. Với `inventory_current`, giải thích vì sao CDC cần snapshot ban đầu và xử lý sự kiện DELETE.
5. Dựa vào bảng đơn O101–O104 ở mục 6, tính KPI đúng lúc 10:00 và KPI sai nếu không xóa O103 khỏi đích.
6. Đề xuất **ba phép kiểm tra** và **hai trường metadata** để chứng minh báo cáo lấy đủ dữ liệu.

### Gợi ý tự đối chiếu

- `store_catalog`: **full load** có staging/kiểm tra rồi thay phiên bản do quy mô nhỏ, yêu cầu làm mới theo ngày. `orders`: có thể dùng **incremental theo `updated_at` + soft delete/tombstone hoặc đối chiếu tập khóa**; nếu thiếu cơ chế xóa đáng tin và bảng rất lớn, cân nhắc thêm CDC. `inventory_current`: **CDC** phù hợp với nhiều sửa/xóa và SLA 10 phút nếu nguồn và vận hành đáp ứng được.
- Với `orders`, một lựa chọn là thêm **bảng sự kiện xóa** tại nguồn và áp dụng các mã đã xóa vào đích; hoặc định kỳ so sánh tập khóa để phát hiện dòng biến mất. Chỉ `updated_at` của các dòng còn tồn tại không đủ.
- Watermark mới chỉ được lưu khi **lô đã áp dụng và đối soát thành công**. Lần chạy lại phải chọn trùng an toàn, dùng khóa và version để không nhân dòng.
- CDC cần snapshot ban đầu để có các dòng đã tồn tại trước khi bật luồng; DELETE phải xóa/đánh dấu đúng bản ghi trong đích, đồng thời tránh UPDATE cũ làm xuất hiện lại bản ghi vừa xóa.
- KPI đúng = **2.800.000 VND**; không xóa O103 thì KPI sai = **3.300.000 VND**, chênh **+500.000 VND**.
- Các phép kiểm tra có thể là: khóa `order_id` hiện hành không trùng; so số lần INSERT/UPDATE/DELETE hoặc tập khóa; đối soát tổng tiền/đơn cùng kỳ và cùng snapshot. Metadata có thể gồm `source_cutoff_at`, `last_successful_watermark` (hoặc offset) và `published_at` để người dùng phân biệt mốc nguồn với thời điểm dashboard công bố.

## Ghi nhớ

**Full load** ưu tiên tính đơn giản khi dữ liệu đủ nhỏ hoặc cần dựng lại ảnh chụp toàn phạm vi. **Incremental load** giảm chi phí bằng cách chỉ lấy phần mới/thay đổi nhưng phải quản lý watermark, upsert, dữ liệu đến muộn và xóa. **CDC** theo dõi luồng thay đổi, thường có khả năng nhận cả INSERT, UPDATE và DELETE để đáp ứng độ trễ thấp hơn, đổi lại là yêu cầu vận hành và phục hồi cao hơn. Bất kể phương án nào, kết quả BI chỉ đáng tin khi có **định nghĩa KPI rõ, khả năng chạy lại, đối soát và dấu thời gian cập nhật** từ nguồn đến dashboard.
