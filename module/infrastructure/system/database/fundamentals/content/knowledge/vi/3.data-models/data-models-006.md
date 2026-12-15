# Mô hình họ cột rộng: tổ chức dữ liệu theo nhu cầu truy cập

**Mô hình họ cột rộng (wide-column / column-family)** tổ chức dữ liệu để đọc và ghi hiệu quả theo những **khóa truy cập đã xác định trước**. Điểm xuất phát khi thiết kế không chỉ là “có các thực thể nào?”, mà còn là “ứng dụng sẽ hỏi dữ liệu theo khóa nào, trong phạm vi nào và theo thứ tự nào?”. Cách tiếp cận này đặc biệt hữu ích với các hệ thống có lượng bản ghi lớn, tốc độ ghi cao hoặc nhiều máy cùng phục vụ dữ liệu, chẳng hạn lưu sự kiện thiết bị IoT, nhật ký truy cập, lịch sử hoạt động và dữ liệu đo lường theo thời gian.

Đây là bài trong chương **Các mô hình dữ liệu** thuộc **DATABASE_FUNDAMENTALS**. Để đặt wide-column vào toàn cảnh của cơ sở dữ liệu, ta sẽ liên hệ nó với mô hình quan hệ, bảng và khóa, truy vấn, ràng buộc toàn vẹn, giao dịch, truy cập đồng thời, chỉ mục và những đánh đổi khi lựa chọn, kết nối, vận hành hệ thống dữ liệu. Ví dụ kỹ thuật chính dùng **Apache Cassandra và CQL**; phần đối chiếu sẽ chỉ ra khác biệt quan trọng với **Google Bigtable** và **Apache HBase**. Các sản phẩm cùng họ không nhất thiết có cấu trúc vật lý, cú pháp hay bảo đảm nhất quán giống nhau.

## 1. Nhu cầu nào dẫn tới mô hình họ cột rộng?

Xét một nền tảng theo dõi nhiệt độ có hàng nghìn thiết bị. Mỗi thiết bị gửi dữ liệu định kỳ, và giao diện cần:

1. Hiển thị **20 bản ghi mới nhất của một thiết bị**.
2. Đọc các bản ghi của **một thiết bị trong một khoảng thời gian** để vẽ biểu đồ.
3. Tra cứu **các cảnh báo mới nhất trong một khu vực**.
4. Lưu và truy xuất ổn định khi số thiết bị, dữ liệu lịch sử và số lần ghi cùng tăng.

Nếu lập một bảng có khóa tự tăng duy nhất rồi ghi mọi bản ghi vào đó, việc đọc “20 bản ghi mới nhất của thiết bị X” vẫn cần chiến lược truy cập và chỉ mục phù hợp. Khi dữ liệu phân tán trên nhiều máy, hệ thống còn cần biết bản ghi của một thiết bị thuộc phạm vi phân vùng nào để tránh phải hỏi toàn bộ cụm.

Wide-column giải quyết một phần bài toán bằng cách **đưa mẫu truy cập vào thiết kế khóa và cách nhóm dữ liệu**:

- Những bản ghi thường đọc cùng nhau có thể được đặt dưới cùng **khóa phân vùng**.
- Những bản ghi trong một phân vùng có thể có **thứ tự xác định** bằng khóa sắp xếp, tùy sản phẩm.
- Các mẫu đọc khác nhau có thể cần **các bảng/bản sao biểu diễn khác nhau** của cùng một sự kiện.

Điều quan trọng: wide-column **không tự động làm mọi truy vấn nhanh hơn**. Nó thường tối ưu tốt một tập truy vấn đã thiết kế, đổi lại hạn chế hơn với truy vấn tùy ý, phép nối và việc cập nhật dữ liệu trùng lặp giữa nhiều bảng.

## 2. Hiểu đúng “cột rộng” và “họ cột”

Tên gọi dễ khiến người học hình dung một bảng có hàng nghìn cột cố định hoặc một hệ thống phân tích đọc dữ liệu theo cột. Cả hai hình dung đều thiếu chính xác.

Trong các hệ thuộc họ wide-column, dữ liệu thường được xác định bằng **khóa dòng/phân vùng** cùng các cột liên quan. Cách quản lý các cột khác nhau theo từng sản phẩm:

- **Bigtable/HBase:** có *row key*, *column family* và *column qualifier*. Các cột cụ thể có thể thưa và không cần xuất hiện ở mọi dòng; một ô có thể có nhiều phiên bản theo timestamp tùy cấu hình. Các họ cột thường được khai báo ở mức cấu trúc, còn qualifier có thể linh hoạt.
- **Cassandra hiện đại (CQL):** trình bày dữ liệu như các bảng có cột được khai báo, với **partition key** và **clustering columns** xác định nhóm và thứ tự của các hàng trong một phân vùng. Thuật ngữ “column family” xuất hiện trong lịch sử Cassandra; trong CQL thường dùng “table”. Không nên suy rằng cột của Cassandra có cơ chế qualifier linh hoạt giống Bigtable.

Một trực quan hóa hữu ích đối với **Cassandra**:

```text
Bảng readings_by_device_day
│
├─ Phân vùng: (device_id = sensor-17, bucket_day = 2026-12-15)
│  ├─ event_time = 10:03, event_id = A → value = 23.8
│  ├─ event_time = 10:02, event_id = B → value = 23.7
│  └─ event_time = 10:01, event_id = C → value = 23.6
│
└─ Phân vùng: (device_id = sensor-18, bucket_day = 2026-12-15)
   ├─ event_time = 10:03, event_id = D → value = 24.1
   └─ event_time = 10:02, event_id = E → value = 24.0
```

Đây là **mô hình logic để hiểu cách truy cập**, không phải ảnh chụp cách byte được ghi trên đĩa. Mỗi nhóm có một khóa phân vùng; trong nhóm, các bản ghi được sắp theo khóa clustering đã chọn. Một phân vùng có nhiều bản ghi thường được gọi là *wide partition*.

### Wide-column khác kho dữ liệu dạng cột thế nào?

| Khía cạnh | Họ cột rộng (wide-column) | Lưu trữ phân tích dạng cột (columnar analytics) |
| --- | --- | --- |
| Mục tiêu chính | Truy cập có khóa, ghi/đọc theo những mẫu được xác định trước, có thể phân tán rộng | Quét và tổng hợp một số cột qua rất nhiều bản ghi |
| Cách tối ưu điển hình | Chọn partition/row key, clustering hoặc key-range, lược đồ theo truy vấn | Nén theo cột, lọc, vector hóa và thực thi tổng hợp |
| Ví dụ hệ thống | Cassandra, Bigtable, HBase | Một số engine/kho phân tích dùng định dạng Parquet hoặc kiến trúc lưu trữ theo cột |
| Ví dụ câu hỏi | “20 phép đo gần nhất của thiết bị X là gì?” | “Nhiệt độ trung bình mọi thiết bị theo tháng là bao nhiêu?” |

Hai khái niệm có chữ “cột” nhưng **không đồng nghĩa**. Hệ wide-column có thể là nguồn dữ liệu đầu vào cho một hệ OLAP hoặc kho dữ liệu phân tích riêng.

## 3. Tư duy thiết kế: bắt đầu bằng truy vấn thay vì bảng thực thể

Trong thiết kế quan hệ, ta thường bắt đầu từ thực thể, quan hệ giữa chúng, các phụ thuộc dữ liệu và chuẩn hóa; sau đó xây dựng chỉ mục cho truy vấn. Với wide-column, **mẫu truy cập là đầu vào ngay từ đầu**. Cần biết truy vấn lọc theo trường nào, yêu cầu thứ tự nào, trả bao nhiêu bản ghi và có thể dùng bao nhiêu phân vùng.

Ví dụ bảng yêu cầu của hệ thống cảm biến:

| Mã | Câu hỏi của ứng dụng | Tham số đã biết khi đọc | Kiểu truy cập mong muốn |
| --- | --- | --- | --- |
| Q1 | Lấy 20 bản ghi mới nhất trong ngày của một thiết bị | `device_id`, `bucket_day` | Đọc một phân vùng, theo thời gian giảm dần |
| Q2 | Lấy dữ liệu thiết bị trong 30 phút | `device_id`, `bucket_day`, giới hạn thời gian | Đọc một dải trong phân vùng |
| Q3 | Lấy lịch sử qua ba ngày | `device_id`, ba ngày cần đọc | Đọc ba phân vùng rồi hợp nhất |
| Q4 | Lấy 50 cảnh báo gần nhất tại một khu vực | `site_id`, khung ngày/giờ | Mẫu truy cập khác, có thể cần bảng riêng |
| Q5 | Thống kê trung bình mọi thiết bị trong sáu tháng | Khoảng thời gian, nhiều thiết bị | Có thể phù hợp hơn với pipeline tổng hợp/OLAP |

Một **bảng dữ liệu không nhất thiết phục vụ tốt cả năm câu hỏi**. Việc cố phục vụ Q4 hoặc Q5 bằng cách lọc toàn bộ bảng đọc theo thiết bị sẽ khiến hệ thống phải quét nhiều phân vùng, tiêu tốn mạng và tài nguyên. Thiết kế theo truy vấn khuyến khích ta tạo các hình chiếu dữ liệu phù hợp, đồng thời chấp nhận chi phí đồng bộ chúng.

### Quy trình từ câu hỏi đến khóa

```mermaid
flowchart TD
    A["Liệt kê câu truy vấn thực tế"] --> B["Chọn thông tin đã biết khi đọc"]
    B --> C["Chọn khóa nhóm/phân vùng"]
    C --> D["Chọn thứ tự hoặc khoảng truy cập"]
    D --> E["Ước lượng kích thước và độ nóng phân vùng"]
    E --> F["Thiết kế bảng và chính sách ghi"]
    F --> G["Đo tải, độ trễ và sửa thiết kế"]
    G -. "Nhu cầu mới" .-> A
```

Trước khi định nghĩa bảng, nên viết ra các thông số: số yêu cầu/giây, số bản ghi cần lấy, thời hạn lưu, tần suất sự kiện của mỗi thiết bị, phân bố truy cập giữa các thiết bị, độ trễ chấp nhận được và mức nhất quán nghiệp vụ đòi hỏi. Không thể suy ra khóa tốt chỉ từ tên thực thể.

## 4. Partition key và clustering key trong Cassandra

Trong CQL của Cassandra, một khóa chính thường có dạng:

```sql
PRIMARY KEY ((partition_col_1, partition_col_2), clustering_col_1, clustering_col_2)
```

Hai thành phần có vai trò khác nhau:

- **Partition key:** xác định phân vùng logic. Các thành phần trong cặp ngoặc kép phía trong hợp thành khóa phân vùng; Cassandra dùng khóa này để xác định các node replica chịu trách nhiệm theo cơ chế phân phối dữ liệu.
- **Clustering columns:** xác định định danh các hàng trong phân vùng (cùng với partition key) và thứ tự lưu/truy cập logic của chúng. Đây là cách tối ưu đọc theo khoảng hoặc lấy các hàng đầu của phân vùng.
- **Các cột thường:** lưu thuộc tính cần trả về nhưng không dùng để xác định phân vùng hoặc trật tự clustering.

**Mọi bản ghi có cùng partition key thuộc cùng một phân vùng logic**, nhưng không có nghĩa tất cả luôn nằm trên một ổ đĩa đơn hay hệ thống chỉ giữ một bản sao: phân vùng có thể được nhân bản theo chính sách replication. Ngược lại, khi chỉ biết clustering key mà không biết partition key, Cassandra thường không thể xác định trực tiếp phân vùng cần đọc một cách hiệu quả.

### Ví dụ tạo bảng theo thiết bị và ngày

Ví dụ dưới đây dùng **Cassandra CQL**, không phải SQL tiêu chuẩn hay cú pháp dùng nguyên vẹn được trên Bigtable/HBase:

```sql
CREATE TABLE readings_by_device_day (
    device_id     text,
    bucket_day    date,
    event_time    timestamp,
    event_id      uuid,
    reading_value double,
    quality       text,
    PRIMARY KEY ((device_id, bucket_day), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
```

Bốn quyết định thể hiện ngay trong lược đồ:

1. **`device_id`** định danh thiết bị cần xem.
2. **`bucket_day`** chia lịch sử của mỗi thiết bị thành các phân vùng theo ngày; tránh dồn toàn bộ lịch sử của một thiết bị vào một phân vùng vô hạn.
3. **`event_time DESC`** đặt dữ liệu mới lên trước trong từng phân vùng, phù hợp thao tác đọc các bản ghi gần nhất.
4. **`event_id`** phân biệt các sự kiện có cùng thời điểm đo; nếu chỉ dùng timestamp, hai sự kiện có cùng đầy đủ khóa chính có thể ghi đè cùng một hàng logic theo quy tắc xử lý xung đột của Cassandra.

Giá trị `bucket_day` phải được tính nhất quán với `event_time`, chẳng hạn luôn dùng **ngày UTC** nếu hệ thống chọn UTC làm chuẩn. Nếu thiết bị hoạt động theo nhiều múi giờ, cần mô tả rõ liệu “ngày” là ngày UTC hay ngày địa phương; chọn ngày sai có thể làm dữ liệu rơi vào phân vùng không được truy vấn.

### Ghi và đọc đúng đường truy cập

```sql
INSERT INTO readings_by_device_day (
    device_id, bucket_day, event_time, event_id, reading_value, quality
) VALUES (
    'sensor-17',
    '2026-12-15',
    '2026-12-15T10:03:00Z',
    550e8400-e29b-41d4-a716-446655440000,
    23.8,
    'OK'
);

-- Q1: 20 bản ghi gần nhất của thiết bị trong ngày UTC được chọn.
SELECT event_time, event_id, reading_value, quality
FROM readings_by_device_day
WHERE device_id = 'sensor-17'
  AND bucket_day = '2026-12-15'
LIMIT 20;

-- Q2: dữ liệu trong khoảng [10:00, 10:30) UTC của ngày đó.
SELECT event_time, event_id, reading_value
FROM readings_by_device_day
WHERE device_id = 'sensor-17'
  AND bucket_day = '2026-12-15'
  AND event_time >= '2026-12-15T10:00:00Z'
  AND event_time <  '2026-12-15T10:30:00Z';
```

Hai truy vấn đều cung cấp **đầy đủ partition key** nên phạm vi đọc được giới hạn theo thiết bị và ngày. Truy vấn thứ hai tiếp tục giới hạn dải clustering key `event_time`. `event_id` giúp phân biệt các hàng cùng thời điểm; trong mẫu trên ứng dụng không lọc riêng theo `event_id`.

Chú ý: `LIMIT 20` giới hạn số hàng trả về, **không bảo đảm hệ thống chỉ tốn chi phí tương đương 20 hàng trong mọi điều kiện**. Độ trễ thực tế còn phụ thuộc việc phân vùng lớn hay nhỏ, dữ liệu đã xóa, compaction, mạng, bộ nhớ đệm và tải của các replica.

### Vì sao không chỉ dùng `device_id` làm khóa phân vùng?

Nếu thiết bị gửi một phép đo mỗi phút, một năm có khoảng:

```text
60 phép đo/giờ × 24 giờ/ngày × 365 ngày = 525.600 phép đo/thiết bị/năm
```

Khi chọn `device_id` làm toàn bộ partition key, mọi bản ghi suốt năm của cùng thiết bị dồn vào một phân vùng logic. Nếu lưu nhiều năm hoặc một thiết bị ghi hàng nghìn sự kiện mỗi giây, phân vùng có thể quá lớn hoặc quá nóng. Chia theo ngày, giờ hoặc một cửa sổ phù hợp giúp kiểm soát kích thước và tải. Tuy vậy, **ngày không phải đáp án mặc định cho mọi hệ thống**: phân vùng theo giờ có thể cần thiết với tốc độ ghi rất cao; phân vùng theo tháng có thể phù hợp dữ liệu thưa. Quyết định dựa trên số hàng, kích thước thực tế và tải của khóa nóng nhất.

## 5. Khóa tốt phải cân bằng ba yếu tố

### 5.1. Phân phối dữ liệu

Một partition key có số giá trị rất ít hoặc phân bố không đều dễ tạo **hot partition**: một nhóm nhỏ phân vùng nhận phần lớn yêu cầu, làm một số replica quá tải dù toàn cụm còn tài nguyên. Ví dụ, chỉ dùng `country = 'VN'` làm partition key cho tất cả sự kiện Việt Nam tạo một nhóm quá lớn; phân vùng theo mỗi thiết bị và khoảng thời gian thường phân tán tốt hơn trong bài toán cảm biến.

Nhưng không nên chọn khóa ngẫu nhiên chỉ để phân tán đều: nếu mỗi bản ghi có một partition key ngẫu nhiên, truy vấn “20 bản ghi mới nhất của thiết bị X” phải tìm qua nhiều nơi. Cần cân bằng **phân phối ghi** và **khả năng truy xuất có định hướng**.

### 5.2. Giới hạn dung lượng của một phân vùng

Dung lượng phân vùng phụ thuộc **số bản ghi × kích thước thực tế mỗi bản ghi**, cộng overhead lưu trữ và phiên bản/xóa dữ liệu. Ví dụ minh họa: một thiết bị ghi 1 bản ghi/phút, mỗi bản ghi ước tính 300 byte dữ liệu logic thì một ngày có khoảng `1.440 × 300 = 432.000 byte` dữ liệu logic. Đây **không phải phép đo dung lượng trên đĩa**: mã hóa, compression, timestamp, tombstone và cấu trúc lưu trữ làm con số thay đổi. Hãy đo bằng dữ liệu thử và công cụ giám sát của DBMS.

Không có một “kích thước phân vùng tối ưu” cố định dùng cho mọi phiên bản, phần cứng và kiểu tải. Ngưỡng kiểm soát cần chọn từ mục tiêu vận hành và phép đo; rà soát cả phân vùng lớn nhất, không chỉ trung bình.

### 5.3. Số phân vùng cần đọc cho một yêu cầu

Việc chia ngày giúp chống phân vùng vô hạn nhưng có chi phí: lấy lịch sử 90 ngày của một thiết bị phải đọc tới 90 phân vùng ngày, rồi ghép và sắp kết quả nếu cần. Nếu người dùng chủ yếu xem 15 phút gần nhất, đây thường là đánh đổi tốt; nếu họ thường xuyên tổng hợp nhiều năm trên toàn bộ thiết bị, dữ liệu nên được xử lý theo luồng và/hoặc chuyển sang hệ phân tích thích hợp.

Nguyên tắc kiểm tra đơn giản:

> Với mỗi câu hỏi quan trọng, hãy chỉ rõ **khóa đầu vào**, **các phân vùng cần chạm tới**, **số hàng ước tính**, **thứ tự trả về** và **chi phí cập nhật dữ liệu**.

## 6. Một mẫu truy cập khác có thể cần một bảng khác

Giờ hệ thống có trang điều hành: “Hiển thị 50 cảnh báo mới nhất tại khu vực A trong ngày”. Bảng `readings_by_device_day` được nhóm theo thiết bị nên không phù hợp để tìm theo khu vực khi không biết trước danh sách tất cả thiết bị. Một hướng thiết kế với Cassandra là **bảng truy vấn riêng**:

```sql
CREATE TABLE alerts_by_site_day (
    site_id    text,
    bucket_day date,
    alert_time timestamp,
    device_id  text,
    alert_id   uuid,
    severity   text,
    message    text,
    PRIMARY KEY ((site_id, bucket_day), alert_time, device_id, alert_id)
) WITH CLUSTERING ORDER BY (
    alert_time DESC,
    device_id ASC,
    alert_id ASC
);

SELECT alert_time, device_id, severity, message
FROM alerts_by_site_day
WHERE site_id = 'site-a'
  AND bucket_day = '2026-12-15'
LIMIT 50;
```

Bảng này trả lời truy vấn **theo khu vực**, thay vì theo thiết bị. Nó lưu một **hình chiếu dữ liệu (read model)** dành cho giao diện điều hành. Không bắt buộc mỗi phép đo đều trở thành cảnh báo: quy tắc phát hiện cảnh báo quyết định khi nào ghi một hàng vào `alerts_by_site_day`.

Khi một sự kiện vừa cần hiển thị theo thiết bị vừa cần hiển thị theo khu vực, ứng dụng hoặc pipeline có thể phải **ghi thông tin liên quan vào nhiều bảng**. Mô hình này thường gọi là *phi chuẩn hóa theo truy vấn* hoặc *query-driven denormalization*.

| Lợi ích | Chi phí cần chấp nhận |
| --- | --- |
| Truy vấn theo khóa biết trước thường có phạm vi đọc gọn | Một sự kiện có thể xuất hiện trong nhiều bảng |
| Không cần phép `JOIN` tùy ý trong đường truy vấn chính | Sửa/xóa sự kiện phải xem xét mọi bản sao biểu diễn |
| Có thể chọn khóa khác cho từng giao diện | Có thể xảy ra chênh lệch tạm thời giữa các bảng nếu cập nhật không cùng lúc |
| Có thể chia dữ liệu theo thời gian hoặc nhóm truy cập | Thiết kế mới khi xuất hiện mẫu truy vấn hoàn toàn mới |

**Không nên mặc định rằng ghi hai bảng Cassandra là một transaction ACID đa bảng giống transaction SQL của một DBMS quan hệ.** Cơ chế batch của Cassandra không mang đầy đủ ngữ nghĩa cô lập và rollback đa hàng/phân vùng như nhiều người quen ở cơ sở dữ liệu quan hệ. Nếu cần nhiều bảng cập nhật nhất quán, phải thiết kế quy trình ghi lại được (*retry*), idempotency, giám sát lỗi và chính sách sửa sai; tùy nhu cầu có thể cần hệ thống có transaction phù hợp hơn.

Thực tế, `site_id = 'site-a'` cũng có thể rất nóng nếu một khu vực chứa hàng triệu thiết bị. Khi đo tải cho thấy một ngày chứa quá nhiều sự kiện, có thể chia `bucket_day` thành giờ hoặc thêm shard vào partition key; lúc đó truy vấn cần đọc và hợp nhất nhiều shard. Đây là đánh đổi phải nêu rõ trong thiết kế, vì không thể vừa phân tán một khóa nóng vô hạn vừa giữ mọi truy vấn chỉ ở đúng một phân vùng.

## 7. Phi quan hệ không có nghĩa là không có schema hay quy tắc

Wide-column thuộc nhóm thường được gọi là **NoSQL**, nhưng “NoSQL” không có nghĩa mọi hệ đều bỏ schema, không hỗ trợ truy vấn khai báo hoặc không có bảo đảm dữ liệu. Với Cassandra CQL, bảng ở ví dụ trên có kiểu cột, partition key, clustering key và khóa chính rõ ràng.

Tuy nhiên, các **ràng buộc nghiệp vụ** cần được xem xét kỹ. Không nên suy rằng một bảng Cassandra có cùng bộ tính năng với PostgreSQL:

- **Định danh:** khóa chính Cassandra xác định hàng theo partition key và clustering key; một thao tác ghi lại cùng khóa có thể cập nhật hoặc ghi đè giá trị cột. Không được giả định `INSERT` mặc định từ chối khóa đã tồn tại. Một số trường hợp có thể dùng ghi có điều kiện (`IF NOT EXISTS`) với chi phí và phạm vi nhất quán riêng.
- **Khóa ngoại:** Cassandra không cung cấp ràng buộc khóa ngoại và phép nối tổng quát theo cách của một RDBMS. Nếu bản ghi tham chiếu một thiết bị, ứng dụng/pipeline phải quyết định cách kiểm soát tham chiếu và xử lý bản ghi gốc bị xóa.
- **Chuẩn hóa:** mô hình được điều chỉnh theo các truy vấn dự kiến, nên cố ý sao chép dữ liệu ở nhiều bảng. Phải theo dõi tính nhất quán giữa các bản sao.
- **Truy vấn:** Cassandra ưu tiên truy vấn cung cấp partition key và dải clustering phù hợp. Những điều kiện lọc không trùng đường truy cập thường cần thiết kế lại bảng, chỉ mục chuyên dụng, công cụ tìm kiếm hoặc xử lý ngoài Cassandra.
- **Quy tắc nghiệp vụ:** ví dụ “thiết bị đã ngừng hoạt động thì không nhận dữ liệu mới” cần thiết kế quy trình nghiệp vụ và cơ chế ghi, không mặc định DBMS tự kiểm tra quan hệ giữa các thực thể.

### Đừng lấy `ALLOW FILTERING` làm cách sửa lược đồ

Nếu viết một truy vấn thiếu partition key rồi dùng `ALLOW FILTERING` để ép Cassandra thực thi, câu lệnh có thể phải quét và loại bỏ nhiều hàng sau khi đọc. Chi phí có thể tăng mạnh khi dữ liệu lớn, ngay cả khi kết quả cuối chỉ vài hàng. Có trường hợp lọc đặc biệt và kết quả đo thực tế cho thấy nó chấp nhận được, nhưng **đó không phải giải pháp mặc định** cho một truy vấn nghiệp vụ chính.

Một số phiên bản/hệ có secondary index, storage-attached index hoặc chức năng tìm kiếm; khả năng và đánh đổi phụ thuộc sản phẩm, phiên bản, phân bố dữ liệu và mẫu truy vấn. Trước khi dùng, phải xác minh bằng tài liệu đúng phiên bản và thử tải thực, thay vì giả định mọi loại chỉ mục đều thay thế được partition key.

## 8. Phân tán, replication và mức nhất quán

Mô hình dữ liệu chỉ là một phần của hệ thống. Cassandra thường phân chia trách nhiệm phục vụ các partition key giữa nhiều node và lưu bản sao theo **replication factor** đã cấu hình. Máy phối hợp yêu cầu sẽ tương tác với các replica phù hợp, chịu ảnh hưởng bởi chính sách nhất quán và tình trạng cụm.

Các mức nhất quán đọc/ghi của Cassandra thường gặp gồm `ONE`, `QUORUM` và `ALL`; tên gọi chỉ diễn đạt số replica cần đáp ứng theo quy tắc tương ứng. Chúng ảnh hưởng tới độ sẵn sàng, độ trễ và xác suất quan sát dữ liệu mới:

- `ONE` thường yêu cầu ít phản hồi replica hơn nên có thể giảm độ trễ, nhưng một phép đọc có thể quan sát dữ liệu cũ trong một số điều kiện.
- `QUORUM` yêu cầu đa số replica theo phạm vi được xác định. Khi thiết kế đọc/ghi phối hợp với replication, có thể tăng khả năng nhìn thấy dữ liệu đã ghi; **không nên suy ngay rằng mọi thao tác đều tuyến tính hóa (linearizable)**, đặc biệt với ghi đồng thời và các lỗi mạng.
- `ALL` đòi hỏi nhiều replica tham gia hơn, có thể giảm tính sẵn sàng khi replica gặp sự cố.

**Mức nhất quán là quyết định nghiệp vụ.** Dữ liệu đo nhiệt độ gửi liên tục có thể cho phép giao diện hiển thị trễ vài giây; việc đánh dấu một lệnh điều khiển thiết bị nguy hiểm là “đã thực hiện” có thể cần cơ chế xác nhận chặt hơn, không thể chỉ dựa vào độ trễ nhỏ. Cassandra cũng có **lightweight transactions (LWT)** cho những thao tác có điều kiện nhất định; chúng không biến mọi thao tác nhiều bảng thành transaction quan hệ thông thường và có chi phí riêng.

Hãy phân biệt rõ:

1. **Replication** tăng khả năng có bản sao và phục vụ tải theo đặc tính DBMS.
2. **Consistency level** kiểm soát điều kiện hoàn tất một thao tác đọc/ghi cụ thể.
3. **Idempotency** giúp gửi lại sự kiện mà không vô tình nhân đôi kết quả nghiệp vụ.
4. **Backup và restore** bảo vệ khả năng phục hồi từ sự cố hoặc xóa nhầm; replication không thay thế backup.

Không thể suy toàn bộ hành vi về độ bền, ghi đè, xung đột và giao dịch chỉ từ nhãn “NoSQL”. Chúng phụ thuộc sản phẩm, cấu hình và thiết kế ứng dụng.

## 9. Đối chiếu Cassandra với Bigtable và HBase

Cùng thuộc nhóm wide-column, ba hệ có ngôn ngữ và cách tổ chức khác nhau. Chọn một hệ để thực hành cần phân biệt rõ ví dụ thuộc sản phẩm nào.

| Nội dung | Cassandra (CQL) | Bigtable | HBase |
| --- | --- | --- | --- |
| Đơn vị truy cập khóa cơ bản | Partition key, rồi clustering keys trong partition | Row key được sắp theo thứ tự từ điển | Row key được sắp theo thứ tự từ điển |
| Nhóm cột | Các cột đã khai báo trong bảng CQL; khái niệm column family có nguồn gốc lịch sử | Column family khai báo; qualifier linh hoạt, ô có thể nhiều phiên bản | Column family khai báo; qualifier linh hoạt, ô có thể nhiều phiên bản |
| Phân phối dữ liệu khái quát | Phân phối theo token của partition key, có replication | Chia các dải row key thành tablet để phục vụ/phân bổ | Chia các dải row key thành region |
| Thiết kế đường đọc | Khóa phân vùng và trật tự clustering | Row key, tiền tố khóa và range scan | Row key, tiền tố khóa và range scan |
| Ngôn ngữ/giao diện | CQL cùng driver tương ứng | API và các phương thức truy vấn được sản phẩm hỗ trợ | API và hệ sinh thái công cụ truy cập |
| Cần chú ý | Kích thước/hot partition, replication, consistency, tombstone | Phân phối row key để tránh vùng khóa nóng; bố trí family và phiên bản | Phân phối row key, region hotspot, column family và phiên bản |

Với **Bigtable/HBase**, ví dụ thiết kế row key cho dữ liệu cảm biến có thể mang dạng:

```text
row_key = device_id # bucket_day # reversed_timestamp # event_id

family: metrics
  qualifier: temperature_c → value: 23.8
  qualifier: humidity_pct  → value: 71.0

family: metadata
  qualifier: quality       → value: OK
```

`reversed_timestamp` là giá trị được biến đổi và mã hóa có độ dài cố định để dữ liệu mới có thể xuất hiện trước theo thứ tự từ điển, khi đó một phép scan theo tiền tố thiết bị/ngày có thể thu được bản ghi mới trước. Cách viết chỉ minh họa **thiết kế row key**, không phải cú pháp API để chạy trực tiếp.

Vì Bigtable/HBase chia theo **dải khóa có thứ tự**, khóa tăng liên tục hoặc một tiền tố được ghi với lưu lượng áp đảo có thể tạo hotspot ở một dải. Có thể cần hash/salt hoặc phân chia theo thời gian, nhưng chúng khiến truy vấn phải ghép nhiều dải khóa hơn. Đây là khác biệt đáng chú ý so với cơ chế phân phối token của Cassandra.

Đặc biệt, **đừng lấy `PRIMARY KEY ((device_id, bucket_day), event_time)` của Cassandra làm cú pháp tạo bảng Bigtable**; hai hệ cần được thiết kế theo cơ chế riêng và kiểm tra giới hạn ở phiên bản triển khai.

## 10. Đánh đổi hiệu năng và vận hành thường gặp

Thiết kế dữ liệu theo truy vấn phải đi cùng hiểu biết về cách hệ thống hoạt động lâu dài.

### 10.1. Ghi, cập nhật và xóa

Trong các hệ kiểu log-structured storage như Cassandra, ghi có thể được gom và hợp nhất dần qua các cơ chế lưu trữ/`compaction`. Việc xóa hoặc hết hạn TTL thường tạo **tombstone**, một dấu mốc logic giúp bảo đảm các bản sao biết dữ liệu đã bị xóa. Tombstone quá nhiều có thể làm đọc tốn công và tăng áp lực compaction.

Nếu dữ liệu chỉ cần lưu 30 ngày, có thể cân nhắc chính sách TTL và chiến lược compaction phù hợp dữ liệu thời gian. Nhưng cần kiểm tra chính xác tác động của TTL lên tombstone, việc xóa phân vùng cũ, quá trình repair và bảo đảm nhất quán. Không nên nghĩ “bật TTL” là toàn bộ dữ liệu cũ biến mất vật lý tức thì.

### 10.2. Sửa dữ liệu đã phi chuẩn hóa

Giả sử tên thiết bị được chép vào mỗi bản ghi đo và cả bảng cảnh báo. Khi đổi tên thiết bị, ứng dụng có ba lựa chọn chính:

- Đọc tên từ nguồn định danh thiết bị khi hiển thị (ít lặp hơn nhưng thêm đường truy cập).
- Chấp nhận tên hiển thị trong lịch sử là **ảnh chụp tại thời điểm ghi** nếu đó là ý nghĩa nghiệp vụ.
- Cập nhật lại các bản sao được thiết kế cho đọc (phải quản lý độ trễ, xung đột và sửa sai).

Không có lựa chọn nào đúng cho mọi trường hợp. Cần quyết định **dữ liệu nào được phép cũ, trong bao lâu và ai chịu trách nhiệm đồng bộ**. Đây là mặt còn lại của việc tối ưu truy vấn bằng bảng phi chuẩn hóa.

### 10.3. Kết nối và giám sát

Ứng dụng cần chọn driver tương thích, tái sử dụng kết nối/session phù hợp, cấu hình timeout, retry có giới hạn, idempotency và xác thực. Gửi lại một thao tác không idempotent mà không kiểm soát có thể tạo kết quả sai; ngược lại, retry vô hạn làm tăng tải khi cụm đang gặp sự cố.

Các chỉ số nên quan sát gồm: độ trễ đọc/ghi theo phân vị, throughput, lỗi và timeout, kích thước phân vùng lớn nhất, mức lệch tải giữa các node, compaction backlog, số tombstone đọc phải, dung lượng, trạng thái replica/repair và chất lượng backup/restore. Thước đo cụ thể tùy sản phẩm. Một truy vấn chạy nhanh trên dữ liệu thử ít hàng chưa đủ để kết luận thiết kế phù hợp ở quy mô thực.

### 10.4. Bài toán nào không nên ép vào wide-column?

Nếu ứng dụng cần nhiều phép nối tùy ý, truy vấn lọc linh hoạt không thể dự đoán, ràng buộc tham chiếu phức tạp và các giao dịch liên bảng mạnh, **một RDBMS có thể là lựa chọn đơn giản và an toàn hơn**. Nếu nhu cầu chủ yếu là tổng hợp rất lớn theo nhiều chiều, công cụ OLAP/kho dữ liệu dạng cột có thể phù hợp hơn. Wide-column thường đáng cân nhắc khi mẫu truy vấn có thể xác định rõ, cần điều khiển cách phân vùng và sẵn sàng vận hành sự nhất quán của dữ liệu sao chép.

## 11. So sánh thiết kế quan hệ, document và wide-column trên cùng nghiệp vụ

Giả sử yêu cầu là “xem 20 phép đo mới nhất của thiết bị X”, “tìm mọi cảnh báo khu vực A” và “tính trung bình tất cả thiết bị trong tháng”:

| Mô hình | Cách thường tiếp cận | Đánh đổi cần kiểm tra |
| --- | --- | --- |
| **Quan hệ** | Một bảng phép đo theo thực thể, khóa ngoại tới thiết bị, chỉ mục theo `(device_id, event_time)`; viết truy vấn `JOIN` và tổng hợp khi cần | Khả năng mở rộng ghi/lưu trữ, phân vùng dữ liệu và chi phí truy vấn lớn phụ thuộc DBMS/cấu hình |
| **Document** | Tài liệu theo thiết bị, theo kỳ thời gian hoặc sự kiện; chọn cấu trúc lồng dựa vào cách đọc | Giới hạn kích thước tài liệu, cập nhật tài liệu lớn, truy vấn giữa tài liệu và chỉ mục |
| **Wide-column** | Bảng phép đo theo `device_id + bucket_day`; bảng cảnh báo theo `site_id + bucket_day` | Phải dự đoán truy vấn, quản lý dữ liệu lặp và phân vùng nóng/lớn |
| **OLAP / data warehouse** | Nạp sự kiện theo luồng/batch và tổng hợp theo ngày, thiết bị, khu vực | Độ trễ đồng bộ, chi phí pipeline và khác biệt giữa dữ liệu phân tích với trạng thái mới nhất |

Trong hệ thống lớn, các mô hình có thể **bổ sung** nhau. Ví dụ: Cassandra phục vụ màn hình theo thiết bị, một hệ điều hành nghiệp vụ khác quản lý thiết bị và phân quyền, còn pipeline phân tích tạo báo cáo toàn bộ lịch sử. Không cần dùng nhiều hệ nếu quy mô và yêu cầu chưa biện minh cho chi phí vận hành.

## 12. Bài thực hành thiết kế theo truy vấn

**Bối cảnh:** có 10.000 thiết bị, mỗi thiết bị gửi một sự kiện mỗi phút. Người dùng thường xem dữ liệu 60 phút gần nhất của một thiết bị, đôi khi xem lại lịch sử bảy ngày. Màn hình quản trị xem 50 cảnh báo mới nhất mỗi khu vực. Dữ liệu phép đo được giữ 90 ngày; số cảnh báo giữa các khu vực có thể rất khác nhau.

**Yêu cầu thực hành:**

1. Viết rõ ba câu hỏi có tham số đầu vào tương ứng với “thiết bị trong 60 phút”, “thiết bị trong bảy ngày” và “cảnh báo theo khu vực”.
2. Đề xuất partition key và clustering columns cho bảng phép đo. Chọn bucket theo ngày hay giờ và giải thích bằng ước lượng số sự kiện mỗi phân vùng.
3. Xác định số phân vùng cần đọc cho lịch sử bảy ngày, khi truy vấn không vượt qua kỳ chia bucket.
4. Thiết kế cách đọc cảnh báo theo khu vực: bảng thứ hai hay cơ chế khác? Nêu rủi ro nếu một khu vực có lưu lượng gấp 100 lần nơi còn lại.
5. Quyết định cách xử lý khi ghi bảng phép đo thành công nhưng pipeline ghi cảnh báo thất bại. Nêu chính sách retry, chống nhân đôi và kiểm tra chênh lệch.
6. Liệt kê ba chỉ số cần đo sau khi chạy thử tải để quyết định khóa hiện tại có hợp lý hay không.

**Gợi ý kiểm tra kết quả:** ở tốc độ 1 bản ghi/phút, một thiết bị tạo khoảng 1.440 bản ghi/ngày; bucket ngày giới hạn một phân vùng đo của thiết bị theo khoảng này, trước khi tính kích thước thực tế. Truy vấn bảy ngày thường chạm khoảng bảy phân vùng ngày nếu các mốc ngày được chọn khớp; một khoảng bảy ngày bất kỳ cắt qua ngày UTC có thể chạm **tám** phân vùng. Nếu một phân vùng khu vực/ngày nóng, chia nhỏ theo giờ hoặc shard có thể cải thiện phân phối nhưng buộc truy vấn đọc và hợp nhất kết quả nhiều phân vùng. Giải pháp đúng là giải pháp có **ước lượng**, **mẫu truy vấn thực** và **kết quả đo tải** đi kèm.

## 13. Tổng kết kiến thức cần nắm

Sau bài này, người học nên trả lời được:

1. **Wide-column lưu và truy cập dữ liệu dựa trên khóa như thế nào?** Phân biệt row key/column family trong Bigtable/HBase với partition key và clustering columns trong Cassandra.
2. **Vì sao thiết kế phải xuất phát từ câu truy vấn?** Nêu đầy đủ tham số biết trước, thứ tự dữ liệu và số phân vùng cần đọc.
3. **Vì sao chọn khóa phân vùng không chỉ để phân phối đều?** Giải thích tác động của hot partition, phân vùng không giới hạn và phân vùng quá nhỏ.
4. **Khi nào cần nhiều bảng cho cùng một sự kiện?** Nêu lợi ích truy vấn và trách nhiệm giữ các bản sao hợp lý.
5. **Những gì không nên giả định về giao dịch và nhất quán?** Phân biệt replication, consistency, ghi có điều kiện và transaction đa bảng.
6. **Khi nào nên dùng hệ khác?** Nhận diện các bài toán cần `JOIN` linh hoạt, ràng buộc quan hệ mạnh hoặc tổng hợp lịch sử quy mô lớn.

Thông điệp quan trọng nhất của mô hình họ cột rộng là: **thiết kế dữ liệu dựa trên cách ứng dụng truy cập dữ liệu**, rồi kiểm tra xem khóa và cách phân vùng có còn phù hợp khi tải, thời gian lưu và số lượng truy vấn tăng. Sự thuận tiện khi đọc theo khóa thường đi cùng trách nhiệm rõ ràng hơn trong khâu ghi, giữ nhất quán và vận hành.
