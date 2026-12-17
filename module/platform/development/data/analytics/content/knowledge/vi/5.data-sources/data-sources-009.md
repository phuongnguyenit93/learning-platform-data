# Phân biệt thời điểm xảy ra và thời điểm ghi nhận sự kiện khi quy đổi múi giờ

## Mục tiêu học tập

Trong phân tích dữ liệu sản phẩm, **một sự kiện có thể xảy ra vào một ngày nhưng chỉ được hệ thống ghi nhận vào ngày khác**. Nếu dùng sai cột thời gian hoặc chuyển múi giờ sai thứ tự, biểu đồ theo ngày, tỷ lệ chuyển đổi, cohort, báo cáo doanh thu và kết quả thử nghiệm có thể lệch dù câu lệnh SQL vẫn chạy thành công.

Sau bài học, bạn có thể:

1. Phân biệt **thời điểm sự kiện xảy ra (event time)**, thời điểm máy chủ tiếp nhận, thời điểm dữ liệu được ghi vào kho (**ingestion/recorded time**) và thời điểm xử lý.
2. Giải thích vì sao **múi giờ** và **độ trễ ghi nhận** là hai vấn đề riêng, nhưng cùng ảnh hưởng đến cách tính ngày của sự kiện.
3. Quy đổi đúng một thời điểm tuyệt đối sang ngày/giờ theo múi giờ kinh doanh, kể cả những tình huống giáp nửa đêm và đổi giờ mùa hè (DST).
4. Chọn đúng cột thời gian khi tính KPI hành vi, đo độ trễ pipeline, lập báo cáo “dữ liệu nhận trong ngày” hoặc tái hiện báo cáo ở một thời điểm chốt dữ liệu.
5. Áp dụng kiểm tra chất lượng thời gian bằng SQL và Python, xác định cửa sổ dữ liệu đủ trưởng thành và công bố giới hạn của kết luận.

Bài học thuộc chương **Nguồn dữ liệu** của **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng SQL, Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Trước các bước thống kê này, ta phải hiểu **dấu thời gian đến từ đâu và biểu diễn điều gì**.

## 1. Một sự kiện có thể có nhiều thời điểm hợp lệ

Giả sử người dùng nhấn “Xác nhận đặt chỗ” lúc **23:58 ngày 30/11/2026**, theo giờ Việt Nam. Điện thoại tạm mất kết nối; hệ thống phân tích nhận được bản ghi lúc **00:06 ngày 01/12/2026**, cũng theo giờ Việt Nam.

Hai thời điểm đều đúng, nhưng trả lời **hai câu hỏi khác nhau**:

- **Sự kiện xảy ra lúc nào?** Người dùng thao tác lúc 23:58 ngày 30/11.
- **Hệ thống ghi nhận sự kiện lúc nào?** Pipeline nhận/lưu bản ghi lúc 00:06 ngày 01/12.

Nếu vẽ số lượt thao tác **thực sự diễn ra trong tháng 11**, sự kiện này thuộc **tháng 11**. Nếu vẽ số bản ghi **mới được nạp vào hệ thống trong tháng 12**, nó thuộc **tháng 12**. Không có mâu thuẫn: hai biểu đồ dùng **hai định nghĩa thời gian**.

### 1.1. Các dấu thời gian thường gặp

| Tên khái niệm | Tên cột thường thấy | Ý nghĩa | Câu hỏi phù hợp |
|---|---|---|---|
| **Event time – thời điểm xảy ra** | `occurred_at`, `event_time`, đôi khi `client_timestamp` | Thời điểm hoạt động nghiệp vụ thực sự xảy ra, theo nguồn được xác nhận. | “Người dùng thao tác vào ngày nào?” |
| **Client-generated time – thời điểm máy khách tạo bản ghi** | `client_recorded_at`, `device_time` | Đồng hồ trên thiết bị khi SDK tạo dấu thời gian; có thể lệch giờ. | “SDK báo đã ghi nhận sự kiện lúc nào?” |
| **Received time – thời điểm tiếp nhận** | `received_at`, `server_received_at` | Máy chủ hoặc API đầu tiên nhận thông điệp. | “Dữ liệu mất bao lâu để đến máy chủ?” |
| **Ingestion time – thời điểm nhập kho** | `ingested_at`, `warehouse_loaded_at` | Hệ thống nạp bản ghi vào tầng lưu trữ/warehouse. | “Ngày nào kho dữ liệu nhận thêm bản ghi?” |
| **Processing time – thời điểm xử lý** | `processed_at`, `transformed_at` | Tác vụ xử lý, chuẩn hóa hoặc tổng hợp bản ghi. | “Bảng phân tích được tính lúc nào?” |
| **Business-effective time – thời điểm có hiệu lực nghiệp vụ** | `effective_at`, `completed_at` | Lúc trạng thái nghiệp vụ có hiệu lực, có thể khác thời điểm bấm nút hoặc lúc ghi log. | “Đơn được xem là hoàn tất vào lúc nào?” |

**Tên cột không bảo đảm ngữ nghĩa.** Ở hệ thống A, `created_at` là lúc người dùng tạo đối tượng; ở hệ thống B, nó là lúc bản ghi được lưu vào cơ sở dữ liệu. `recorded_at` có nơi chỉ thời điểm SDK trên điện thoại ghi sự kiện, có nơi chỉ thời điểm máy chủ nhận sự kiện. Khi lập kế hoạch phân tích, phải xác nhận **định nghĩa từ chủ sở hữu nguồn và đường đi dữ liệu**.

Một luồng đơn giản có thể là:

```mermaid
flowchart LR
    A["Người dùng thao tác\n(event occurred)"] --> B["SDK tạo thông điệp\n(client recorded)"]
    B --> C["Máy chủ nhận\n(received)"]
    C --> D["Kho dữ liệu nhận\n(ingested)"]
    D --> E["ETL tổng hợp\n(processed)"]
    E --> F["Dashboard / phân tích"]
```

Mỗi mốc có thể nằm ở **ngày khác nhau theo cùng một múi giờ**. Sự kiện được gửi theo lô, retry, offline, backfill hoặc xử lý lại càng làm khoảng cách giữa các mốc lớn hơn.

### 1.2. “Thời điểm xảy ra” phải gắn với sự kiện nghiệp vụ cụ thể

Trong đặt chỗ, các hành động sau là những sự kiện khác nhau:

- Người dùng nhấn nút “Đặt chỗ”: `booking_submitted_at`.
- Hệ thống chấp nhận yêu cầu: `booking_accepted_at`.
- Thanh toán hoàn tất: `payment_completed_at`.
- Đơn được chốt trạng thái nghiệp vụ: `booking_completed_at`.
- Sự kiện được chuyển vào kho: `ingested_at`.

Không được lấy `booking_submitted_at` thay cho `booking_completed_at` nếu KPI yêu cầu **đơn hoàn tất**. Cũng không được lấy `ingested_at` làm ngày giao dịch nếu KPI được định nghĩa theo **thời điểm hoàn tất nghiệp vụ**, trừ khi chính sách nghiệp vụ quy định khác.

## 2. Múi giờ: một thời điểm tuyệt đối, nhiều cách hiển thị

### 2.1. Phân biệt instant, offset, múi giờ và ngày lịch

**Instant** là một thời điểm cụ thể trên trục thời gian. Các chuỗi dưới đây biểu diễn **cùng một instant**:

```text
2026-11-30T16:58:00Z        (UTC)
2026-11-30T23:58:00+07:00   (UTC+07:00; giờ Việt Nam)
```

Ký hiệu `Z` nghĩa là UTC+00:00. `+07:00` là **độ lệch so với UTC** tại thời điểm biểu diễn. Quy đổi múi giờ **không làm thời điểm sự kiện thay đổi**; nó chỉ đổi cách trình bày ngày/giờ địa phương.

Cần phân biệt:

- **UTC:** Chuẩn thời gian tiện cho lưu trữ và so sánh mốc tuyệt đối.
- **UTC offset:** Khoảng cách so với UTC tại một thời điểm, ví dụ `+07:00` hoặc `-04:00`.
- **Múi giờ theo vùng (IANA time zone):** Tên như `Asia/Ho_Chi_Minh` hoặc `America/New_York`, chứa quy tắc lịch sử và thay đổi offset theo ngày.
- **Ngày lịch địa phương:** Ngày `YYYY-MM-DD` sau khi biểu diễn instant theo múi giờ kinh doanh; nó không phải một instant đầy đủ.

Nên **lưu trữ thời điểm tuyệt đối bằng UTC hoặc kiểu timestamp có thông tin múi giờ**, đồng thời lưu quy tắc múi giờ nghiệp vụ ở cấu hình/metadata. Đối với hệ thống có nhiều quốc gia hoặc vùng có DST, **không thay thế tên múi giờ IANA bằng một offset cố định**.

### 2.2. Vì sao phải chuyển múi giờ trước khi lấy ngày?

Ví dụ một sự kiện có thời điểm UTC là `2026-11-30 17:02:00Z`:

| Cách xem | Ngày giờ kết quả | Ngày dùng để nhóm |
|---|---|---|
| Giờ UTC | 30/11/2026 17:02 | **30/11** |
| Giờ Việt Nam (`Asia/Ho_Chi_Minh`) | 01/12/2026 00:02 | **01/12** |

Nếu làm `DATE(occurred_at)` theo UTC rồi mới gắn nhãn “giờ Việt Nam”, bản ghi bị xếp sai ngày. **Thứ tự đúng:** xác định instant → chuyển sang múi giờ kinh doanh → lấy ngày/tuần/tháng địa phương.

Với một sự kiện phát sinh trước nửa đêm tại Việt Nam, việc dùng **ngày của `ingested_at`** có thể cũng đẩy sự kiện sang ngày hôm sau, nhưng đó là **một lỗi khác**. Hai sai lệch có thể cộng dồn hoặc triệt tiêu ngẫu nhiên; chỉ nhìn tổng ngày không đủ chứng minh phép quy đổi đúng.

### 2.3. Timestamp không có múi giờ cần được diễn giải có căn cứ

Giả sử trường `2026-12-01 00:02:00` **không có offset**. Chỉ từ chuỗi này không thể biết đó là 00:02 UTC hay 00:02 tại Việt Nam.

| Diễn giải đầu vào | Instant UTC tương ứng |
|---|---|
| `2026-12-01 00:02` được định nghĩa là **giờ Việt Nam** | `2026-11-30 17:02Z` |
| `2026-12-01 00:02` được định nghĩa là **UTC** | `2026-12-01 00:02Z` |

Hai instant cách nhau **7 giờ**. Không thể sửa bằng cách đoán theo tên file hay kiểu `timestamp`. Nếu nguồn không chỉ rõ múi giờ, cần xác nhận từ tài liệu schema, cấu hình hệ thống hoặc chủ sở hữu; đánh dấu dữ liệu **chưa đủ tin cậy để quy đổi** trong khi chờ xác nhận.

**Cảnh báo:** Thao tác “gắn múi giờ cho một giá trị chưa có múi giờ” (localization) khác với “đổi cách hiển thị của một instant đã xác định” (conversion). Gắn nhầm UTC cho chuỗi giờ Việt Nam khiến instant bị dịch đi 7 giờ.

### 2.4. Giờ mùa hè (DST) và ngày có độ dài khác 24 giờ

Việt Nam không áp dụng đổi giờ mùa hè trong hiện tại, nhưng báo cáo đa thị trường có thể dùng múi giờ có DST. Tại một số nơi, đồng hồ nhảy từ gần 02:00 lên 03:00, tạo ra **giờ địa phương không tồn tại**; khi lùi đồng hồ, một khoảng như **01:30 có thể xuất hiện hai lần** với hai offset khác nhau.

Ví dụ ở `America/New_York` vào thời điểm lùi giờ tháng 11/2026, hai instant dưới đây cùng hiển thị giờ địa phương `01:30`, nhưng khác offset:

```text
2026-11-01T05:30:00Z -> 2026-11-01T01:30:00-04:00
2026-11-01T06:30:00Z -> 2026-11-01T01:30:00-05:00
```

Do đó, khi nhóm theo ngày địa phương ở vùng có DST, hãy tạo **biên ngày theo múi giờ IANA** và quy đổi từng biên về UTC. Không mặc định mọi ngày đều có chính xác `24 × 60 × 60` giây. Nếu nguồn chỉ có giờ địa phương không offset trong khoảng giờ lặp lại, phải có thông tin bổ sung để phân biệt hai lần 01:30.

## 3. Ví dụ xuyên suốt: sự kiện đến sau nửa đêm

Dữ liệu sau hoàn toàn là **ví dụ giả định để học**, không phải sự kiện của một sản phẩm hoặc doanh nghiệp thực tế. Tất cả mốc “giờ Việt Nam” dùng `Asia/Ho_Chi_Minh` (`UTC+07:00` tại các ngày minh họa).

| Mã sự kiện | Hoạt động | Xảy ra (giờ Việt Nam) | Kho nhận (giờ Việt Nam) | Độ trễ |
|---|---|---|---|---|
| `e101` | Xem tin đăng | 30/11/2026 23:58 | 01/12/2026 00:06 | 8 phút |
| `e102` | Bắt đầu đặt chỗ | 01/12/2026 00:02 | 01/12/2026 00:07 | 5 phút |
| `e103` | Tìm kiếm khi mất kết nối | 30/11/2026 22:55 | 02/12/2026 09:00 | 34 giờ 05 phút |
| `e104` | Hoàn tất thanh toán | 01/12/2026 10:00 | 01/12/2026 10:01 | 1 phút |

Độ trễ ở đây được định nghĩa là **`ingested_at - occurred_at`**. Nếu nguồn lưu `received_at` riêng, độ trễ đường truyền và độ trễ từ tiếp nhận đến kho phải được phân tích riêng. Cột `e103` minh họa bản ghi đến muộn do offline và gửi lại sau đó.

### 3.1. Cùng bốn bản ghi nhưng số lượng theo ngày khác nhau

| Ngày theo giờ Việt Nam | Đếm theo **ngày xảy ra** (`occurred_at`) | Đếm theo **ngày nhập kho** (`ingested_at`) |
|---|---:|---:|
| **30/11/2026** | **2** (`e101`, `e103`) | **0** |
| **01/12/2026** | **2** (`e102`, `e104`) | **3** (`e101`, `e102`, `e104`) |
| **02/12/2026** | **0** | **1** (`e103`) |
| **Tổng** | **4** | **4** |

Không bảng nào “sai” nếu câu hỏi và định nghĩa đúng. Một người quản lý sản phẩm muốn biết **hoạt động người dùng theo ngày** phải dùng cột xảy ra. Người vận hành pipeline muốn biết **lượng bản ghi nhập kho theo ngày** dùng cột nhập kho.

Còn nếu nhóm sự kiện theo **ngày UTC** thay vì ngày Việt Nam, trong ví dụ trên có **3** sự kiện xảy ra vào ngày 30/11 UTC (`e101`, `e102`, `e103`) và **1** vào ngày 01/12 UTC (`e104`). Đây là minh họa của **sai khác múi giờ**, ngay cả khi đã chọn đúng cột `occurred_at`.

### 3.2. Đến muộn làm báo cáo lịch sử thay đổi

Giả sử dashboard ngày 30/11 được chạy lúc **01/12 08:00 giờ Việt Nam**. Tại thời điểm này kho đã nhận `e101` nhưng **chưa nhận `e103`**, nên số sự kiện xảy ra trong ngày 30/11 từ bộ ví dụ chỉ là **1**. Sau khi `e103` được nhập kho vào **02/12 09:00**, chạy lại cùng câu truy vấn theo `occurred_at` có thể trả về **2**.

Đây là **late-arriving event**: sự kiện thuộc về một ngày trong quá khứ, nhưng chỉ có mặt ở warehouse về sau. Một hệ thống báo cáo cần chọn rõ:

- Báo cáo **tạm thời** khi dữ liệu chưa trưởng thành, có nhãn thời điểm cập nhật.
- Báo cáo **đóng kỳ** sau một khoảng chờ được chứng minh bằng phân phối độ trễ, có chính sách xử lý bản ghi đến muộn hơn.
- Báo cáo **được tái tính/backfill** cho ngày quá khứ khi bổ sung sự kiện đến muộn, kèm nhật ký thay đổi.

**Không tự kết luận “ngày 30/11 ít hoạt động hơn” chỉ vì kho mới nhận ít sự kiện của ngày đó.** Phân biệt độ trễ nạp dữ liệu với thay đổi hành vi trước khi đưa ra khuyến nghị.

## 4. Chọn cột thời gian theo câu hỏi kinh doanh

| Câu hỏi | Trục thời gian nên dùng | Lưu ý |
|---|---|---|
| “Ngày nào người dùng tìm kiếm hoặc xem tin?” | `occurred_at` của event hành vi | Quy đổi theo múi giờ kinh doanh, xử lý event đến muộn. |
| “Ngày nào đơn thực sự hoàn tất?” | `completed_at` được định nghĩa theo nghiệp vụ | Không tráo với ngày tạo đơn, ngày khách nhấn nút hay ngày nhập kho. |
| “Kênh nào có tỷ lệ chuyển đổi 7 ngày cao hơn?” | Mốc bắt đầu cohort (ví dụ, `session_started_at`) và mốc kết quả nghiệp vụ | Cả hai phải so sánh theo instant; đợi đủ cửa sổ kết quả. |
| “Hôm nay warehouse nhận thêm bao nhiêu event?” | `ingested_at` | Đây là khối lượng nạp dữ liệu, không phải tổng hành vi xảy ra hôm nay. |
| “SDK gửi event chậm bao lâu?” | `received_at - occurred_at` khi hai mốc đáng tin | Phát hiện đồng hồ máy khách lệch; loại trừ lỗi quy đổi trước khi báo latency. |
| “ETL cập nhật dashboard chậm bao lâu?” | `processed_at - ingested_at` hoặc mốc pipeline tương ứng | Đánh giá độ trễ xử lý, không đánh đồng với trễ mạng. |
| “Báo cáo đã biết gì tại 09:00 ngày hôm qua?” | Event time **và** mốc nhận/snapshot `as_of` | Cần phiên bản dữ liệu tại thời điểm đó nếu bản ghi có thể sửa/xóa. |
| “Tác động thử nghiệm tại thời điểm phân nhóm?” | `assigned_at`/`first_exposure_at` và kết quả theo thời gian xảy ra | Kiểm tra phân nhóm, event time, thời gian theo dõi và các bản ghi late arrival. |

Trong Data Analytics, có thể cần **dùng cả hai mốc**: `occurred_at` để xác định **ngày nghiệp vụ**, `ingested_at` để đánh giá **mức hoàn thiện và khả năng tái hiện dữ liệu**. Việc giữ nhiều dấu thời gian có ý nghĩa không làm dữ liệu “rối”; nó giúp người phân tích kiểm soát các câu hỏi khác nhau.

### 4.1. Phân biệt ba kiểu cửa sổ

1. **Cửa sổ nghiệp vụ (event-time window):** Hoạt động xảy ra trong ngày 30/11 theo múi giờ Việt Nam, bất kể kho nhận khi nào.
2. **Cửa sổ nhập liệu (ingestion-time window):** Các bản ghi được kho nhận trong ngày 01/12 theo giờ Việt Nam, bất kể hoạt động xảy ra khi nào.
3. **Cửa sổ kết quả/cohort (outcome window):** Ví dụ người dùng bắt đầu đặt chỗ trong ngày 30/11 và hoàn tất trong vòng **7 × 24 giờ** kể từ lúc bắt đầu; hai mốc phải được so sánh bằng instant, không so sánh đơn thuần ngày lịch.

**“Trong 7 ngày” phải được định nghĩa rõ** là bảy khoảng 24 giờ, bảy ngày lịch tiếp theo hay đúng ngày D7. Các định nghĩa này cho các tập sự kiện khác nhau, đặc biệt khi gần nửa đêm hoặc khi phân tích vùng có DST.

## 5. Thiết kế lưu trữ dấu thời gian trong nguồn dữ liệu

Với hệ thống theo dõi event, một hợp đồng dữ liệu đơn giản có thể gồm:

| Trường minh họa | Kiểu/ý nghĩa mong muốn | Kiểm tra trọng yếu |
|---|---|---|
| `event_id` | Khóa duy nhất theo event logic | Retry có tạo trùng không? Có thể dedupe ổn định không? |
| `event_name` | Loại hoạt động theo danh mục | Tên và ngữ nghĩa có đổi theo phiên bản SDK không? |
| `occurred_at` | Instant của hoạt động thực, ghi UTC hoặc kiểu có offset | Được tạo bởi máy khách hay máy chủ? Đồng hồ nguồn có đáng tin? |
| `client_recorded_at` | Thời điểm thiết bị tạo thông điệp nếu khác `occurred_at` | Có offset, timezone hoặc thông tin đồng hồ không? |
| `server_received_at` | Instant API/máy chủ nhận event | Có đủ để đo độ trễ truyền tải? |
| `ingested_at` | Instant warehouse nạp bản ghi | Có giữ nguyên khi chạy lại/backfill không? |
| `processed_at` | Instant pipeline xử lý/biến đổi | Phục vụ đo SLA và truy vết pipeline. |
| `source_timezone` | Tên múi giờ nguồn nếu cần phục hồi giờ địa phương | Có đúng chuẩn IANA và đúng tại thời điểm event không? |
| `source_system`, `sdk_version` | Nguồn và phiên bản phát sinh | Tìm khác biệt về tracking, offset hoặc sai clock. |

**Khuyến nghị mô hình hóa:** Giữ các mốc sự kiện và ghi nhận ở dạng **instant có thể so sánh**; tạo `local_event_date` theo một múi giờ kinh doanh **được khai báo rõ** trong tầng phân tích. Nếu cùng bảng phục vụ nhiều thị trường, tránh chỉ lưu một `event_date` không biết thuộc múi giờ nào. Có thể lưu ngày địa phương dẫn xuất để tối ưu hiệu năng, nhưng phải biết **nguồn, múi giờ, phiên bản quy tắc** và cách tái tính.

Nếu nguồn chỉ gửi giờ thiết bị không offset và cũng không có mã múi giờ, không thể suy ra chính xác instant chỉ từ chuỗi giờ. Cần thêm metadata hoặc cải tiến thu thập, không giả định mọi thiết bị cùng múi giờ với trụ sở.

## 6. Thực hành SQL PostgreSQL: quy đổi đúng và đo độ trễ

Giả sử bảng `events` có các trường `event_id`, `event_name`, `occurred_at`, `ingested_at`, hai cột thời gian dùng kiểu **`timestamptz`**. Trong PostgreSQL, kiểu `timestamptz` biểu diễn instant; kết quả hiển thị có thể phụ thuộc múi giờ của phiên truy vấn. `AT TIME ZONE 'Asia/Ho_Chi_Minh'` áp dụng lên `timestamptz` trả về **giờ địa phương dạng `timestamp without time zone`**.

### 6.1. Phép quy đổi và chênh lệch độ trễ

```sql
SELECT
    event_id,
    occurred_at,
    occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        AS occurred_local,
    (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS event_date_vn,
    ingested_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        AS ingested_local,
    (ingested_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS ingestion_date_vn,
    EXTRACT(EPOCH FROM (ingested_at - occurred_at)) / 60.0
        AS ingestion_delay_minutes
FROM events
WHERE occurred_at IS NOT NULL
  AND ingested_at IS NOT NULL;
```

Hai cột `occurred_local` và `ingested_local` có thể khác ngày **dù cùng dùng một múi giờ**. Cột `ingestion_delay_minutes` đo chênh lệch từ sự kiện đến lúc **nhập kho**, không phải chỉ độ trễ mạng; dùng `server_received_at` nếu muốn tách đoạn truyền tải.

**Lưu ý:** Ép trực tiếp `occurred_at::date` trên `timestamptz` có thể lấy **ngày theo múi giờ phiên cơ sở dữ liệu**; không an toàn nếu muốn cố định ngày Việt Nam. Hãy quy đổi theo vùng trước rồi mới lấy `::date` như truy vấn trên.

### 6.2. Lọc sự kiện theo đúng một ngày lịch Việt Nam

Muốn lấy những event **xảy ra trong ngày 30/11/2026 ở Việt Nam**, dùng khoảng **nửa mở** `[đầu ngày, đầu ngày sau)`:

```sql
SELECT event_id, event_name, occurred_at, ingested_at
FROM events
WHERE occurred_at >= (
    TIMESTAMP '2026-11-30 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
AND occurred_at < (
    TIMESTAMP '2026-12-01 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
);
```

`TIMESTAMP '2026-11-30 00:00:00'` ở đây là **giờ địa phương chưa gắn múi giờ**. Áp dụng `AT TIME ZONE 'Asia/Ho_Chi_Minh'` biến nó thành instant `timestamptz` tương ứng; so sánh với `occurred_at` không phụ thuộc giờ hiển thị của session SQL.

Khoảng nửa mở tránh đếm lặp event đúng `00:00` ở ngày kế tiếp, giữ được phần thập phân giây và thường thuận tiện cho việc dùng chỉ mục trên `occurred_at`. Với vùng có DST, tạo **từng biên ngày địa phương** như trên phù hợp hơn việc cộng cứng 24 giờ UTC cho mọi ngày.

### 6.3. Kiểm chứng bốn sự kiện giả định và hai cách nhóm ngày

Đoạn SQL độc lập sau tạo đúng bốn event ở mục 3 (mọi literal đã có offset), rồi nhóm theo **ngày xảy ra** và **ngày nhập kho**. Có thể đọc mã để tự đối chiếu kết quả mà không cần truy cập một hệ thống thật.

```sql
WITH sample(event_id, occurred_at, ingested_at) AS (
    VALUES
        ('e101', TIMESTAMPTZ '2026-11-30 23:58:00+07',
                 TIMESTAMPTZ '2026-12-01 00:06:00+07'),
        ('e102', TIMESTAMPTZ '2026-12-01 00:02:00+07',
                 TIMESTAMPTZ '2026-12-01 00:07:00+07'),
        ('e103', TIMESTAMPTZ '2026-11-30 22:55:00+07',
                 TIMESTAMPTZ '2026-12-02 09:00:00+07'),
        ('e104', TIMESTAMPTZ '2026-12-01 10:00:00+07',
                 TIMESTAMPTZ '2026-12-01 10:01:00+07')
), by_event AS (
    SELECT
        (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            AS local_date,
        COUNT(*) AS occurred_count
    FROM sample
    GROUP BY 1
), by_ingestion AS (
    SELECT
        (ingested_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            AS local_date,
        COUNT(*) AS ingested_count
    FROM sample
    GROUP BY 1
)
SELECT
    COALESCE(e.local_date, i.local_date) AS local_date,
    COALESCE(e.occurred_count, 0) AS occurred_count,
    COALESCE(i.ingested_count, 0) AS ingested_count
FROM by_event AS e
FULL OUTER JOIN by_ingestion AS i
    ON e.local_date = i.local_date
ORDER BY local_date;
```

Kết quả kỳ vọng:

```text
local_date  | occurred_count | ingested_count
------------+----------------+---------------
2026-11-30  |       2        |       0
2026-12-01  |       2        |       3
2026-12-02  |       0        |       1
```

Tổng hai cột bằng nhau trong bộ ví dụ vì **tất cả bốn bản ghi đều đã tới kho** tại lúc quan sát. Trong báo cáo đang chạy và dữ liệu chưa đủ thời gian, tổng giữa hai cột trên một khoảng ngày có thể khác nhau vì event đến muộn hoặc xảy ra ngoài khoảng đó.

### 6.4. Giữ mốc chốt dữ liệu để giải thích vì sao báo cáo thay đổi

Nếu nguồn là **append-only** và `ingested_at` được giữ nguyên cho mỗi event gốc, có thể tính “những gì kho đã biết tại thời điểm chốt” bằng cách thêm giới hạn nhập kho:

```sql
SELECT
    (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS event_date_vn,
    COUNT(DISTINCT event_id) AS events_known_as_of
FROM events
WHERE occurred_at >= (
    TIMESTAMP '2026-11-30 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
AND occurred_at < (
    TIMESTAMP '2026-12-01 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
AND ingested_at < TIMESTAMPTZ '2026-12-01 08:00:00+07'
GROUP BY 1;
```

Với ví dụ bốn event, câu truy vấn ở snapshot 01/12 08:00 có thể thấy **một event** thuộc ngày 30/11 (`e101`). Nếu chuyển mốc chốt sang sau khi `e103` đến, kết quả thành **hai event**.

Điều kiện `ingested_at < as_of` **chỉ tái hiện được lịch sử** nếu bản ghi không bị sửa/xóa, timestamp nhập kho không bị ghi đè và các bản cập nhật được quản lý theo phiên bản. Nếu warehouse có UPSERT, backfill ghi lại `ingested_at`, hoặc trạng thái giao dịch được sửa sau đó, phải dùng **snapshot bất biến, CDC/bitemporal history hoặc khả năng time travel của hệ thống** để tái hiện đúng một báo cáo cũ. Không nên tuyên bố `ingested_at` tự nó giải quyết đầy đủ yêu cầu tái lập.

### 6.5. Audit độ trễ theo ngày sự kiện

```sql
SELECT
    (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS event_date_vn,
    COUNT(*) AS rows_with_both_timestamps,
    COUNT(*) FILTER (
        WHERE ingested_at < occurred_at
    ) AS negative_delay_rows,
    ROUND(
        (100.0 * COUNT(*) FILTER (
            WHERE ingested_at >= occurred_at + INTERVAL '24 hours'
        ) / NULLIF(COUNT(*), 0))::numeric,
        2
    ) AS pct_at_least_24h_late,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (ingested_at - occurred_at))
    ) AS p95_ingestion_delay_seconds
FROM events
WHERE occurred_at IS NOT NULL
  AND ingested_at IS NOT NULL
GROUP BY 1
ORDER BY 1;
```

Truy vấn này chỉ đánh giá các bản ghi **đã có mặt** trong kho. Nó không quan sát được những event **chưa bao giờ tới kho**, và nhóm sự kiện gần đây có thể bị thiên lệch vì bản ghi trễ nhất chưa xuất hiện. Cần kết hợp kiểm tra với nguồn đối chiếu và quan sát đủ cửa sổ trước khi tuyên bố độ trễ p95 là ổn định.

Sự kiện có `ingested_at < occurred_at` cần được kiểm tra: đồng hồ máy khách chạy nhanh, múi giờ được parse nhầm, dữ liệu được sửa/backfill hoặc lỗi logging. **Không tự xóa toàn bộ các dòng có độ trễ âm**; hãy phân loại nguyên nhân và xem tác động lên KPI.

## 7. Thực hành Python: chuyển instant và đối chiếu ngày

Đoạn mã Python dưới dùng `datetime` và `zoneinfo` có sẵn trong Python hiện đại, không cần thư viện bên ngoài. Cần đầu vào là chuỗi ISO 8601 **có offset** để tránh đoán múi giờ. Mã chỉ thao tác dữ liệu giả định của bài.

```python
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo

vn_tz = ZoneInfo("Asia/Ho_Chi_Minh")

raw_events = [
    ("e101", "2026-11-30T23:58:00+07:00", "2026-12-01T00:06:00+07:00"),
    ("e102", "2026-12-01T00:02:00+07:00", "2026-12-01T00:07:00+07:00"),
    ("e103", "2026-11-30T22:55:00+07:00", "2026-12-02T09:00:00+07:00"),
    ("e104", "2026-12-01T10:00:00+07:00", "2026-12-01T10:01:00+07:00"),
]

by_occurred_day = Counter()
by_ingested_day = Counter()

for event_id, raw_occurred, raw_ingested in raw_events:
    occurred = datetime.fromisoformat(raw_occurred)
    ingested = datetime.fromisoformat(raw_ingested)
    assert occurred.tzinfo is not None and ingested.tzinfo is not None

    # Đổi cách hiển thị của instant trước khi lấy ngày.
    local_occurred = occurred.astimezone(vn_tz)
    local_ingested = ingested.astimezone(vn_tz)

    by_occurred_day[local_occurred.date()] += 1
    by_ingested_day[local_ingested.date()] += 1

    delay_minutes = (ingested - occurred).total_seconds() / 60
    print(event_id, local_occurred.date(),
          local_ingested.date(), delay_minutes)

all_dates = sorted(set(by_occurred_day) | set(by_ingested_day))
for day in all_dates:
    print(day, by_occurred_day[day], by_ingested_day[day])

assert [by_occurred_day[d] for d in all_dates] == [2, 2, 0]
assert [by_ingested_day[d] for d in all_dates] == [0, 3, 1]
```

Ở ví dụ này, `datetime.fromisoformat` nhận chuỗi có `+07:00` nên các đối tượng đều mang thông tin offset. `astimezone(vn_tz)` **quy đổi** instant về múi giờ Việt Nam; `date()` chỉ được gọi sau bước đó.

**Tránh dùng** `replace(tzinfo=...)` như phép chuyển múi giờ của một instant đã biết; thao tác này chủ yếu **gắn lại thông tin múi giờ** và có thể làm sai thời điểm tuyệt đối. Với timestamp *naive* không offset, cần xác nhận múi giờ nguồn trước khi gắn, đặc biệt nếu nguồn ở vùng có DST và giờ địa phương có thể không tồn tại hoặc lặp lại.

Với R, nguyên tắc tương tự: xác nhận múi giờ nguồn khi parse, dùng công cụ chuyển đổi múi giờ theo instant (ví dụ `lubridate::with_tz`) rồi mới lấy ngày địa phương; không dùng thao tác đổi nhãn múi giờ khi mục tiêu là quy đổi thời điểm. Hai môi trường phải cùng hiểu định nghĩa ngày và mốc chốt dữ liệu.

## 8. Chất lượng thời gian: cần kiểm tra gì trước khi tin KPI?

Việc một cột có kiểu timestamp hợp lệ chưa đủ chứng minh **timestamp đúng**. Kiểm tra theo mục đích phân tích và cách tạo ra mốc thời gian.

| Dạng rủi ro | Dấu hiệu cần phát hiện | Hướng kiểm tra/xử lý |
|---|---|---|
| **Sai múi giờ khi parse** | Nhiều event lệch đúng 7 giờ hoặc 8 giờ, ngày đột ngột đổi sau bản phát hành. | So dấu thời gian gốc với nguồn, schema, offset và timezone cấu hình. |
| **Đồng hồ máy khách sai (clock skew)** | `occurred_at` nằm trong tương lai so với `received_at`, độ trễ âm bất thường. | Đo phân phối chênh lệch theo SDK/thiết bị; dùng thời điểm máy chủ cho câu hỏi phù hợp hoặc sửa cơ chế thu thập. |
| **Event đến muộn** | Số lượng event của ngày đã qua tiếp tục tăng, p95/p99 độ trễ lớn. | Ghi mốc chốt, đo completeness, cho phép late arrival và backfill. |
| **Sự kiện trùng do retry** | Một hành động có nhiều event giống nhau sau khi kết nối lại. | Dedupe theo `event_id` hoặc khóa nghiệp vụ được xác nhận; không dựa duy nhất vào timestamp. |
| **Thiếu sự kiện theo thiết bị/phiên bản** | Lượng event rơi đột ngột ở một nền tảng. | Đối soát với nguồn độc lập, tracking rollout và số người hoạt động. |
| **NULL/chuỗi không parse được** | Timestamp trống hoặc chuyển đổi lỗi. | Đếm theo nguồn, ngày, phiên bản; phân loại thay vì tự điền thời gian hiện tại. |
| **Thay đổi ngữ nghĩa `created_at`** | Sau migration, ngày báo cáo dịch sang ngày nhập kho. | Kiểm tra hợp đồng dữ liệu và lịch sử biến đổi schema. |
| **Kết quả chưa đủ theo dõi** | Cohort cuối kỳ có tỷ lệ chuyển đổi thấp giả tạo. | Đợi đủ cửa sổ theo event time và thời gian nạp trễ. |
| **Bản ghi bị sửa sau nhập kho** | Báo cáo cũ chạy lại cho số khác dù không có event mới. | Lưu lịch sử thay đổi/snapshot, tách `updated_at` khỏi `ingested_at`. |
| **Ngày theo vùng có DST** | Mất/lặp một giờ hoặc đếm sai tại biên ngày. | Dùng IANA timezone và biên ngày theo địa phương. |

### 8.1. Phân biệt “độ trễ thấp” với “độ bao phủ đầy đủ”

Nếu những event gửi được đến kho chỉ mất trung bình 2 phút, nhưng 15% thiết bị không gửi được event nào, chỉ số độ trễ **trông rất tốt** trong khi mức bao phủ **rất kém**. Hai kiểm tra khác nhau:

1. **Latency:** Với bản ghi đã nhận, độ trễ từ mốc nào đến mốc nào, phân bố ra sao?
2. **Completeness/coverage:** So với nguồn kỳ vọng, có bao nhiêu event/người dùng/phiên bị thiếu hoàn toàn hoặc chưa đến?

Không thể đo coverage đáng tin chỉ bằng bảng event đã nhận nếu thiếu một nguồn đối chiếu hoặc quy tắc kỳ vọng độc lập. Với dữ liệu quan trọng như thanh toán, có thể đối soát với bản ghi giao dịch phía máy chủ.

### 8.2. Đặt watermark và thời điểm “đủ trưởng thành”

Trong xử lý dữ liệu luồng, **watermark** thường biểu diễn mức tiến độ của event time mà hệ thống tin rằng dữ liệu trước đó đã đến đủ theo chính sách chấp nhận trễ. Nó giúp xác định thời điểm đóng cửa sổ tổng hợp, nhưng **không bảo đảm tuyệt đối không còn dữ liệu đến trễ**.

Ví dụ, nếu chính sách chấp nhận event đến trong vòng 36 giờ, báo cáo ngày 30/11 có thể được xem là đủ trưởng thành sau khi quá mốc **12:00 ngày 02/12** theo giờ Việt Nam, **với giả định** ngày kết thúc lúc 00:00 ngày 01/12 và pipeline đã tải đủ dữ liệu theo chính sách. Số liệu vẫn có thể được sửa nếu có event đến sau ngưỡng hoặc backfill; phải công bố chính sách tái tính.

Ngưỡng 36 giờ ở đây chỉ là **giả định minh họa**. Trong thực tế, hãy chọn cửa sổ trễ dựa trên phân phối dữ liệu nhiều kỳ, nguồn, thiết bị và mức chấp nhận sai lệch kinh doanh. Các mức p95/p99 hữu ích để theo dõi xu hướng nhưng không tự bảo đảm mọi event đều đã đến.

### 8.3. So sánh công bằng giữa các kỳ

Khi so tháng 10 với tháng 11, không nên để tháng 10 có thời gian nhận dữ liệu thêm 30 ngày, còn tháng 11 chỉ có vài giờ. Có hai cách chính, tùy câu hỏi:

- **So sánh sau khi cả hai kỳ trưởng thành:** Khuyến nghị khi cần KPI cuối cùng đủ tin cậy; mỗi kỳ đã qua cửa sổ kết quả và độ trễ chấp nhận.
- **So sánh cùng tuổi dữ liệu:** Ví dụ cả hai kỳ đều chỉ tính các event đã đến trong 24 giờ kể từ ngày xảy ra; lúc này cần đặt tên rõ đây là **chỉ số quan sát được trong 24 giờ**, không phải con số cuối kỳ đầy đủ.

Nếu KPI là tỷ lệ chuyển đổi trong 7 ngày sau khi tạo phiên, cần hai lớp trưởng thành: **đủ 7 ngày cho kết quả xảy ra** và **đủ độ trễ để kết quả được nạp**. Với phiên cuối tháng 11, chờ đến hết cửa sổ 7 ngày rồi thêm mức trễ đã xác nhận; không đếm phiên chưa đủ thời gian là “không chuyển đổi”.

## 9. Checklist lập kế hoạch phân tích có sử dụng event time

| Mục cần chốt | Câu hỏi và bằng chứng cần có |
|---|---|
| **Định nghĩa sự kiện** | `occurred_at` ứng với hành động nào: click, gửi yêu cầu, nhận thanh toán hay đơn hoàn tất? |
| **Nguồn tạo thời gian** | SDK, máy chủ hay hệ thống giao dịch tạo timestamp? Có đáng tin ở mức độ nào? |
| **Chuẩn lưu trữ** | UTC/timestamptz hay chuỗi không offset? Có schema và ví dụ đối soát không? |
| **Múi giờ nghiệp vụ** | Dùng `Asia/Ho_Chi_Minh`, múi giờ thị trường, múi giờ người dùng hay UTC? Có thay đổi theo KPI không? |
| **Cấp tổng hợp và biên** | Theo ngày/tuần/tháng địa phương; dùng khoảng nửa mở, tránh mất phần lẻ giây? |
| **Dấu thời gian khác** | Có `received_at`, `ingested_at`, `processed_at`, `updated_at` để audit không? |
| **Độ trễ/bao phủ** | Đo p95/p99, event đến muộn và số event không bao giờ được nhận thế nào? |
| **Snapshot báo cáo** | `as_of` lúc nào? Có dữ liệu bất biến/version để tái hiện kết quả không? |
| **Cửa sổ kết quả** | Cohort đã đủ thời gian quan sát và độ trễ chưa? |
| **Thay đổi nguồn** | Có release SDK, migration, đổi timezone hoặc thay đổi mapping trạng thái không? |
| **Quy tắc sửa lịch sử** | Event trễ hoặc backfill có tự cập nhật kỳ trước không? Người đọc biết báo cáo tạm thời/chính thức không? |
| **Đơn vị và chủ sở hữu** | KPI theo người, phiên hay đơn? Ai phê duyệt timezone, event semantics và tiêu chí dữ liệu đủ trưởng thành? |

Nếu thiếu định nghĩa nguồn thời gian, không nên âm thầm thay bằng `created_at` có sẵn. Có thể thực hiện phân tích khám phá **có ghi rõ giả định** hoặc đề xuất bổ sung dữ liệu, nhưng chưa nên đưa ra kết luận chắc chắn cho quyết định lớn.

## 10. Những sai lầm thường gặp

| Sai lầm | Ví dụ | Cách sửa |
|---|---|---|
| Dùng ngày nhập kho làm ngày hành vi | Event xảy ra 30/11 nhưng vào kho 01/12 bị tính là hành vi tháng 12. | Dùng event time cho hành vi, ingestion time cho vận hành pipeline. |
| Lấy ngày UTC rồi gắn nhãn ngày Việt Nam | `2026-11-30 17:02Z` được tính 30/11 thay vì 01/12 giờ Việt Nam. | Quy đổi `AT TIME ZONE` trước khi lấy ngày. |
| Coi timestamp không offset là UTC | Chuỗi `2026-12-01 00:02` thực ra là giờ Việt Nam. | Xác nhận vùng nguồn, phân biệt localization với conversion. |
| Cộng đúng 24 giờ để tạo mọi biên ngày | Đếm sai vào ngày đổi DST. | Tạo hai mốc đầu ngày theo IANA timezone. |
| Xem độ trễ âm là sự kiện giả | Đồng hồ điện thoại nhanh hơn đồng hồ máy chủ. | Audit clock skew và đường đi dữ liệu trước khi loại. |
| Coi ngày gần hiện tại ít event là giảm nhu cầu | Offline/retry khiến event hôm trước đến sau. | Theo dõi độ trưởng thành, bổ sung event đến trễ và đối soát coverage. |
| Chỉ giữ `event_date` mà bỏ timestamp gốc | Không chuyển được sang múi giờ khác hoặc truy vết thứ tự event. | Giữ instant gốc, tạo ngày dẫn xuất có định nghĩa. |
| Dùng `ingested_at` để tái hiện báo cáo sau UPSERT | Bản ghi có thể đã bị sửa hoặc ghi đè thời gian nạp. | Dùng snapshot bất biến hoặc lịch sử phiên bản. |
| Tính latency bằng cách trừ hai chuỗi giờ địa phương | Offset/DST khác nhau gây độ trễ sai hoặc âm giả. | Chuẩn hóa về instant trước khi trừ. |
| Đo độ trễ của bản ghi đã tới rồi tuyên bố hoàn chỉnh | Các bản ghi không bao giờ tới không xuất hiện trong phép tính. | Kiểm tra coverage với hệ thống đối chiếu. |

## 11. Bài tập tự luyện

### Bài 1 — Cùng instant, khác ngày

Một lượt xem tin có `occurred_at = 2026-11-30T17:15:00Z`, `ingested_at = 2026-11-30T17:20:00Z`. Hỏi:

1. Thời gian và ngày xảy ra theo `Asia/Ho_Chi_Minh` là khi nào?
2. Thời gian nhập kho theo giờ Việt Nam là khi nào? Độ trễ bao nhiêu phút?
3. Nếu báo cáo nhóm theo **ngày UTC** và báo cáo nhóm theo **ngày Việt Nam**, sự kiện nằm ở ngày nào của mỗi báo cáo?

### Bài 2 — Cửa sổ báo cáo

Một người quản lý yêu cầu “số lần tìm kiếm xảy ra trong ngày 30/11/2026 theo giờ Việt Nam”. Bạn có `occurred_at` và `ingested_at` đều ở dạng `timestamptz`. Hãy chọn cột thời gian và mô tả điều kiện lọc theo **khoảng nửa mở** để không tính sự kiện đúng 00:00 ngày 01/12.

### Bài 3 — Sự kiện đến muộn

Dựa vào bảng bốn event ở mục 3, nếu chốt báo cáo lúc 01/12/2026 08:00 giờ Việt Nam, có bao nhiêu event **đã xảy ra trong ngày 30/11** mà kho biết tại thời điểm đó? Nếu chạy lại lúc 02/12/2026 10:00 thì có bao nhiêu? Sự khác biệt cho thấy điều gì?

### Bài 4 — Timestamp mơ hồ

Nguồn A gửi `2026-12-01 00:02:00` mà không ghi offset. Đội A nói đó là “giờ server” nhưng chưa cung cấp timezone của server. Có thể quy đổi chính xác thành ngày tại Việt Nam không? Bạn cần thông tin nào trước khi đưa chỉ số vào dashboard chính thức?

### Bài 5 — DST và báo cáo nhiều thị trường

Hai bản ghi ở New York có `occurred_at` lần lượt là `2026-11-01T05:30:00Z` và `2026-11-01T06:30:00Z`. Hỏi vì sao cả hai có thể hiển thị là `01:30` cùng một ngày theo giờ địa phương? Vì sao không nên chỉ lưu chuỗi giờ địa phương `2026-11-01 01:30` mà không có offset?

### Bài 6 — KPI đủ trưởng thành

KPI là tỷ lệ phiên trong tháng 11/2026 có đơn hoàn tất **trong 7 × 24 giờ kể từ khi phiên bắt đầu**. Warehouse đã nhận dữ liệu đến hết 02/12. Có thể coi những phiên từ 30/11 chưa thấy đơn hoàn tất là thất bại không? Nếu sự kiện hoàn tất có thể đến kho muộn, cần thêm điều kiện nào trước khi chốt kết quả?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** `17:15Z + 7 giờ = 00:15 ngày 01/12/2026` tại Việt Nam; nhập kho `17:20Z` là `00:20 ngày 01/12`, độ trễ **5 phút**. Báo cáo theo ngày UTC tính sự kiện vào **30/11**; theo giờ Việt Nam tính vào **01/12**.

**Bài 2.** Dùng **`occurred_at`**; lọc từ instant tương ứng `30/11/2026 00:00 Asia/Ho_Chi_Minh` (bao gồm) đến trước instant tương ứng `01/12/2026 00:00 Asia/Ho_Chi_Minh`. Trong PostgreSQL, có thể dùng `TIMESTAMP '2026-11-30 00:00:00' AT TIME ZONE 'Asia/Ho_Chi_Minh'` cho biên dưới và biểu thức tương ứng ngày 01/12 cho biên trên.

**Bài 3.** Lúc 01/12 08:00 đã nhận **1** event thuộc ngày 30/11 (`e101`); lúc 02/12 10:00 đã nhận **2** (`e101`, `e103`). Sự kiện mới không phát sinh trong ngày 02/12; nó đã xảy ra ngày 30/11 và **đến kho muộn**. Cần ghi mốc snapshot và chính sách chốt số.

**Bài 4.** Chưa thể. Phải xác nhận server ở UTC, Việt Nam hay múi giờ khác; timestamp có phải local time, UTC không offset hay giá trị đã bị convert ở một tầng trước; kiểm tra schema và nguồn gốc trước khi parse. Nếu timestamp là giờ local ở vùng có DST, cần thêm offset hoặc thông tin để giải quyết giờ mơ hồ.

**Bài 5.** Ngày đổi DST, đồng hồ New York đi qua `01:30` **hai lần**: một lần ở offset `-04:00`, lần sau ở `-05:00`. Hai instant khác nhau **một giờ**; chuỗi không có offset không phân biệt được chúng, dễ sai thứ tự event và thời lượng.

**Bài 6.** Không. Phiên bắt đầu 30/11 có thể hoàn tất trong **7 ngày tiếp theo**, gần hết ngày 07/12. Phải quan sát đủ cửa sổ và cộng **độ trễ nhận event** được xác nhận trước khi chốt tỷ lệ; chưa thấy kết quả trong snapshot ngày 02/12 không đồng nghĩa không chuyển đổi.

</details>

## Ghi nhớ

**Event time** trả lời hoạt động hoặc thay đổi nghiệp vụ **thực sự xảy ra lúc nào**; **ingestion/recorded time** trả lời hệ thống **nhận hoặc lưu bản ghi lúc nào**. Cả hai có thể cách nhau qua nửa đêm, qua tháng hoặc nhiều ngày. **Múi giờ** quyết định ngày địa phương của một instant, còn **độ trễ** quyết định khi nào kho dữ liệu biết về instant đó. Vì vậy hãy xác nhận ngữ nghĩa cột, lưu instant đáng tin, **quy đổi theo múi giờ nghiệp vụ trước khi lấy ngày**, dùng đúng trục thời gian cho câu hỏi và ghi rõ thời điểm dữ liệu đủ trưởng thành. Đây là nền tảng để xây KPI, phân tích thử nghiệm, phân khúc và dự báo có căn cứ.
