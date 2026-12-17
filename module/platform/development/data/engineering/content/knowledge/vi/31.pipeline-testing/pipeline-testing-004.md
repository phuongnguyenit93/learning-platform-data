# Đối chiếu số lượng, tổng giá trị và kết quả giữa các lớp dữ liệu

## 1. Mục tiêu và phạm vi

Trong pipeline dữ liệu, một tác vụ chạy thành công chỉ cho biết chương trình đã hoàn thành theo cơ chế của công cụ. Điều đó chưa chứng minh rằng dữ liệu nguồn đã tới đủ, phép biến đổi giữ đúng ý nghĩa nghiệp vụ, hay bảng phục vụ báo cáo thể hiện đúng từng thực thể.

**Đối chiếu dữ liệu** là kiểm tra quan hệ được kỳ vọng giữa hai hoặc nhiều biểu diễn dữ liệu, trên cùng phạm vi đã xác định. Quan hệ có thể là bằng nhau, giảm đi do lọc hợp lệ, tăng lên do tách một bản ghi thành nhiều dòng, hoặc bảo toàn một đại lượng qua phép tổng hợp.

Trong phạm vi DATA_ENGINEERING, kỹ thuật này nối việc thiết kế kho dữ liệu và lakehouse với kiểm thử các luồng thu thập, biến đổi, điều phối và vận hành. dbt, Spark hoặc bộ điều phối có thể thực thi kiểm tra; hợp đồng nghiệp vụ mới quyết định phải so sánh gì.

Sau bài học, người học có thể:

- Xác định grain, cửa sổ thời gian, snapshot và quy tắc loại trừ trước khi so sánh.
- Phân biệt số dòng vật lý, số sự kiện, số phiên bản và số thực thể nghiệp vụ.
- Lập phương trình giải thích chênh lệch giữa raw, dữ liệu chuẩn hóa và bảng tổng hợp.
- Kiểm tra tổng giá trị mà vẫn phát hiện giá trị thiếu, sai dấu, sai đơn vị và sai phân bổ.
- Tìm bản ghi thiếu, thừa, thay đổi và nhân bản khi hai tổng toàn cục vẫn bằng nhau.
- Thiết kế kết quả kiểm thử có thể dùng để chặn phát hành và điều tra sự cố.

Các số liệu dưới đây là tình huống học tập tự chứa. Code là ví dụ tham chiếu để người học đọc và thực hành trong môi trường riêng; bài viết không kèm khẳng định đã chạy các ví dụ.

## 2. Ba câu hỏi cần trả lời riêng

Một kiểm tra đối chiếu thường có ba tầng bằng chứng.

| Tầng | Câu hỏi | Ví dụ |
|---|---|---|
| Số lượng | Có đủ và đúng số đơn vị cần kiểm tra không? | Có đủ ba đơn hàng hợp lệ không? |
| Tổng giá trị | Đại lượng cần bảo toàn có đúng không? | Tổng giá trị đơn hợp lệ có bằng 400.000 VND không? |
| Kết quả | Đúng bản ghi, đúng thuộc tính và đúng phép biến đổi không? | O101 có đúng 120.000 VND và thuộc kênh web không? |

Ba tầng bổ sung cho nhau. Số lượng bằng nhau có thể che việc mất một đơn và thêm một đơn khác. Tổng bằng nhau có thể che hai sai lệch trái dấu. Đúng tập khóa có thể vẫn đi cùng sai giá trị thuộc tính.

Cũng không nên đòi mọi lớp có số dòng giống nhau. Một bảng raw chứa nhiều phiên bản của một đơn; một bảng silver giữ phiên bản mới nhất; một bảng gold chỉ giữ một dòng mỗi ngày và kênh. Sự khác biệt là có chủ đích nếu được hợp đồng giải thích và kiểm chứng.

Hãy bắt đầu bằng câu hỏi: **đại lượng nào phải bảo toàn qua cạnh biến đổi này, sau khi tính đủ các nhánh được phép?**

## 3. Hợp đồng đối chiếu: xác định cái gì được xem là cùng dữ liệu

Trước câu SQL đầu tiên, cần mô tả ít nhất các thành phần sau.

| Thành phần | Nội dung cần xác định |
|---|---|
| Grain đầu vào và đầu ra | Một dòng đại diện cho lượt giao nhận, sự kiện, đơn hàng hay nhóm báo cáo? |
| Khóa | Khóa kỹ thuật và khóa nghiệp vụ; có chấp nhận NULL hoặc trùng không? |
| Phạm vi | Dataset, partition, tenant, trạng thái, loại giao dịch và loại bản ghi |
| Thời gian | Business time, thời điểm thu thập, khoảng nửa mở và múi giờ |
| Phiên bản dữ liệu | Snapshot nguồn, phiên bản bảng đích, cutoff và watermark liên quan |
| Phép biến đổi | Deduplicate, lấy bản mới nhất, lọc, join, tổng hợp và quy đổi |
| Đơn vị đo | VND, đơn vị nhỏ nhất của tiền, số lượng sản phẩm, trọng lượng... |
| Giá trị thiếu | NULL có nghĩa gì; có được đổi thành 0 không? |
| Sai số | Chính xác hay gần đúng; ngưỡng được phê duyệt theo metric nào? |
| Tiêu chí hoàn tất | Khi nào partition được coi là đủ để kết luận? |
| Bằng chứng | Manifest, SQL hoặc code version, tổng kiểm soát, mẫu sai lệch |
| Hành động | Chặn phát hành, thử lại có điều kiện, cách ly hay điều tra |

Một biểu diễn cấu hình minh họa:

~~~yaml
reconciliation_id: orders_daily_v1
contract_version: 1
business_day: "2025-10-01"
business_timezone: Asia/Ho_Chi_Minh
window:
  start_inclusive: "2025-10-01T00:00:00+07:00"
  end_exclusive: "2025-10-02T00:00:00+07:00"
source_snapshot: source-s42
candidate_snapshot: candidate-c17
cutoff: "2025-10-02T02:00:00+07:00"
source_grain: unique_event
latest_grain: order
eligible_status: paid
currency: VND
amount_unit: dong
null_amount_policy: quarantine
count_tolerance: 0
amount_tolerance: 0
allow_empty: false
~~~

Đây là hợp đồng của tình huống, không phải định dạng chuẩn bắt buộc của một sản phẩm. Dữ liệu đến sau cutoff có thể thuộc một lần điều chỉnh tiếp theo, nhưng không được âm thầm thay đổi bằng chứng của lần chạy hiện tại.

Ngày 2025-10-01 theo múi giờ đã chọn tương ứng khoảng UTC từ 2025-09-30 17:00:00 đến trước 2025-10-01 17:00:00. Không dùng ngày UTC rồi gọi đó là cùng ngày nghiệp vụ.

## 4. Tình huống xuyên suốt: đơn hàng đi qua raw, silver và gold

Hệ thống nhận sự kiện thay đổi đơn hàng. Nguồn xuất snapshot **source-s42** với sáu sự kiện duy nhất. Khi giao nhận, một sự kiện được gửi lại một lần, nên raw có bảy dòng.

Trong bài:

- Một đơn hàng có thể có nhiều phiên bản; số phiên bản do nguồn cấp là thứ tự có thẩm quyền.
- Cùng event_id được giao lại phải có payload nghiệp vụ giống hệt nhau.
- Mỗi cặp order_id và source_version chỉ có một sự kiện hợp lệ.
- Lấy phiên bản lớn nhất của mỗi đơn trong snapshot, rồi mới phân loại.
- Đơn paid có amount khác NULL, không âm, currency VND và channel hợp lệ được đưa vào tập eligible.
- Đơn cancelled hợp lệ được loại khỏi báo cáo bán hàng.
- Bản ghi có amount NULL được cách ly; bài không tự suy ra số tiền.
- Tiền được biểu diễn bằng số nguyên đồng VND. Không có hoàn tiền, thuế hay quy đổi tỷ giá trong tình huống này.

### 4.1. Bảy dòng raw

Tất cả các dòng có business_day là 2025-10-01 và currency là VND.

| delivery_no | event_id | order_id | source_version | status | channel | amount |
|---:|---|---|---:|---|---|---:|
| 1 | E01 | O101 | 1 | paid | web | 100.000 |
| 2 | E02 | O102 | 1 | paid | app | 200.000 |
| 3 | E03 | O103 | 1 | cancelled | web | 50.000 |
| 4 | E04 | O101 | 2 | paid | web | 120.000 |
| 5 | E04 | O101 | 2 | paid | web | 120.000 |
| 6 | E05 | O104 | 1 | paid | app | NULL |
| 7 | E06 | O105 | 1 | paid | web | 80.000 |

delivery_no phân biệt lượt giao nhận; nó không thuộc payload dùng để so sánh hai sự kiện E04. Hai dòng E04 là bản giao lại giống nhau. E01 và E04 không phải bản giao lại: chúng là hai phiên bản khác nhau của O101.

### 4.2. Trạng thái mới nhất và quyết định nghiệp vụ

| order_id | Phiên bản chọn | status | amount | Kết quả |
|---|---:|---|---:|---|
| O101 | 2 | paid | 120.000 | eligible |
| O102 | 1 | paid | 200.000 | eligible |
| O103 | 1 | cancelled | 50.000 | excluded |
| O104 | 1 | paid | NULL | quarantine |
| O105 | 1 | paid | 80.000 | eligible |

Tập eligible có ba đơn và tổng 400.000 VND. Đây là kết quả kỳ vọng được xác định từ quy tắc và dữ kiện của bài, không phải tổng trực tiếp mọi dòng raw.

### 4.3. Kết quả gold kỳ vọng

Grain gold là một dòng mỗi business_day, currency và channel.

| business_day | currency | channel | order_count | amount |
|---|---|---|---:|---:|
| 2025-10-01 | VND | app | 1 | 200.000 |
| 2025-10-01 | VND | web | 2 | 200.000 |

Hai dòng gold đại diện cho ba đơn. So sánh COUNT(*) của gold bằng số đơn ở silver sẽ tạo một cảnh báo sai.

## 5. Đối chiếu số lượng bằng các phương trình có ý nghĩa

Đặt:

- R: số lượt giao nhận raw.
- E: số sự kiện duy nhất hợp lệ sau loại bản giao lại.
- D: số lượt giao lại bị loại.
- L: số đơn ở trạng thái mới nhất.
- V: số phiên bản cũ bị thay thế.
- A: số đơn eligible.
- X: số đơn excluded.
- Q: số đơn quarantine.

Với dữ liệu của bài:

~~~text
R = E + D
7 = 6 + 1

E = L + V
6 = 5 + 1

L = A + X + Q
5 = 3 + 1 + 1
~~~

Những phương trình này đúng vì các nhánh ở từng bước rời nhau và bao phủ toàn bộ đầu vào của bước đó. Nếu một đơn vừa được ghi vào eligible vừa bị quarantine, phương trình có thể báo sai; nếu một nhánh bị bỏ khỏi báo cáo, việc giải thích chênh lệch sẽ không đầy đủ.

Không lấy 7 trừ 3 rồi kết luận pipeline đã làm mất bốn đơn. Bốn dòng chênh lệch gồm một lượt giao lại, một phiên bản cũ, một đơn hủy và một đơn cách ly; chúng không cùng grain.

Một bảng kiểm soát nên lưu riêng:

| Kiểm soát | Kỳ vọng |
|---|---:|
| raw_delivery_count | 7 |
| canonical_event_count | 6 |
| duplicate_delivery_count | 1 |
| latest_order_count | 5 |
| superseded_version_count | 1 |
| eligible_order_count | 3 |
| excluded_order_count | 1 |
| quarantined_order_count | 1 |
| gold_group_count | 2 |
| Tổng order_count trong gold | 3 |

Số bản ghi và số khóa duy nhất đều cần thiết. COUNT(DISTINCT order_id) có thể vẫn bằng 3 khi một trong ba đơn bị nhân bản; COUNT(*) có thể vẫn bằng 3 khi một đơn mất và một đơn khác xuất hiện hai lần.

## 6. Đối chiếu giá trị: tổng đã biết không phải tổng đầy đủ

Các metric cần giữ cùng nhau là số dòng, số amount khác NULL, số amount NULL và tổng amount đã biết.

| Lớp hoặc tập | Số dòng | amount khác NULL | amount NULL | Tổng đã biết, VND |
|---|---:|---:|---:|---:|
| Raw delivery | 7 | 6 | 1 | 670.000 |
| Canonical event | 6 | 5 | 1 | 550.000 |
| Latest order | 5 | 4 | 1 | 450.000 |
| Eligible | 3 | 3 | 0 | 400.000 |
| Excluded cancelled | 1 | 1 | 0 | 50.000 |
| Quarantine | 1 | 0 | 1 | Không có giá trị đã biết |

Với **phần giá trị đã biết**, có thể giải thích:

~~~text
670.000 = 550.000 + 120.000 của lượt giao lại E04
550.000 = 450.000 + 100.000 của phiên bản cũ E01
450.000 = 400.000 eligible + 50.000 cancelled
~~~

Dòng cuối không chứng minh amount của O104 bằng 0. Nó chỉ phân rã các giá trị quan sát được; một giá trị vẫn đang thiếu. Không gọi 450.000 là tổng đầy đủ của năm đơn.

Trong PostgreSQL, COUNT(*) đếm dòng, COUNT(amount) bỏ qua NULL; SUM bỏ qua đầu vào NULL và trả NULL khi không có đầu vào thích hợp. Vì vậy COALESCE(SUM(amount), 0) cần đi cùng số NULL và trạng thái dữ liệu, nếu không sẽ làm tập chỉ có giá trị thiếu giống một tập có tổng bằng 0. [Tài liệu Aggregate Functions của PostgreSQL 16](https://www.postgresql.org/docs/16/functions-aggregate.html).

Với eligible, hợp đồng yêu cầu không có amount NULL. Khi điều kiện đó được kiểm tra, tổng 400.000 mới là tổng đầy đủ của tập eligible trong snapshot này.

## 7. Hai tổng khớp nhưng kết quả sai

Giả sử một candidate tạo ra dữ liệu sau:

| order_id | amount kỳ vọng | amount candidate | Candidate trừ kỳ vọng |
|---|---:|---:|---:|
| O101 | 120.000 | 110.000 | -10.000 |
| O102 | 200.000 | 210.000 | +10.000 |
| O105 | 80.000 | 80.000 | 0 |
| **Tổng** | **400.000** | **400.000** | **0** |

Candidate có đúng ba đơn, đúng ba khóa và đúng tổng toàn cục. Hai giá trị vẫn sai.

Theo channel:

| channel | amount kỳ vọng | amount candidate | Chênh lệch |
|---|---:|---:|---:|
| app | 200.000 | 210.000 | +10.000 |
| web | 200.000 | 190.000 | -10.000 |

Đối chiếu theo nhóm phát hiện trường hợp này, nhưng không bảo đảm phát hiện mọi bù trừ trong cùng nhóm. Đối chiếu từng khóa sẽ chỉ ra trực tiếp O101 và O102.

Các metric hữu ích:

~~~text
signed_net_difference = Σ(actual_i - expected_i) = 0
gross_absolute_difference = Σ|actual_i - expected_i| = 20.000
changed_order_count = 2
missing_order_count = 0
unexpected_order_count = 0
~~~

gross_absolute_difference là tổng độ lệch theo các khóa đã ghép đúng, không phải số tiền thiệt hại. Không được tự diễn giải nó thành tổn thất tài chính hay giao dịch thực tế đã sai. Nếu khóa không duy nhất, phải xử lý điều kiện đó trước khi tính metric theo khóa.

## 8. Chốt snapshot trước khi đọc các tổng kiểm soát

Một phép đối chiếu không đáng tin nếu hai phía nhìn thấy hai trạng thái khác nhau.

Ví dụ, lần kiểm tra đầu đọc nguồn trước khi O102 được điều chỉnh, nhưng đọc đích sau điều chỉnh. Chênh lệch 10.000 khi đó có thể là khác snapshot, chưa đủ bằng chứng kết luận phép biến đổi sai.

Quy trình phù hợp:

1. Chốt snapshot hoặc vị trí log nguồn.
2. Gắn các file, partition hoặc bảng trung gian với cùng manifest.
3. Tạo candidate đích từ đúng tập đầu vào đó.
4. Đọc các tổng nguồn và đích bằng phiên bản đã chốt.
5. Lưu kết quả kiểm tra cùng định danh snapshot, không chỉ cùng ngày chạy.

Nếu không thể lấy snapshot nhất quán, phải mô tả giới hạn. Một cửa sổ chờ ổn định và hai lần đọc gần nhau có thể giảm nhiễu, nhưng không tự tạo bằng chứng tương đương một snapshot nhất quán.

### 8.1. CDC không phải danh sách đơn hàng cuối cùng

Với CDC, số sự kiện insert, update và delete thường không bằng số dòng hiện có trong bảng đích. Cần đối chiếu theo ngữ nghĩa áp dụng thay đổi:

~~~text
Trạng thái đích kỳ vọng ở cutoff
= áp dụng chuỗi thay đổi hợp lệ lên trạng thái gốc
~~~

Công thức số dòng dạng “đầu kỳ + insert - delete” chỉ dùng được khi insert và delete đã được phân loại đúng theo trạng thái trước đó. Một upsert có thể tạo mới hoặc cập nhật; một delete lặp không nhất thiết làm giảm thêm một dòng.

Tình huống của bài chưa có delete. Khi bổ sung delete hoặc tombstone, hợp đồng phải nêu rõ nó có xóa khỏi trạng thái mới nhất, giữ dấu vết hay đưa vào một nhánh riêng. Không tái sử dụng nguyên phương trình của tình huống hiện tại rồi bỏ qua delete.

### 8.2. Đến muộn và điều chỉnh lại

Giả sử sau cutoff, nguồn gửi O102 phiên bản 2 với amount 210.000, vẫn thuộc ngày nghiệp vụ 2025-10-01. Đây là dữ kiện mới của một lần điều chỉnh, không phải dữ kiện trong source-s42.

Cần tạo revision mới và đối chiếu lại nguồn cùng đích của revision đó. Báo cáo cũ có thể giữ nguyên theo trạng thái lúc công bố; báo cáo điều chỉnh phải ghi rõ dữ liệu và hợp đồng đã dùng. Không ghi đè tổng kỳ vọng cũ khiến lần kiểm tra cũ đổi từ FAIL sang PASS mà không còn dấu vết.

## 9. Chọn phép đối chiếu theo loại biến đổi

| Biến đổi | Quan hệ nên kiểm tra |
|---|---|
| Sao chép cùng grain | Đủ khóa, không thừa khóa, đúng multiplicity và đúng các cột được cam kết |
| Loại bản giao lại | Raw = canonical + duplicate delivery; payload của cùng event_id không xung đột |
| Lấy phiên bản mới nhất | Đủ thực thể; phiên bản được chọn đúng thứ tự có thẩm quyền |
| Lọc nghiệp vụ | Đầu vào phân hoạch thành accepted, excluded và quarantine |
| Join many-to-one | Không tăng số dòng fact ngoài dự kiến; khóa dimension duy nhất theo điều kiện join |
| Join one-to-many | Số dòng có thể tăng; giá trị fact phải phân bổ hoặc tổng hợp theo hợp đồng |
| Tổng hợp | Tổng số thực thể và đại lượng cộng được bảo toàn theo đúng nhóm |
| Chuyển đơn vị | Áp đúng hệ số, thời điểm, chiều làm tròn và độ chính xác |
| Tạo kết quả báo cáo | Đúng nhóm, đúng metric, đúng trạng thái thiếu và đúng lịch báo cáo |

Một join dimension có hai dòng khớp cùng khóa có thể nhân đôi amount. COUNT(DISTINCT order_id) vẫn đúng trong khi COUNT(*) và SUM(amount) tăng. Vì vậy kiểm tra số khóa duy nhất không thay thế kiểm tra cardinality của join.

Với join theo thời gian, khóa dimension đúng thường gồm cả điều kiện hiệu lực. Kiểm tra duy nhất customer_id trên toàn bộ lịch sử có thể sai mục tiêu; cần kiểm tra mỗi dòng fact khớp tối đa một phiên bản dimension tại thời điểm được hợp đồng quy định.

Các đại lượng không cộng được cũng cần công thức riêng. Không cộng trực tiếp tỷ lệ hoặc lấy trung bình đơn giản của các trung bình nhóm. Muốn đối chiếu tỷ lệ, nên giữ tử số và mẫu số, rồi tính lại tỷ lệ trên phạm vi tương thích.

## 10. Bộ dữ liệu SQL tự chứa để thực hành

Các ví dụ SQL từ đây dùng cú pháp PostgreSQL 16. Đơn vị của amount_minor trong bộ dữ liệu là một đồng VND; tên cột nhắc rằng đây là số nguyên theo đơn vị đã chốt, không phải kiểu số thực.

Các đoạn trong phần 10–14 được đọc theo thứ tự, trong **cùng một phiên SQL**. Chúng dùng bảng tạm trong một transaction; cuối phần 14 có ROLLBACK. Đây là bộ dữ liệu học tập, không phải lệnh áp vào bảng sản xuất.

### 10.1. Tạo raw và xác định sự kiện canonical

~~~sql
BEGIN;

CREATE TEMP TABLE raw_order_deliveries (
    delivery_no integer NOT NULL,
    event_id text NOT NULL,
    order_id text NOT NULL,
    source_version integer NOT NULL,
    business_day date NOT NULL,
    status text,
    currency text,
    channel text,
    amount_minor bigint
) ON COMMIT DROP;

INSERT INTO raw_order_deliveries VALUES
    (1, 'E01', 'O101', 1, DATE '2025-10-01',
        'paid', 'VND', 'web', 100000),
    (2, 'E02', 'O102', 1, DATE '2025-10-01',
        'paid', 'VND', 'app', 200000),
    (3, 'E03', 'O103', 1, DATE '2025-10-01',
        'cancelled', 'VND', 'web', 50000),
    (4, 'E04', 'O101', 2, DATE '2025-10-01',
        'paid', 'VND', 'web', 120000),
    (5, 'E04', 'O101', 2, DATE '2025-10-01',
        'paid', 'VND', 'web', 120000),
    (6, 'E05', 'O104', 1, DATE '2025-10-01',
        'paid', 'VND', 'app', NULL),
    (7, 'E06', 'O105', 1, DATE '2025-10-01',
        'paid', 'VND', 'web', 80000);

CREATE TEMP TABLE canonical_events ON COMMIT DROP AS
SELECT DISTINCT
    event_id,
    order_id,
    source_version,
    business_day,
    status,
    currency,
    channel,
    amount_minor
FROM raw_order_deliveries;

-- Sau DISTINCT toàn bộ payload, event_id còn trùng nghĩa là
-- một định danh sự kiện đang gắn với nhiều payload khác nhau.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM canonical_events
        GROUP BY event_id
        HAVING COUNT(*) > 1
    ) THEN
        RAISE EXCEPTION 'Conflicting payloads for one event_id';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM canonical_events
        GROUP BY order_id, source_version
        HAVING COUNT(*) > 1
    ) THEN
        RAISE EXCEPTION 'Ambiguous order version';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM canonical_events
        WHERE source_version < 1
    ) THEN
        RAISE EXCEPTION 'Invalid source version';
    END IF;
END
$$;
~~~

SELECT DISTINCT ở đây loại các lượt giao lại có cùng toàn bộ payload. Nó không được dùng tùy tiện để che lỗi nhân bản ở mọi lớp. Nếu hai dòng cùng event_id có amount khác nhau, cả hai còn lại và điều kiện kiểm tra sẽ chặn quá trình.

Ràng buộc NOT NULL trong bảng tạm làm ví dụ ngắn hơn. Trong raw sản xuất, có thể giữ bản ghi lỗi nguyên trạng rồi kiểm tra và chuyển nhánh; không được đánh rơi bản ghi lỗi chỉ vì schema chuẩn hóa không nhận nó.

### 10.2. Chọn latest trước khi lọc trạng thái

~~~sql
CREATE TEMP TABLE latest_orders ON COMMIT DROP AS
WITH ranked AS (
    SELECT
        event_id,
        order_id,
        source_version,
        business_day,
        status,
        currency,
        channel,
        amount_minor,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY source_version DESC
        ) AS version_rank
    FROM canonical_events
),
selected AS (
    SELECT
        event_id,
        order_id,
        source_version,
        business_day,
        status,
        currency,
        channel,
        amount_minor
    FROM ranked
    WHERE version_rank = 1
)
SELECT
    *,
    CASE
        WHEN amount_minor IS NULL
          OR amount_minor < 0
          OR currency IS DISTINCT FROM 'VND'
          OR status IS NULL
          OR status NOT IN ('paid', 'cancelled')
          OR channel IS NULL
          OR channel NOT IN ('app', 'web')
            THEN 'quarantine'
        WHEN status = 'cancelled'
            THEN 'excluded'
        WHEN status = 'paid'
            THEN 'eligible'
        ELSE 'quarantine'
    END AS disposition
FROM selected;

CREATE TEMP TABLE eligible_orders ON COMMIT DROP AS
SELECT
    order_id, business_day, currency, channel, amount_minor
FROM latest_orders
WHERE disposition = 'eligible';
~~~

Việc chọn latest có thứ tự xác định vì điều kiện trước đó bảo đảm một sự kiện duy nhất cho mỗi order_id và source_version. Không thêm một tie-breaker ngẫu nhiên để “giải quyết” dữ liệu phiên bản mâu thuẫn.

Phải chọn latest trước khi lọc paid. Nếu phiên bản đầu là paid nhưng phiên bản mới nhất là cancelled, lọc paid trước sẽ làm phiên bản cũ sống lại trong báo cáo. Trường hợp này cần một fixture riêng khi mở rộng bộ kiểm thử.

### 10.3. Tạo oracle và candidate có lỗi bù trừ

Oracle là kết quả kỳ vọng độc lập cho fixture. Nó được khai báo trực tiếp từ dữ kiện nghiệp vụ, thay vì sao chép SELECT của candidate rồi gọi kết quả đó là expected.

~~~sql
CREATE TEMP TABLE expected_orders (
    order_id text NOT NULL,
    business_day date NOT NULL,
    currency text NOT NULL,
    channel text NOT NULL,
    amount_minor bigint NOT NULL
) ON COMMIT DROP;

INSERT INTO expected_orders VALUES
    ('O101', DATE '2025-10-01', 'VND', 'web', 120000),
    ('O102', DATE '2025-10-01', 'VND', 'app', 200000),
    ('O105', DATE '2025-10-01', 'VND', 'web', 80000);

CREATE TEMP TABLE candidate_bad ON COMMIT DROP AS
SELECT
    order_id,
    business_day,
    currency,
    channel,
    CASE
        WHEN order_id = 'O101' THEN amount_minor - 10000
        WHEN order_id = 'O102' THEN amount_minor + 10000
        ELSE amount_minor
    END AS amount_minor
FROM expected_orders;

CREATE TEMP TABLE gold_candidate_bad ON COMMIT DROP AS
SELECT
    business_day,
    currency,
    channel,
    COUNT(*) AS order_count,
    SUM(amount_minor) AS amount_minor
FROM candidate_bad
GROUP BY business_day, currency, channel;
~~~

candidate_bad cố ý chứa hai giá trị sai để minh họa giới hạn của đối chiếu tổng. eligible_orders là kết quả biến đổi đúng trên fixture; expected_orders là bảng kỳ vọng; hai vai trò không được tráo đổi trong báo cáo.

## 11. SQL kiểm tra số lượng và tính duy nhất

### 11.1. Quan sát các lớp

~~~sql
SELECT *
FROM (
    SELECT
        1 AS stage_order,
        'raw_delivery' AS stage,
        COUNT(*) AS row_count,
        COUNT(amount_minor) AS known_amount_count,
        COUNT(*) FILTER (WHERE amount_minor IS NULL) AS null_amount_count,
        SUM(amount_minor) AS known_amount_sum
    FROM raw_order_deliveries

    UNION ALL

    SELECT
        2, 'canonical_event', COUNT(*), COUNT(amount_minor),
        COUNT(*) FILTER (WHERE amount_minor IS NULL), SUM(amount_minor)
    FROM canonical_events

    UNION ALL

    SELECT
        3, 'latest_order', COUNT(*), COUNT(amount_minor),
        COUNT(*) FILTER (WHERE amount_minor IS NULL), SUM(amount_minor)
    FROM latest_orders

    UNION ALL

    SELECT
        4, 'eligible_order', COUNT(*), COUNT(amount_minor),
        COUNT(*) FILTER (WHERE amount_minor IS NULL), SUM(amount_minor)
    FROM eligible_orders
) AS metrics
ORDER BY stage_order;
~~~

Kết quả kỳ vọng theo thứ tự là:

~~~text
raw_delivery:    row_count=7, known=6, null=1, sum=670000
canonical_event: row_count=6, known=5, null=1, sum=550000
latest_order:    row_count=5, known=4, null=1, sum=450000
eligible_order:  row_count=3, known=3, null=0, sum=400000
~~~

### 11.2. Đối chiếu với manifest của nguồn

Manifest của source-s42 cam kết sáu sự kiện duy nhất, một amount NULL và tổng phần đã biết bằng 550.000. Nó không cam kết raw chỉ nhận sáu lượt giao.

~~~sql
WITH expected AS (
    SELECT
        6::bigint AS event_count,
        1::bigint AS null_amount_count,
        550000::numeric AS known_amount_sum
),
actual AS (
    SELECT
        COUNT(*) AS event_count,
        COUNT(*) FILTER (WHERE amount_minor IS NULL) AS null_amount_count,
        SUM(amount_minor) AS known_amount_sum
    FROM canonical_events
)
SELECT
    e.event_count AS expected_event_count,
    a.event_count AS actual_event_count,
    e.null_amount_count AS expected_null_count,
    a.null_amount_count AS actual_null_count,
    e.known_amount_sum AS expected_known_sum,
    a.known_amount_sum AS actual_known_sum
FROM expected e
CROSS JOIN actual a
WHERE e.event_count IS DISTINCT FROM a.event_count
   OR e.null_amount_count IS DISTINCT FROM a.null_amount_count
   OR e.known_amount_sum IS DISTINCT FROM a.known_amount_sum;
~~~

Trên fixture, truy vấn phải trả không dòng. Đây mới là kiểm soát mức tổng; nó chưa chứng minh đúng từng event_id hoặc payload. Nếu nguồn cung cấp danh sách khóa hoặc checksum theo partition, có thể bổ sung kiểm tra sâu hơn.

### 11.3. Kiểm tra khóa trước khi ghép hai phía

~~~sql
SELECT 'expected' AS side, order_id, COUNT(*) AS occurrences
FROM expected_orders
GROUP BY order_id
HAVING COUNT(*) > 1

UNION ALL

SELECT 'candidate_bad', order_id, COUNT(*)
FROM candidate_bad
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Truy vấn này phải trả không dòng. Khóa NULL cần kiểm tra riêng trên các bảng thực tế nếu schema không chặn sẵn.

Nếu một khóa xuất hiện hai lần ở mỗi phía, FULL JOIN theo khóa có thể tạo bốn cặp. Không diễn giải bốn cặp đó là bốn thực thể sai. Hãy chặn kiểm tra từng khóa khi điều kiện duy nhất chưa đạt, hoặc đổi sang grain đầy đủ được hợp đồng xác nhận.

## 12. SQL đối chiếu tổng và nhóm

### 12.1. Hai kiểm soát tổng đều không phát hiện candidate_bad

~~~sql
WITH expected AS (
    SELECT COUNT(*) AS row_count, SUM(amount_minor) AS amount_sum
    FROM expected_orders
),
actual AS (
    SELECT COUNT(*) AS row_count, SUM(amount_minor) AS amount_sum
    FROM candidate_bad
)
SELECT
    e.row_count AS expected_count,
    a.row_count AS actual_count,
    e.amount_sum AS expected_sum,
    a.amount_sum AS actual_sum,
    e.row_count = a.row_count AS count_equal,
    e.amount_sum = a.amount_sum AS amount_equal
FROM expected e
CROSS JOIN actual a;
~~~

Kết quả kỳ vọng là expected_count=actual_count=3, expected_sum=actual_sum=400000 và cả hai cờ đều true. Chỉ được báo hai metric đó khớp; không được từ hai cờ suy ra toàn bộ candidate đúng.

### 12.2. Đối chiếu gold với tổng hợp từ oracle cùng grain

~~~sql
WITH expected AS (
    SELECT
        business_day,
        currency,
        channel,
        COUNT(*) AS order_count,
        SUM(amount_minor) AS amount_minor,
        1 AS present
    FROM expected_orders
    GROUP BY business_day, currency, channel
),
actual AS (
    SELECT *, 1 AS present
    FROM gold_candidate_bad
)
SELECT
    COALESCE(e.business_day, a.business_day) AS business_day,
    COALESCE(e.currency, a.currency) AS currency,
    COALESCE(e.channel, a.channel) AS channel,
    e.order_count AS expected_order_count,
    a.order_count AS actual_order_count,
    e.amount_minor AS expected_amount,
    a.amount_minor AS actual_amount
FROM expected e
FULL OUTER JOIN actual a
    ON e.business_day = a.business_day
   AND e.currency = a.currency
   AND e.channel = a.channel
WHERE e.present IS NULL
   OR a.present IS NULL
   OR e.order_count IS DISTINCT FROM a.order_count
   OR e.amount_minor IS DISTINCT FROM a.amount_minor
ORDER BY business_day, currency, channel;
~~~

Kết quả kỳ vọng có hai nhóm sai: app có 210.000 thay vì 200.000; web có 190.000 thay vì 200.000. order_count vẫn đúng ở cả hai nhóm.

Các khóa nhóm trong fixture đều khác NULL. Nếu hợp đồng cho phép một chiều nhóm NULL, điều kiện JOIN phải dùng phép so sánh null-safe hoặc một biểu diễn nhóm được quy định rõ; không tự đổi NULL thành chuỗi rỗng vì hai giá trị có thể mang ý nghĩa khác nhau.

## 13. SQL tìm bản ghi thiếu, thừa và thay đổi

Sau khi xác minh khóa khác NULL và duy nhất ở cả hai phía, FULL OUTER JOIN cho phép phân biệt ba loại sai lệch.

~~~sql
SELECT
    COALESCE(e.order_id, a.order_id) AS order_id,
    CASE
        WHEN e.order_id IS NULL THEN 'unexpected'
        WHEN a.order_id IS NULL THEN 'missing'
        ELSE 'changed'
    END AS difference_type,
    e.business_day AS expected_day,
    a.business_day AS actual_day,
    e.currency AS expected_currency,
    a.currency AS actual_currency,
    e.channel AS expected_channel,
    a.channel AS actual_channel,
    e.amount_minor AS expected_amount,
    a.amount_minor AS actual_amount
FROM expected_orders e
FULL OUTER JOIN candidate_bad a
    ON e.order_id = a.order_id
WHERE e.order_id IS NULL
   OR a.order_id IS NULL
   OR e.business_day IS DISTINCT FROM a.business_day
   OR e.currency IS DISTINCT FROM a.currency
   OR e.channel IS DISTINCT FROM a.channel
   OR e.amount_minor IS DISTINCT FROM a.amount_minor
ORDER BY order_id;
~~~

Kết quả kỳ vọng có hai dòng:

| order_id | difference_type | expected_amount | actual_amount |
|---|---|---:|---:|
| O101 | changed | 120.000 | 110.000 |
| O102 | changed | 200.000 | 210.000 |

Ở đây order_id là khóa đầy đủ của snapshot đơn hàng đã chọn. Nếu hệ thống chỉ bảo đảm order_id duy nhất trong một tenant, JOIN phải bao gồm tenant_id. Bỏ một thành phần khóa có thể ghép hai thực thể khác nhau hoặc tạo quan hệ nhiều-nhiều.

Trong PostgreSQL, IS DISTINCT FROM so sánh cả trường hợp có NULL: NULL với NULL được xem là không khác, NULL với giá trị được xem là khác. Chỉ viết e.amount <> a.amount có thể bỏ qua khác biệt liên quan NULL vì kết quả điều kiện trở thành UNKNOWN. [Tài liệu Comparison Functions and Operators của PostgreSQL 16](https://www.postgresql.org/docs/16/functions-comparison.html).

### 13.1. Đo chênh lệch trên các khóa đã ghép

~~~sql
SELECT
    COUNT(*) FILTER (
        WHERE e.amount_minor IS DISTINCT FROM a.amount_minor
    ) AS changed_amount_count,
    SUM(a.amount_minor - e.amount_minor) AS signed_net_difference,
    SUM(ABS(a.amount_minor - e.amount_minor)) AS gross_absolute_difference
FROM expected_orders e
JOIN candidate_bad a
    ON e.order_id = a.order_id;
~~~

Kết quả kỳ vọng: changed_amount_count=2, signed_net_difference=0, gross_absolute_difference=20000.

Câu này chỉ đo các khóa có mặt ở cả hai phía. Nó không thay thế thống kê missing và unexpected. Nếu bỏ mất O101, INNER JOIN sẽ loại O101 khỏi phép đo; một báo cáo chỉ chứa metric trên cặp đã ghép có thể trông tốt dù dữ liệu thiếu.

Với số lớn ngoài phạm vi số nguyên cố định, cần ép sang kiểu đủ rộng trước phép trừ và ABS. Không chỉ chọn kiểu rộng cho SUM trong khi phép trừ ở từng dòng đã có thể tràn.

## 14. Đối chiếu toàn bộ kết quả bằng multiset

Một **set** chỉ quan tâm có hay không một dòng phân biệt. Một **multiset**, còn gọi là bag, quan tâm cả số lần xuất hiện của dòng đó.

Nếu expected có một dòng O101 và actual có hai dòng O101 giống hệt nhau, phép so sánh set có thể xem hai phía bằng nhau. Phép so sánh multiset sẽ giữ lại một lần xuất hiện thừa.

Khi đầu ra có grain hợp lệ nhưng không có khóa duy nhất thuận tiện, hoặc khi cần phát hiện toàn bộ multiplicity, có thể so sánh phép chiếu cột nghiệp vụ theo hai chiều.

### 14.1. Candidate sai: mỗi chiều còn hai dòng

~~~sql
SELECT 'expected_only' AS side, d.*
FROM (
    SELECT order_id, business_day, currency, channel, amount_minor
    FROM expected_orders

    EXCEPT ALL

    SELECT order_id, business_day, currency, channel, amount_minor
    FROM candidate_bad
) AS d

UNION ALL

SELECT 'actual_only' AS side, d.*
FROM (
    SELECT order_id, business_day, currency, channel, amount_minor
    FROM candidate_bad

    EXCEPT ALL

    SELECT order_id, business_day, currency, channel, amount_minor
    FROM expected_orders
) AS d
ORDER BY side, order_id;
~~~

Kết quả kỳ vọng gồm bốn dòng chênh lệch: hai dòng giá trị đúng chỉ có ở expected và hai dòng giá trị sai chỉ có ở actual. Đây vẫn là hai order_id thay đổi, không phải bốn đơn bị ảnh hưởng.

### 14.2. Kết quả biến đổi đúng: không còn dòng ở cả hai chiều

~~~sql
SELECT 'expected_only' AS side, d.*
FROM (
    SELECT order_id, business_day, currency, channel, amount_minor
    FROM expected_orders

    EXCEPT ALL

    SELECT order_id, business_day, currency, channel, amount_minor
    FROM eligible_orders
) AS d

UNION ALL

SELECT 'actual_only' AS side, d.*
FROM (
    SELECT order_id, business_day, currency, channel, amount_minor
    FROM eligible_orders

    EXCEPT ALL

    SELECT order_id, business_day, currency, channel, amount_minor
    FROM expected_orders
) AS d;
~~~

Truy vấn trên phải trả không dòng theo dữ kiện của bài. Kết luận có phạm vi: eligible_orders khớp expected_orders về năm cột đã chọn và multiplicity trong fixture này. Nó không kiểm tra các cột không được chọn, các ngày khác hoặc mọi trường hợp của quy tắc nghiệp vụ.

Kết thúc phiên thực hành SQL:

~~~sql
ROLLBACK;
~~~

ROLLBACK kết thúc transaction và loại các bảng tạm được tạo trong transaction của bài. Không dùng phần thực hành này như một script triển khai.

## 15. Tiền tệ, NULL và sai số phải có chính sách riêng

### 15.1. Không cộng lẫn đơn vị

Tổng 100 VND và 100 USD không có ý nghĩa như một tổng tiền chung. Đối chiếu nguyên tệ phải nhóm theo currency; đối chiếu tiền quy đổi phải chốt nguồn tỷ giá, ngày áp dụng, chiều quy đổi và cách làm tròn.

Tương tự, “100” có thể là 100 đồng, 100 cent hoặc 100 nghìn đồng. Kiểu dữ liệu giống nhau không chứng minh cùng đơn vị.

Với tiền hoặc số đo cần độ chính xác thập phân, chọn số nguyên theo đơn vị đã quy định hoặc decimal/numeric có precision và scale phù hợp. Không chuyển qua số thực nhị phân rồi mặc định tổng phải bằng nhau tuyệt đối.

### 15.2. Làm tròn từng dòng khác làm tròn sau tổng

Giả sử hai dòng có giá trị quy đổi chính xác là 0,005 và 0,005 đơn vị tiền. Với quy tắc làm tròn half-up tới hai chữ số thập phân:

~~~text
Làm tròn từng dòng rồi cộng:
0,01 + 0,01 = 0,02

Cộng rồi làm tròn:
round(0,010) = 0,01
~~~

Chênh lệch không tự chứng minh một phía có bug. Phải kiểm tra hợp đồng yêu cầu cách nào. Bộ kiểm thử cần dùng cùng quy tắc làm tròn đã được công bố; không đặt ngưỡng rộng để bỏ qua một quy tắc chưa được xác định.

### 15.3. NULL, chuỗi rỗng và số 0 là ba trạng thái khác nhau

- NULL có thể biểu thị thiếu, chưa biết hoặc chưa áp dụng; ý nghĩa phải được định nghĩa.
- Số 0 có thể là một giá trị nghiệp vụ hợp lệ.
- Chuỗi rỗng có thể là dữ liệu lỗi hoặc một trạng thái riêng trong hệ nguồn.

Không dùng COALESCE hoặc chuẩn hóa chuỗi chỉ để làm hai phía trông giống nhau. Chuẩn hóa là một phép biến đổi cần được cam kết và kiểm thử.

Trong fixture, O104 bị quarantine vì amount NULL. Việc excluded hoặc quarantine có thể là hành vi đúng của pipeline, nhưng tỷ lệ quarantine và khả năng nguồn gửi thiếu vẫn là các tín hiệu cần vận hành. “Đã cách ly đúng” không có nghĩa dữ liệu đầu vào không còn vấn đề.

### 15.4. Ngưỡng sai số cần có công thức

Một chính sách minh họa cho metric x có thể là:

~~~text
difference = |actual - expected|
allowed = max(absolute_tolerance, relative_tolerance × |expected|)
metric_pass = difference <= allowed
~~~

Đây là một lựa chọn chính sách, không phải công thức mặc định cho mọi hệ thống. Hai điều kiện dùng OR, AND hoặc tổng hai ngưỡng sẽ tạo hành vi khác nhau; phải viết rõ.

Ví dụ với absolute_tolerance=1 và relative_tolerance=0,001:

| expected | actual | difference | allowed | Kết luận theo chính sách |
|---:|---:|---:|---:|---|
| 1.000 | 1.001 | 1 | 1 | PASS |
| 1.000 | 1.002 | 2 | 1 | FAIL |
| 0 | 0,5 | 0,5 | 1 | PASS |
| -1.000 | -999 | 1 | 1 | PASS |

Không lấy expected làm mẫu số mà không xử lý 0 và giá trị âm. Một tỷ lệ chênh lệch “vô hạn” do expected=0 không nên là lỗi kỹ thuật làm mất toàn bộ báo cáo.

Trong fixture đơn hàng, tiền đã là số nguyên đồng và phép biến đổi không làm tròn, nên ngưỡng amount bằng 0. Count, khóa thiếu và khóa trùng cũng yêu cầu chính xác. Một ngưỡng tổng tiền không được áp sang kiểm tra tính duy nhất.

## 16. Tập rỗng, partition thiếu và độ bao phủ

Khi cả nguồn và đích đều rỗng, COUNT(*) bằng nhau và tổng sau COALESCE có thể cùng bằng 0. Trường hợp đó chỉ PASS khi hợp đồng cho phép rỗng và có bằng chứng hai phía đã được đọc đầy đủ.

Ba tình huống khác nhau:

| Tình huống | Diễn giải phù hợp |
|---|---|
| Nguồn xác nhận ngày không có giao dịch; đích rỗng; allow_empty=true | Có thể PASS |
| File nguồn dự kiến chưa đến; đích rỗng | Chưa đủ điều kiện, không PASS |
| Nguồn có giao dịch; truy vấn hai phía cùng lọc nhầm ngày | Có thể giả vờ khớp; phải kiểm tra scope và manifest |

Để biết partition nào chưa được kiểm tra, cần một danh sách nghĩa vụ độc lập. Nếu chỉ GROUP BY trên những dòng hiện có, một partition vắng hoàn toàn sẽ không sinh dòng metric và có thể biến mất khỏi dashboard.

Ví dụ ngày nghiệp vụ cần ba partition theo vùng A, B, C. Bảng nghĩa vụ phải có cả ba trước khi LEFT JOIN metric quan sát được. Nếu chỉ A và B có kết quả, coverage là 2/3. Không gọi hai partition PASS là toàn bộ ngày PASS.

Một trạng thái kiểm tra nên phân biệt:

- **PASS:** có đủ điều kiện, đã đo và đạt hợp đồng.
- **FAIL:** đã đo hợp lệ và phát hiện vi phạm.
- **UNKNOWN hoặc NOT_READY:** chưa đủ đầu vào, snapshot chưa chốt hoặc chưa có bằng chứng.
- **ERROR:** truy vấn hoặc bộ kiểm tra không hoàn thành.
- **SKIPPED:** kiểm tra chủ động không chạy theo một quyết định được ghi lại.

Tên trạng thái có thể khác tùy nền tảng, nhưng UNKNOWN, ERROR và SKIPPED không được quy thành PASS khi tổng hợp.

Đếm coverage trên các nghĩa vụ bắt buộc đã được chọn cho snapshot; không đếm mỗi lần retry là một nghĩa vụ mới. Nếu một kiểm tra chạy lại ba lần, cần quy tắc chọn kết quả có thẩm quyền cho lần phát hành, đồng thời giữ lịch sử các lần thử.

## 17. Thực hiện đối chiếu multiset trong Spark

Spark phù hợp khi cần kiểm tra trên dữ liệu phân tán, nhưng vẫn phải giữ nguyên hợp đồng về snapshot, schema và grain.

Ví dụ dưới đây là đoạn PySpark tham chiếu. Hai DataFrame expected và actual đã được nạp từ các snapshot cố định; schema đã được xác minh là order_id string, business_day date, currency string, channel string và amount_minor long. Việc nạp dữ liệu phụ thuộc storage của dự án nên không nằm trong đoạn mã.

~~~python
columns = [
    "order_id",
    "business_day",
    "currency",
    "channel",
    "amount_minor",
]

expected_projected = expected.select(*columns)
actual_projected = actual.select(*columns)

expected_only = expected_projected.exceptAll(actual_projected)
actual_only = actual_projected.exceptAll(expected_projected)

expected_only_occurrences = expected_only.count()
actual_only_occurrences = actual_only.count()

multiset_equal = (
    expected_only_occurrences == 0
    and actual_only_occurrences == 0
)

summary = {
    "expected_only_occurrences": expected_only_occurrences,
    "actual_only_occurrences": actual_only_occurrences,
    "multiset_equal": multiset_equal,
}
~~~

Chọn cột theo danh sách cố định ở cả hai phía giúp tránh lệch thứ tự. Không lấy mọi cột bằng dấu sao khi một phía còn ingestion_timestamp hoặc run_id, trong khi phía kia không có hoặc có giá trị khác theo thiết kế.

Spark SQL hỗ trợ EXCEPT ALL để giữ multiplicity; EXCEPT thông thường chỉ xét các dòng phân biệt. Hai phía cần cùng số cột và kiểu dữ liệu tương thích. Có thể dùng hai phép EXCEPT ALL theo hai chiều như phần SQL để xác định hai multiset bằng nhau hay không. [Tài liệu Set Operators của Spark](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-setops.html).

Trong set operation của Spark, các giá trị NULL được xử lý theo phép so sánh null-safe. Điều này khác điều kiện bằng thông thường trong JOIN. Nếu chuyển từ set operation sang JOIN, cần bảo toàn ngữ nghĩa NULL theo hợp đồng thay vì giả định hai cách luôn giống nhau. [Tài liệu NULL Semantics của Spark](https://spark.apache.org/docs/latest/sql-ref-null-semantics.html).

### 17.1. Kiểm tra schema trước dữ liệu

Nếu actual.amount_minor là string và expected.amount_minor là long, không tự ép kiểu rồi bỏ qua các dòng chuyển đổi thất bại. Hãy ghi nhận:

1. Schema đầu vào và schema cam kết.
2. Số bản ghi không thể chuyển đổi.
3. Quy tắc cho dấu phân cách, scale, timezone hoặc biểu diễn ngày.
4. Schema sau chuẩn hóa được dùng để so sánh.

Một phép cast biến dữ liệu xấu thành NULL có thể làm hai phía cùng NULL và tạo khớp giả. Nếu cast là một phần hợp đồng, kết quả lỗi cast phải được theo dõi riêng.

### 17.2. Chi phí thực thi không thay đổi tiêu chí đúng

Đối chiếu multiset toàn bộ thường cần trao đổi dữ liệu giữa các executor. Với dữ liệu lớn, có thể đối chiếu metric và checksum theo partition trước, rồi điều tra sâu vùng sai. Tuy nhiên:

- Partition chưa được đọc vẫn là khoảng trống coverage.
- Một sample khớp không chứng minh toàn bộ dữ liệu khớp.
- Hai checksum bằng nhau là bằng chứng kiểm soát theo phương pháp hash, không phải chứng minh toán học rằng không thể có va chạm.
- Nếu chỉ chạy đối chiếu chi tiết ở partition có checksum khác, báo cáo phải nêu rõ phương pháp và giới hạn đó.
- Cache giúp giảm đọc lặp, nhưng không tự thay thế snapshot nhất quán của storage.

Không collect toàn bộ chênh lệch lên driver. Lưu số lượng tổng và bảng chênh lệch có giới hạn truy cập; chỉ lấy mẫu có kiểm soát phục vụ điều tra.

## 18. Đưa đối chiếu vào dbt

Trong dbt, một singular data test có thể là truy vấn trả về các dòng vi phạm. Khi không có dòng vi phạm, assertion của test đạt. Các kiểm tra không NULL và duy nhất có thể dùng generic data tests; đối chiếu nhiều cột hoặc nhiều lớp thường cần SQL riêng. [Tài liệu Data tests của dbt](https://docs.getdbt.com/docs/build/data-tests).

### 18.1. Kiểm tra tiền điều kiện

Ví dụ YAML minh họa, không phụ thuộc fixture SQL tạm phía trên:

~~~yaml
version: 2

models:
  - name: candidate_orders_for_run
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique
      - name: amount_minor
        data_tests:
          - not_null

  - name: recon_expected_orders_for_run
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique
      - name: amount_minor
        data_tests:
          - not_null
~~~

Hai model phải đại diện cho cùng phạm vi và snapshot đã chốt. Tên “for_run” chỉ thể hiện ý định; cấu hình và manifest thực tế mới bảo đảm việc chọn đúng lần chạy.

### 18.2. Singular test đối chiếu từng đơn

Nội dung minh họa cho tests/assert_order_reconciliation.sql:

~~~sql
with expected as (
    select
        order_id, business_day, currency, channel, amount_minor
    from {{ ref('recon_expected_orders_for_run') }}
),
actual as (
    select
        order_id, business_day, currency, channel, amount_minor
    from {{ ref('candidate_orders_for_run') }}
)
select
    coalesce(e.order_id, a.order_id) as order_id,
    e.amount_minor as expected_amount,
    a.amount_minor as actual_amount,
    e.channel as expected_channel,
    a.channel as actual_channel
from expected e
full outer join actual a
    on e.order_id = a.order_id
where e.order_id is null
   or a.order_id is null
   or e.business_day is distinct from a.business_day
   or e.currency is distinct from a.currency
   or e.channel is distinct from a.channel
   or e.amount_minor is distinct from a.amount_minor
~~~

Ví dụ dùng cú pháp so sánh của PostgreSQL; adapter và engine khác cần biểu thức tương đương. Theo hướng dẫn dbt, singular test không thêm dấu chấm phẩy cuối truy vấn. [Hướng dẫn singular data tests của dbt](https://docs.getdbt.com/docs/build/data-tests).

dbt không tự làm oracle độc lập chỉ vì SQL nằm trong thư mục tests. Nếu model expected chép lại cùng công thức sai với actual, hai phía có thể khớp và cùng sai.

Bộ điều phối cần quy định gate rõ ràng: tiền điều kiện đạt, phạm vi sẵn sàng, rồi mới dùng kết quả đối chiếu để quyết định phát hành. Không giả định các test độc lập sẽ tự chạy tuần tự theo thứ tự trình bày trong YAML. Khi kiểm tra khóa thất bại, kết quả JOIN từng khóa chưa đủ điều kiện để được diễn giải như một thống kê thực thể chính xác.

## 19. Checksum và hash: bằng chứng hỗ trợ có điều kiện

Với hàng tỷ dòng, đối chiếu từng dòng ở mọi lần chạy có thể tốn kém. Checksum theo partition giúp phát hiện vùng có dấu hiệu sai và thu hẹp điều tra. Cần thiết kế nó trên biểu diễn dữ liệu có quy tắc.

### 19.1. Canonical hóa trước khi hash

Hai giá trị nghiệp vụ bằng nhau có thể có chuỗi biểu diễn khác nhau:

- 1, 1.0 và 1.00.
- Timestamp cùng thời điểm nhưng khác offset.
- Chuỗi có ký tự xuống dòng hoặc dấu phân cách.
- Chuỗi Unicode nhìn giống nhau nhưng khác mã hóa.
- NULL, chuỗi rỗng và chuỗi chứa chữ “NULL”.

Hợp đồng hash phải xác định:

1. Danh sách và thứ tự cột.
2. Kiểu và scale của từng cột.
3. Biểu diễn timestamp và múi giờ.
4. Cách mã hóa NULL khác chuỗi rỗng.
5. Cách mã hóa cấu trúc, độ dài và dấu phân cách.
6. Cách biểu diễn array và map nếu có.
7. Phiên bản quy tắc canonical hóa và thuật toán hash.

Không ghép chuỗi một cách mơ hồ. Chẳng hạn, ghép không phân cách làm hai bộ ("ab", "c") và ("a", "bc") đều thành "abc". Một định dạng có độ dài hoặc serializer có schema sẽ tránh loại mơ hồ này.

Không chuẩn hóa dữ liệu quá mức chỉ để checksum khớp. Nếu viết thường channel là phép biến đổi được cho phép thì có thể canonical hóa theo hợp đồng; nếu phân biệt hoa thường là yêu cầu nghiệp vụ, việc viết thường sẽ che sai lệch.

### 19.2. Hash một dòng chưa phải hash một tập

Với multiset, số lần xuất hiện phải được giữ lại. Một tổng XOR của row hash có thể triệt tiêu hai bản sao giống nhau; chỉ lưu nó sẽ không bảo vệ multiplicity. Một tổng hash hữu hạn cũng có thể va chạm.

Các lựa chọn kiểm soát thường kết hợp:

- Số dòng vật lý.
- Số khóa khác nhau, nếu có khóa.
- Số NULL của cột quan trọng.
- Tổng các đại lượng cộng được theo đơn vị.
- Hash theo quy tắc cố định, gắn với partition.
- Đối chiếu chi tiết định kỳ hoặc theo mức quan trọng.

Khi cần digest không phụ thuộc thứ tự, phải thiết kế cách kết hợp bảo toàn mục tiêu multiset. Khi dùng digest trên một chuỗi dòng đã sắp xếp, cần thứ tự đầy đủ và ổn định; sắp xếp theo một khóa bị trùng chưa đủ để cố định thứ tự các payload khác nhau.

Hash bằng nhau giúp tăng độ tin cậy theo phương pháp đã chọn. Nó không chứng minh phép biến đổi đúng về nghiệp vụ nếu cả hai phía cùng dùng sai công thức, sai scope hoặc cùng nhận dữ liệu thiếu.

## 20. Thiết kế oracle và kiểm tra bộ kiểm thử

Đối chiếu giữa hai lớp trả lời “hai biểu diễn có quan hệ đúng theo hợp đồng không?”. Nếu cả hai cùng sai do dùng một logic chung, đối chiếu có thể không phát hiện.

Có thể kết hợp ba nguồn bằng chứng:

| Nguồn | Điểm mạnh | Giới hạn |
|---|---|---|
| Manifest hoặc control total từ nguồn | Phát hiện thiếu dữ liệu trước khi biến đổi | Có thể dùng grain và cutoff khác; thường không kiểm tra hết thuộc tính |
| Oracle trên fixture nhỏ | Kỳ vọng có thể tính và giải thích thủ công | Chỉ bao phủ các tình huống đã thiết kế |
| Cài đặt độc lập hoặc hệ thống đối chứng | Có thể phát hiện hồi quy ở dữ liệu thực | Vẫn có thể dùng cùng giả định sai hoặc bị lệch thời điểm |

Độc lập không bắt buộc là dùng ngôn ngữ khác. Một công thức đơn giản được suy từ quy tắc nghiệp vụ và fixture nhỏ có thể tốt hơn một bản sao phức tạp của code sản xuất.

### 20.1. Bộ tình huống cần có

| Tình huống | Kết quả kiểm thử nên quan sát |
|---|---|
| Dữ liệu fixture đúng | Khớp oracle ở từng khóa và multiset |
| E04 được giao thêm một lần, payload giống nhau | Raw tăng một; canonical và eligible không đổi |
| Cùng E04 nhưng amount khác | Chặn vì event_id xung đột |
| Hai event_id khác nhau cùng O101/version 2 | Chặn vì phiên bản mơ hồ |
| Paid phiên bản cũ, cancelled phiên bản mới | Đơn bị excluded; không hồi sinh bản paid cũ |
| Amount NULL | Vào quarantine; không biến thành 0 |
| Mất O105 ở candidate | Một khóa missing; count và sum thay đổi |
| Thêm một dòng O101 giống hệt | Kiểm tra duy nhất và multiset phát hiện |
| O101 giảm 10.000, O102 tăng 10.000 | Tổng toàn cục khớp; đối chiếu nhóm và từng khóa thất bại |
| Hai đơn cùng channel bù trừ | Nhóm có thể khớp; từng khóa vẫn thất bại |
| Đổi currency nhưng giữ số tiền | Kiểm tra thuộc tính hoặc nhóm currency phát hiện |
| Hai phía rỗng, partition nguồn chưa đến | NOT_READY hoặc UNKNOWN |
| Cùng tập dòng nhưng thứ tự vật lý khác | Đối chiếu multiset vẫn khớp |
| Dữ liệu đến sau cutoff | Không đổi snapshot cũ; tạo lần đối chiếu revision mới |

Đây là kế hoạch test cho người học hoặc nhóm phát triển; không phải báo cáo đã thực thi các trường hợp.

### 20.2. Kiểm tra bất biến và quan hệ biến hình

Một số quan hệ giúp kiểm tra bộ biến đổi mà không cần liệt kê mọi đầu ra:

- Đổi thứ tự các lượt giao nhận không được đổi kết quả nếu thứ tự có thẩm quyền nằm trong source_version.
- Thêm một bản giao lại giống hệt không được đổi tập canonical hoặc latest.
- Chạy lại cùng snapshot không được tạo thêm đơn hoặc cộng thêm amount vào candidate.
- Tách một partition thành hai phần rời nhau rồi hợp nhất phải cho cùng kết quả, nếu quy tắc deduplicate và latest được áp trên phạm vi đầy đủ.
- Với tổng hợp cộng được, tổng các nhóm phải bằng tổng của cùng tập eligible.

Điều kiện “phạm vi đầy đủ” rất quan trọng. Nếu hai phiên bản của một order nằm ở hai phần khác nhau và mỗi phần tự lấy latest rồi giữ cả hai, việc hợp nhất có thể sai. Quan hệ biến hình phải phản ánh đúng vị trí áp dụng phép biến đổi.

Các bất biến này bổ sung cho oracle, không thay thế việc kiểm tra ý nghĩa business_day, status hoặc amount.

## 21. Đặt kiểm thử trong luồng điều phối và phát hành

Một mô hình thao tác phù hợp là tạo candidate riêng, kiểm tra candidate, rồi mới đưa candidate đã đạt vào điểm đọc của người dùng.

~~~mermaid
flowchart TD
    A["Chốt snapshot và manifest"] --> B["Tạo raw canonical và candidate"]
    B --> C["Kiểm tra schema, khóa và scope"]
    C --> D{"Đủ điều kiện đối chiếu?"}
    D -->|Không| U["Ghi UNKNOWN hoặc ERROR; giữ bằng chứng"]
    D -->|Có| E["Đối chiếu số lượng, giá trị và kết quả"]
    E --> F{"Mọi nghĩa vụ bắt buộc đạt?"}
    F -->|Không| Q["Giữ candidate; điều tra sai lệch"]
    F -->|Có| P["Phát hành đúng candidate đã kiểm tra"]
~~~

Không sửa dữ liệu candidate sau kiểm tra rồi dùng kết quả PASS cũ để phát hành. Một thay đổi dữ liệu, code hoặc hợp đồng có liên quan cần một kết quả kiểm tra tương ứng.

### 21.1. Ràng buộc kết quả kiểm tra với đối tượng phát hành

Manifest phát hành cần liên kết ít nhất:

~~~yaml
release_id: orders-20251001-r1
contract_version: orders_daily_v1
source_snapshot: source-s42
candidate_snapshot: candidate-c17
code_revision: transform-v1
reconciliation_run_id: recon-20251002-0200-01
required_checks:
  - source_manifest
  - key_preconditions
  - count_bridge
  - amount_bridge
  - eligible_order_result
  - gold_result
~~~

Các định danh trên là giá trị minh họa. Kết quả PASS chỉ cho candidate_snapshot và scope đã ghi, không cho mọi bảng có cùng tên logic.

### 21.2. Chính sách phát hành không chỉ dựa vào một phép bằng

Trong fixture, một đơn bị quarantine. Có thể xảy ra đồng thời:

- Kiểm tra phân loại PASS vì O104 đã được cách ly đúng.
- Đối chiếu eligible PASS vì ba đơn còn lại đúng.
- Cảnh báo chất lượng nguồn mở vì có amount bị thiếu.
- Gate nghiệp vụ vẫn chặn nếu chính sách không cho phép bất kỳ quarantine nào.

Như vậy cần tách kết quả của một assertion với quyết định phát hành tổng thể. Một phép đối chiếu PASS không tự cấp quyền bỏ qua một nghĩa vụ chất lượng khác.

### 21.3. Retry có lý do

Nếu nguồn chưa hoàn tất và hợp đồng quy định chờ watermark, có thể thử lại sau khi điều kiện sẵn sàng thay đổi. Nếu candidate_bad có hai amount sai ổn định, chạy lại cùng code trên cùng snapshot không phải một cách sửa.

Mỗi retry phải giữ định danh attempt, nguyên nhân, đầu vào và thời gian. Không chỉ giữ lần cuối thành công rồi xóa các lần thất bại, vì lịch sử có thể giúp giải thích sự cố.

Nếu cần ngoại lệ, ngoại lệ phải chỉ rõ check, snapshot, phạm vi, lý do, người có thẩm quyền và thời hạn. Không biến ngoại lệ thành ngưỡng mặc định rộng hơn cho mọi lần chạy sau.

## 22. Báo cáo có thể dùng để điều tra

Một báo cáo tốt giúp trả lời ba câu: dữ liệu nào được kiểm tra, bằng chứng nào cho thấy sai, và ai cần xử lý.

Ví dụ báo cáo candidate_bad:

~~~yaml
reconciliation_run_id: recon-20251002-0200-01
contract_version: orders_daily_v1
source_snapshot: source-s42
candidate_snapshot: candidate-bad-example
business_day: "2025-10-01"
currency: VND
amount_unit: dong
preconditions: PASS
readiness: READY
checks:
  source_manifest:
    status: PASS
    event_count: 6
    null_amount_count: 1
    known_amount_sum: 550000
  eligible_count:
    status: PASS
    expected: 3
    actual: 3
  eligible_global_amount:
    status: PASS
    expected: 400000
    actual: 400000
  eligible_key_result:
    status: FAIL
    missing_order_count: 0
    unexpected_order_count: 0
    changed_order_count: 2
    signed_net_difference: 0
    gross_absolute_difference: 20000
  eligible_multiset:
    status: FAIL
    expected_only_occurrences: 2
    actual_only_occurrences: 2
  gold_result:
    status: FAIL
    changed_group_count: 2
release_decision: BLOCK
~~~

Đây là báo cáo kỳ vọng từ fixture cố ý sai, không phải kết quả chạy thực tế.

Không ghi “đã đối chiếu 400.000 VND nên dữ liệu chính xác”. Hãy ghi “tổng eligible khớp 400.000 VND, nhưng hai order_id sai amount; candidate bị chặn”.

### 22.1. Bằng chứng cần giữ

- Định danh và phiên bản của nguồn, candidate, contract và code.
- Phạm vi thời gian, timezone, predicate lọc và danh sách partition.
- Số dòng trước và sau từng bước, cùng các nhánh excluded/quarantine.
- Số NULL, tổng theo đơn vị và các metric chênh lệch.
- Trạng thái tiền điều kiện và trạng thái hoàn tất dữ liệu.
- Bảng sai lệch hoặc vị trí bằng chứng, có giới hạn truy cập phù hợp.
- Thời điểm bắt đầu, kết thúc, lỗi thực thi và các attempt liên quan.

Không đưa toàn bộ dữ liệu nhạy cảm vào log chỉ để thuận tiện debug. Một mẫu giới hạn nên giữ khóa hoặc định danh có thể truy vết trong vùng được kiểm soát; sample cần ghi rõ là sample, còn tổng số sai lệch lấy từ toàn bộ phạm vi kiểm tra.

### 22.2. Dashboard cần giữ chiều phân tích

Nên hiển thị kết quả theo cạnh pipeline, partition, ngày nghiệp vụ, currency và nhóm quan trọng. Một tổng toàn cục duy nhất dễ che các sai lệch bù trừ.

Nếu dashboard hiển thị “tỷ lệ kiểm tra đạt”, hãy chỉ rõ:

- Mẫu số là số nghĩa vụ bắt buộc nào.
- Bao nhiêu nghĩa vụ đã được đo hợp lệ.
- Bao nhiêu FAIL, UNKNOWN, ERROR hoặc SKIPPED.
- Có gate quan trọng nào đang chặn phát hành.

Một trăm kiểm tra nhỏ PASS không bù cho một kiểm tra kết quả thanh toán FAIL. Không dùng phần trăm tổng hợp thay cho tiêu chí bắt buộc của từng sản phẩm dữ liệu.

## 23. Runbook khi có chênh lệch

### Bước 1: xác nhận phép so sánh hợp lệ

Kiểm tra snapshot, cutoff, phạm vi, timezone, code revision và trạng thái nguồn. Xác nhận hai phía có cùng grain và đơn vị.

Nếu sai snapshot hoặc scope, ghi rõ kết quả cũ không đủ điều kiện diễn giải. Chạy lại đúng phạm vi và giữ dấu vết lần đo lỗi, thay vì gọi chênh lệch cũ là một lỗi dữ liệu đã được sửa.

### Bước 2: xác định lớp đầu tiên lệch hợp đồng

Đọc chuỗi kiểm soát từ nguồn xuống:

~~~text
Nguồn → raw/canonical → latest → eligible → gold → lớp phục vụ
~~~

Nếu manifest nguồn và canonical đã lệch số event, ưu tiên điều tra thu thập. Nếu eligible đúng oracle mà gold sai, tập trung vào tổng hợp, join và vật liệu hóa gold.

“Lớp đầu tiên phát hiện lệch” là vùng điều tra ban đầu, chưa luôn là nguyên nhân gốc. Một kiểm soát nguồn chưa đủ sâu có thể bỏ sót lỗi đã có từ trước.

### Bước 3: phân loại hình dạng sai lệch

| Dấu hiệu | Hướng kiểm tra |
|---|---|
| Thiếu khóa | File chưa đến, predicate sai, join làm rơi dòng, delete không đúng |
| Thừa khóa | Retry không idempotent, scope rộng, bản ghi không được phép |
| Khóa đúng nhưng nhân bản | Join nhiều-nhiều, append lặp, deduplicate sai grain |
| Count đúng, tổng sai | Amount, đơn vị, dấu, rounding, phiên bản |
| Count và tổng đúng, từng khóa sai | Bù trừ, ghép nhầm khóa, phân bổ sai |
| Chỉ một nhóm sai | Mapping dimension, partition, timezone, filter nhóm |
| Tất cả cùng lệch theo một tỷ lệ | Hệ số đơn vị, tỷ giá, nhân bản có hệ thống |
| Chỉ có NULL tăng | Cast lỗi, cột nguồn đổi, join không khớp, thiếu giá trị |

Đây là gợi ý điều tra, không phải suy luận chắc chắn. Cần đối chiếu bản ghi và code liên quan để xác nhận.

### Bước 4: giữ candidate và sửa ở đúng lớp

Không tự tăng tolerance vì chênh lệch “có vẻ nhỏ”. Không xóa dòng sai khỏi báo cáo kiểm tra để có PASS. Nếu cần cách ly, nhánh cách ly phải được hợp đồng cho phép và xuất hiện trong phương trình số lượng.

Sửa logic, sửa cấu hình hoặc bổ sung đầu vào theo nguyên nhân. Với lỗi thu thập, backfill phải dùng phạm vi rõ ràng; với lỗi biến đổi, dựng candidate mới từ snapshot được chốt.

### Bước 5: đối chiếu lại candidate mới

Kết quả mới cần chứng minh các check bắt buộc đạt trên đúng candidate mới. Giữ mối liên hệ giữa sự cố, lần sửa và revision phát hành.

Nếu dữ liệu sai từng được phục vụ, việc đánh giá ảnh hưởng và điều chỉnh đầu ra là công việc tiếp theo. Đối chiếu phát hiện chênh lệch không tự chứng minh người dùng đã thấy hoặc đã hành động theo dữ liệu đó.

## 24. Bài tập thực hành

Các bài 1–8 dùng đúng fixture chính, trừ khi đề nêu thay đổi. Không cộng các biến thể độc lập vào cùng một kết quả.

1. Tính R, E, D, L, V, A, X và Q. Viết ba phương trình số lượng và giải thích grain ở từng dòng.
2. Tính tổng amount đã biết ở raw, canonical, latest và eligible. Vì sao không được gọi tổng latest là tổng đầy đủ của năm đơn?
3. Candidate_bad có những metric nào PASS và những kiểm tra nào FAIL? Tính signed_net_difference và gross_absolute_difference.
4. Kết quả EXCEPT ALL theo hai chiều của candidate_bad có bao nhiêu dòng? Vì sao không diễn giải tổng số dòng đó thành số đơn thay đổi?
5. Viết thêm kiểm tra xác nhận mỗi order ở latest thuộc đúng một trong ba disposition. Nêu thêm điều kiện để phép kiểm tra không bỏ sót một order biến mất trước latest.
6. Một pipeline lọc paid trước khi lấy phiên bản mới nhất. Thiết kế fixture tối thiểu có một đơn và hai phiên bản để phát hiện lỗi.
7. Cho biết số dòng gold, tổng order_count trong gold và tổng amount trong gold của kết quả đúng. So sánh nào trực tiếp với eligible là hợp lệ?
8. Nếu O104 được đổi thành amount=0 chỉ để khớp tổng, những thông tin nào đã bị mất?

Các bài sau là biến thể riêng, không sửa dữ kiện chính:

9. Thêm một bản sao giống hệt O101 vào actual eligible đúng. So sánh set và multiset khác nhau thế nào? Các metric count, distinct key và amount có kết quả gì?
10. Trong một tập đúng riêng, thay O101 từ 120.000 thành 110.000 và O105 từ 80.000 thành 90.000; giữ O102. Tổng toàn cục và tổng theo channel có phát hiện không?
11. Một manifest yêu cầu các partition A, B, C; chỉ A và B có kết quả PASS. Tính coverage đo được và nêu trạng thái phát hành khi C bắt buộc.
12. Hai phía cùng rỗng, allow_empty=false. Có đủ điều kiện PASS không? Cần tìm bằng chứng nào trước?
13. Với chính sách ngưỡng ở phần 15, expected=2.000, actual=2.002 và actual=2.003 cho kết quả gì?
14. Một giá trị timestamp là 2025-09-30T18:00:00Z. Nó có nằm trong ngày nghiệp vụ 2025-10-01 của fixture không?
15. Tự viết một báo cáo ngắn cho candidate_bad, tách kết quả đối chiếu, quyết định phát hành và ảnh hưởng thực tế đã được chứng minh.

## 25. Hướng tự đối chiếu bài tập

### Bài 1–4: số lượng và giá trị

1. R=7, E=6, D=1, L=5, V=1, A=3, X=1, Q=1. Ba phương trình là 7=6+1, 6=5+1 và 5=3+1+1. Lượt giao lại, phiên bản cũ và đơn nghiệp vụ là những đơn vị khác nhau.
2. Các tổng đã biết lần lượt là 670.000, 550.000, 450.000 và 400.000 VND. Latest có một amount NULL, nên 450.000 chưa bao gồm giá trị chưa biết của O104.
3. Count, tập khóa và tổng eligible toàn cục đều khớp. Kiểm tra amount từng khóa, multiset và tổng theo channel thất bại. signed_net_difference=0; gross_absolute_difference=20.000 VND.
4. Mỗi chiều còn hai dòng, tổng bốn occurrence chênh lệch. Chúng đại diện cho phiên bản đúng và sai của hai order_id, nên changed_order_count=2.

### Bài 5–8: thứ tự biến đổi và grain

5. Có thể đếm mỗi order_id cùng số nhánh disposition rồi đòi đúng một nhánh thuộc tập cho phép. Tuy nhiên còn phải so sánh tập khóa của latest với tập order_id kỳ vọng từ canonical; chỉ kiểm tra những dòng đang có trong latest không phát hiện một order đã biến mất hoàn toàn.
6. Dùng O201/version 1/paid và O201/version 2/cancelled với cùng ngày và amount hợp lệ. Kết quả đúng là O201 excluded. Lọc paid trước sẽ chọn nhầm phiên bản 1.
7. Gold có hai dòng nhóm, tổng order_count=3 và tổng amount=400.000. So tổng order_count với số đơn eligible và so tổng amount với amount eligible là hợp lệ trong hợp đồng này. COUNT(*) của gold không phải số đơn.
8. Làm mất sự phân biệt giữa thiếu amount và amount thực sự bằng 0, đồng thời thay đổi quyết định quarantine. Tổng có thể không đổi, nhưng điều đó không hợp thức hóa việc bịa dữ kiện.

### Bài 9–12: multiplicity và độ bao phủ

9. Actual có bốn dòng, ba order_id khác nhau và tổng amount=520.000 VND. Set có thể giống expected; multiset có một occurrence O101 thừa. Kiểm tra khóa duy nhất và count cũng thất bại.
10. Cả tổng toàn cục và tổng theo channel vẫn khớp: hai thay đổi cùng nằm ở web và bù nhau. Đối chiếu từng khóa hoặc multiset phát hiện O101 và O105 thay đổi.
11. Coverage đo được là 2/3. C chưa có bằng chứng nên không được coi PASS; khi C là nghĩa vụ bắt buộc, phát hành chưa đạt điều kiện.
12. Chưa đủ điều kiện PASS. Cần kiểm tra manifest, đầu vào dự kiến, predicate, snapshot và lý do không có dòng. Nếu nguồn thực sự rỗng nhưng hợp đồng cấm rỗng, đó là vi phạm cần xử lý theo hợp đồng.

### Bài 13–15: sai số, thời gian và diễn giải

13. allowed=max(1; 0,001×2.000)=2. actual=2.002 có chênh lệch 2 nên PASS; actual=2.003 có chênh lệch 3 nên FAIL.
14. Timestamp đó tương ứng 2025-10-01 01:00:00+07:00, nằm trong khoảng ngày nghiệp vụ của fixture.
15. Một mô tả đủ chính xác: “Candidate có ba đơn và tổng eligible 400.000 VND, nhưng O101 và O102 sai amount; hai nhóm channel sai, nên bị chặn. Chưa có bằng chứng candidate đã được phục vụ hoặc gây giao dịch thực tế sai.” Không suy ra tổn thất 20.000 VND từ gross_absolute_difference.

## 26. Mẫu thiết kế kiểm thử cho một cạnh pipeline

Trước khi triển khai, có thể điền mẫu sau vào tài liệu của sản phẩm dữ liệu:

~~~text
Cạnh pipeline:
  Từ dataset/snapshot nào tới dataset/snapshot nào?

Phạm vi:
  Ngày nghiệp vụ, timezone, tenant và partition bắt buộc là gì?

Grain:
  Một dòng đầu vào và đầu ra đại diện cho đơn vị nào?
  Khóa đầy đủ có duy nhất và khác NULL không?

Quy tắc:
  Dedupe, version selection, filter, join và aggregate theo thứ tự nào?
  Bản ghi bị loại hoặc lỗi đi vào nhánh nào?

Số lượng:
  Phương trình nào phải đúng?
  Danh sách khóa hoặc số multiplicity nào cần đối chiếu?

Giá trị:
  Đại lượng nào cộng được?
  Đơn vị, currency, NULL, sign và rounding được định nghĩa ra sao?

Kết quả:
  So sánh cột nào?
  Theo khóa, multiset hay cả hai?
  Oracle đến từ đâu và độc lập ở mức nào?

Độ bao phủ:
  Điều gì chứng minh mọi partition bắt buộc đã được đọc?
  Khi dữ liệu rỗng hoặc chưa sẵn sàng thì trạng thái là gì?

Vận hành:
  Kết quả gắn với candidate nào?
  Check nào chặn phát hành?
  Bằng chứng lưu ở đâu và ai xử lý sai lệch?
~~~

Mẫu này có ích khi thiết kế mới, nâng cấp code hoặc chuyển một luồng batch sang xử lý gần thời gian thực. Với xử lý liên tục, cùng nguyên tắc được áp cho các cửa sổ hoặc revision đã có điều kiện hoàn tất, thay vì đòi hai bảng đang thay đổi phải bằng nhau tại một thời điểm đọc ngẫu nhiên.

## 27. Ghi nhớ và tài liệu tham khảo

Một phép đối chiếu đáng tin cần có **cùng scope, cùng snapshot, đúng grain và một quan hệ kỳ vọng rõ ràng**. Số lượng, tổng giá trị và kết quả từng bản ghi là ba lớp bằng chứng khác nhau.

Trong fixture, 7 lượt giao raw trở thành 6 sự kiện, 5 đơn mới nhất, 3 đơn eligible và 2 nhóm gold. Các số khác nhau là đúng vì đã được giải thích. Candidate có ba đơn và tổng 400.000 VND vẫn sai ở hai đơn; chỉ nhìn tổng sẽ bỏ qua lỗi.

Các tài liệu kỹ thuật dùng để xác định ngữ nghĩa công cụ:

- [PostgreSQL 16 — Aggregate Functions](https://www.postgresql.org/docs/16/functions-aggregate.html): hành vi các hàm tổng hợp.
- [PostgreSQL 16 — Comparison Functions and Operators](https://www.postgresql.org/docs/16/functions-comparison.html): phép so sánh có xét NULL.
- [Spark — Set Operators](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-setops.html): EXCEPT, EXCEPT ALL và điều kiện schema.
- [Spark — NULL Semantics](https://spark.apache.org/docs/latest/sql-ref-null-semantics.html): ngữ nghĩa NULL trong biểu thức và phép toán tập.
- [dbt — Add data tests to your DAG](https://docs.getdbt.com/docs/build/data-tests): generic và singular data tests.

Các ngưỡng, quy tắc phân loại, manifest và quyết định phát hành trong bài là thiết kế của tình huống học tập. Khi áp dụng vào một hệ thống thực, chúng phải được thay bằng hợp đồng cụ thể của sản phẩm dữ liệu; tài liệu công cụ không tự xác định đúng sai nghiệp vụ cho pipeline.
