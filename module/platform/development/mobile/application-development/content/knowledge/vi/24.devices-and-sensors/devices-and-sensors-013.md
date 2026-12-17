# Đối chiếu khoảng thời gian và nguồn mẫu khi điện thoại và đồng hồ cùng ghi nhận hoạt động

> **Chương:** Thiết bị và cảm biến  
> **Bối cảnh kỹ thuật:** Phát triển ứng dụng di động native trên Android/iOS, kết nối SDK và kho dữ liệu sức khỏe với nhiều nguồn cảm biến, xử lý khoảng thời gian, phân quyền, lưu trữ ngoại tuyến và tác vụ đồng bộ nền.  
> **Tình huống thực hành:** `doi-chieu-buoc-chan` — Đối chiếu mẫu bước chân giữa điện thoại và đồng hồ. Dữ liệu ở đây là **dữ liệu tổng hợp để học**, không phải hồ sơ sức khỏe của người thật.

Một người có thể mang **điện thoại** và đeo **đồng hồ thông minh** trong cùng một buổi đi bộ. Cả hai thiết bị đều ghi lại bước chân, rồi dữ liệu được chuyển qua ứng dụng hoặc nền tảng sức khỏe. Nếu ứng dụng lấy tất cả bản ghi và cộng ngay, bước chân trong khoảng được đo hai lần sẽ bị **đếm trùng**. Nếu ứng dụng cứ thấy bản ghi đồng hồ là bỏ tất cả bản ghi điện thoại trong ngày, những khoảng chỉ có điện thoại lại bị **mất dữ liệu**.

Việc đối chiếu vì thế phải trả lời đồng thời bốn câu hỏi: **mẫu nào thực sự là cùng một bản ghi**, **các khoảng thời gian giao nhau ở mức nào**, **nguồn nào được ưu tiên trong khoảng đã có đủ dữ liệu**, và **ứng dụng có quyền đọc đủ nguồn để đưa ra kết luận hay chưa**. Đây là bài học về dữ liệu đo theo thời gian và provenance, không chỉ về phép cộng.

Một điều cần giữ xuyên suốt: **không được chia số bước theo tỷ lệ thời gian nếu chưa có quy tắc được xác minh**. Ví dụ 900 bước trong 10 phút không chứng minh mỗi phút có 90 bước, cũng không chứng minh một nửa khoảng tương ứng đúng 450 bước. Đồng hồ và điện thoại có thuật toán phát hiện bước, độ trễ và cách phân đoạn khác nhau.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Đọc một mẫu cảm biến dưới dạng **source, sample_id, start, end, steps**, phân biệt **sample identity** với **khoảng thời gian** và **thiết bị vật lý**.
2. Dùng khoảng **bao đầu, loại cuối** (half-open interval) để xác định giao nhau, trùng khít, liền kề và chỉ chồng lấn một phần.
3. **Khử trùng theo cặp (source, sample_id)** trước mọi phép tổng hợp; nhận diện cùng ID nhưng payload xung đột.
4. Chọn **watch** khi phone và watch cùng phủ trọn một khoảng đã xác định, giữ **phone** nếu khoảng đó chỉ có phone và ngược lại.
5. Tính đúng tình huống `doi-chieu-buoc-chan`: **4 mẫu duy nhất, 3.380 bước thô sau khử trùng và 2.480 bước sau áp dụng ưu tiên nguồn**; re-import không thay đổi.
6. Đánh dấu các mẫu **chồng lấn một phần** là cần chính sách riêng, không tự cộng/trừ/chia tỷ lệ.
7. Đối chiếu nguồn, thời gian và quyền đọc khi tích hợp **Android Health Connect** hoặc **Apple HealthKit** mà không mặc định hai hệ thống có cùng ngữ nghĩa.
8. Thiết kế pipeline có **idempotency, kiểm soát quyền, lưu bản ghi gốc, giải thích cách chọn mẫu và xử lý dữ liệu ngoại tuyến**.
9. Viết unit tests/integration tests/device tests chứng minh quy tắc đối chiếu và giới hạn của từng bằng chứng.

## 1. Vấn đề nghiệp vụ: hai thiết bị không phải hai lần vận động

### 1.1. Điện thoại và đồng hồ có thể cùng đo một sự kiện

Điện thoại thường dùng cảm biến chuyển động, bộ đếm bước hoặc dữ liệu do ứng dụng khác ghi vào kho sức khỏe. Đồng hồ cũng có cảm biến, thuật toán nhận dạng hoạt động và các kênh đồng bộ riêng. Khi cả hai cùng đi theo người dùng, hai bản ghi có thể mô tả **cùng khoảng vận động**, nhưng số bước khác nhau vì vị trí thiết bị, thuật toán, chất lượng tín hiệu hoặc cách hệ thống đóng gói sample.

Vì vậy:

- **Một bước chân vật lý** có thể xuất hiện ở hai nguồn.
- **Một bản ghi bước chân** có thể tổng hợp nhiều bước trong một khoảng.
- **Hai bản ghi có cùng thời gian** chưa chắc là cùng một bản ghi kỹ thuật.
- **Hai bản ghi của cùng nguồn** chưa chắc trùng nhau; một nguồn có thể xuất nhiều mẫu khác ID.
- **Khử trùng bản ghi** và **giải quyết chồng lấn hoạt động** là hai công đoạn khác nhau.

Không thể suy rằng dữ liệu đồng hồ luôn đúng hơn dữ liệu điện thoại. Trong **bài thực hành này**, ưu tiên đồng hồ là **quy tắc sản phẩm được giao**, không phải kết luận khoa học áp dụng cho mọi người dùng và mọi thiết bị.

### 1.2. Bốn tầng dữ liệu

| Tầng | Ví dụ | Trách nhiệm |
| --- | --- | --- |
| **Nguồn cảm biến** | Điện thoại, đồng hồ | Đo chuyển động và tạo thông tin hoạt động. |
| **Nguồn ghi vào kho** | Ứng dụng đồng hồ, ứng dụng điện thoại, dịch vụ đồng bộ | Cung cấp sample và metadata nguồn; có thể khác thiết bị thực. |
| **Kho nền tảng** | Health Connect trên Android, HealthKit trên hệ sinh thái Apple | Lưu/truy vấn dữ liệu trong phạm vi quyền, có mô hình nguồn và thời gian riêng. |
| **Ứng dụng tổng hợp** | Màn hình “Bước chân hôm nay” | Khử trùng, áp dụng chính sách nguồn, xử lý thiếu dữ liệu và hiển thị kết quả có giải thích. |

Trong thực tế, **source=watch** trong bộ dữ liệu bài tập đã được xác nhận theo giả định. Nhưng với dữ liệu SDK thật, **package name, bundle identifier, tên ứng dụng, nguồn ghi dữ liệu và thiết bị thu thập** có thể không trùng một-một. Không tự coi mọi bản ghi của một package là đồng hồ hoặc mọi bản ghi HealthKit không có device là điện thoại.

### 1.3. Hai phép toán không được nhập làm một

**Khử trùng identity:** Cùng source và cùng sample_id xuất hiện nhiều lần do import lại/callback lặp. Giữ đúng một bản nếu nội dung nhất quán.

**Chọn nguồn cho một khoảng:** Hai mẫu có ID khác nhau, nguồn khác nhau, nhưng cùng mô tả 07:00–07:10. Theo chính sách đề bài, chọn watch thay phone cho **khoảng đó**.

Sơ đồ:

~~~mermaid
flowchart TD
    A["Bản ghi nhập: có thể lặp ID và chồng thời gian"] --> B["Kiểm tra schema, đơn vị, thời gian và provenance"]
    B --> C["Khử trùng (source, sample_id)"]
    C --> D["Phát hiện interval trùng khít, liền kề, giao nhau"]
    D --> E{"Có overlap chưa có quy tắc?"}
    E -->|Có| F["NEEDS_POLICY: không tự chia bước"]
    E -->|Không| G["Ưu tiên watch khi cùng interval; còn lại dùng nguồn hiện có"]
    G --> H["Tổng đã đối chiếu + dấu vết mẫu được chọn"]
~~~

**Không thay thứ tự:** nếu cộng trước rồi khử trùng, duplicate import đã làm số thô sai. Nếu bỏ tất cả phone sample khi có bất kỳ watch sample trong ngày, số cuối sẽ thiếu các khoảng chỉ có phone.

## 2. Dữ liệu gốc của tình huống `doi-chieu-buoc-chan`

### 2.1. Dữ kiện bắt buộc

**Tất cả mẫu thuộc cùng ngày, cùng múi giờ; mỗi khoảng `[start, end)` bao đầu và loại cuối.** Đơn vị là **bước (steps)**. Dữ liệu theo đúng thứ tự nhận:

| Dòng nhập | source | sample_id | start | end | steps |
| ---: | --- | --- | --- | --- | ---: |
| 1 | phone | P1 | 07:00 | 07:10 | 900 |
| 2 | watch | W1 | 07:00 | 07:10 | 960 |
| 3 | watch | W1 | 07:00 | 07:10 | 960 |
| 4 | phone | P2 | 07:10 | 07:20 | 700 |
| 5 | watch | W2 | 07:20 | 07:30 | 820 |

**Quy tắc được giao:**

1. Khử trùng theo **(source, sample_id)**.
2. Khi phone và watch **cùng phủ trọn một interval**, ưu tiên **watch**.
3. Khi interval **chỉ có một nguồn**, chọn nguồn đó.
4. **Re-import cùng dữ liệu không thay đổi** kết quả.
5. Khi **hai khoảng chỉ chồng lấn một phần**, phải nói rõ **cần quy tắc riêng**; không tự phân bổ steps theo tỷ lệ thời gian.
6. Đối chiếu API Health Connect/HealthKit về **nguồn, khoảng và quyền đọc**.
7. **Thiếu quyền đọc không đồng nghĩa 0 bước**.

### 2.2. Vì sao các cặp trùng cần xử lý khác nhau?

Hai dòng W1 có **cùng source, sample_id, thời gian và số bước**: đó là **một mẫu được nhận hai lần**, không phải hai lần đi bộ.

Ngược lại, P1 và W1 có **cùng thời gian nhưng khác source/sample_id và steps**, nên **không phải cùng identity**. Hai mẫu vẫn tồn tại trong dữ liệu gốc; quy tắc **ưu tiên watch** chỉ áp dụng ở tầng tổng hợp để tránh tính cả hai cho cùng interval.

P2 và W2 chỉ **liền kề về thời gian**, không overlap có độ dài dương; cả hai đều được chọn. Ranh giới 07:20 nằm ở **cuối P2 và đầu W2**, theo `[start,end)` không bị tính hai lần chỉ vì cùng một mốc giờ.

### 2.3. Kết quả mong đợi cần chứng minh

| Bước | Kết quả cần đạt |
| --- | --- |
| Số dòng nhận | **5** |
| Số mẫu duy nhất theo `(source, sample_id)` | **4**: phone/P1, watch/W1, phone/P2, watch/W2 |
| Tổng steps sau khử trùng, **chưa** áp ưu tiên | **3.380** |
| Khoảng 07:00–07:10 | **watch/W1 = 960**; phone/P1 = 900 không đưa vào tổng đã đối chiếu |
| Khoảng 07:10–07:20 | **phone/P2 = 700** |
| Khoảng 07:20–07:30 | **watch/W2 = 820** |
| Tổng đã đối chiếu | **960 + 700 + 820 = 2.480** |
| Import đúng dữ liệu thêm lần nữa | **Vẫn 4 mẫu duy nhất và 2.480 bước** |

Hai phép cộng có ý nghĩa khác nhau: **3.380** là tổng của các **mẫu kỹ thuật duy nhất** trước đối chiếu, còn **2.480** là tổng theo **quy tắc ưu tiên nguồn**. Không đổi nhãn hai con số hoặc lấy 3.380 làm “bước thực tế” sau de-duplication nguồn.

### 2.4. Câu hỏi trước khi triển khai

Nếu một bản ghi `watch/W1` mới có cùng ID nhưng steps=970 thay vì 960, có được coi là duplicate như dòng 3 không? **Không thể âm thầm bỏ hoặc cộng**: đây là **identity collision với payload khác**, cần chính sách cập nhật/version hoặc kiểm tra dữ liệu nguồn.

Nếu có một mẫu phone 07:05–07:15 và một mẫu watch 07:10–07:20, có thể tính “nửa bước” hay chia steps theo phút để lấy tổng không trùng? **Không**, trừ khi hệ thống đã định nghĩa và xác minh một quy tắc phân bổ độc lập. Bài học sẽ làm rõ trạng thái **NEEDS_POLICY**.

## 3. Ngữ nghĩa của khoảng thời gian

### 3.1. Half-open interval `[start, end)`

Một sample từ 07:00 đến 07:10 có:

~~~text
[07:00, 07:10)  = bắt đầu lúc 07:00, không bao gồm đúng mốc 07:10
[07:10, 07:20)  = bắt đầu lúc 07:10, không bao gồm đúng mốc 07:20
[07:20, 07:30)  = bắt đầu lúc 07:20, không bao gồm đúng mốc 07:30
~~~

Quy ước này thuận tiện cho nhóm các cửa sổ thời gian liền kề. Hai mẫu đầu tiên ở ví dụ có cùng `[07:00,07:10)`, còn P2 và W2 không giao nhau.

### 3.2. Điều kiện giao nhau chính xác

Với hai khoảng hợp lệ `A=[aStart,aEnd)`, `B=[bStart,bEnd)`, chúng giao nhau **với độ dài dương** khi:

\[
aStart < bEnd\quad\land\quad bStart < aEnd.
\]

Hai khoảng **trùng khít** khi `aStart == bStart && aEnd == bEnd`.

Một khoảng **bao trọn** khoảng kia khi start không muộn hơn và end không sớm hơn; nhưng **bao trọn về thời gian không chứng minh số steps có thể chia theo các đoạn con**. Vì thế bài này tự động quyết định các khoảng trùng khít như dữ liệu được giao và đánh dấu các cấu hình khác cần xem chính sách.

### 3.3. Bảng phân loại

| A | B | Quan hệ | Xử lý trong quy tắc bài này |
| --- | --- | --- | --- |
| [07:00,07:10) | [07:00,07:10) | Trùng khít | Nếu phone/watch, chọn watch. |
| [07:00,07:10) | [07:10,07:20) | Liền kề | Không overlap; mỗi khoảng một nguồn được giữ. |
| [07:00,07:10) | [07:09,07:20) | Chồng lấn một phần | **NEEDS_POLICY**; không chia bước. |
| [07:00,07:20) | [07:05,07:15) | Khoảng chứa trong khoảng khác | Cần xét chính sách và tránh tính lại; không tự prorate. |
| [07:00,07:10) | [06:50,07:05) | Chồng lấn một phần | **NEEDS_POLICY**. |
| [07:00,07:00) | [07:00,07:10) | Khoảng rỗng | Không nhận mẫu steps dương mà không có chính sách dữ liệu sự kiện tức thời riêng. |

### 3.4. Hình dung trên trục thời gian

~~~text
Giờ:          07:00       07:10       07:20       07:30
              |-----------|-----------|-----------|
phone P1:     [===========)
watch W1:     [===========)  <- chọn watch cho cùng interval
phone P2:                 [===========)
watch W2:                             [===========)

Chọn:          W1 = 960      P2 = 700      W2 = 820
~~~

Đây là **quy tắc tổng hợp từng khoảng**, không phải thuật toán suy số bước tại từng giây.

## 4. Khử trùng theo identity: tránh import trùng trước khi đối chiếu nguồn

### 4.1. Khóa nhận diện chính xác trong bài tập

Quy tắc được giao là **(source, sample_id)**, không phải chỉ sample_id, không phải chỉ start/end, cũng không phải kết hợp start/end/steps. Khóa:

~~~text
(phone, P1)
(watch, W1)
(phone, P2)
(watch, W2)
~~~

Hai dòng watch/W1 trong dữ liệu đầu vào có cùng khóa, nội dung hoàn toàn giống nhau. Trong bước import, bản thứ hai là **lặp cùng một mẫu** nên không được cộng thêm 960 lần nữa.

**Vì sao có source trong khóa?** Hai nguồn có thể cùng dùng mã cục bộ như `001`; `phone/001` và `watch/001` không phải cùng identity. **Vì sao không dùng timestamp làm khóa?** P1 và W1 có cùng interval nhưng khác ID/steps; chúng không phải duplicate record dù một sẽ bị loại khỏi tổng theo ưu tiên.

### 4.2. Kết quả sau khử trùng

~~~text
Input rows: 5
  (phone,P1,07:00,07:10,900)       -> insert
  (watch,W1,07:00,07:10,960)       -> insert
  (watch,W1,07:00,07:10,960)       -> duplicate, ignore
  (phone,P2,07:10,07:20,700)       -> insert
  (watch,W2,07:20,07:30,820)       -> insert

Unique records: 4
Raw unique total: 900 + 960 + 700 + 820 = 3380
~~~

**3380 là tổng kiểm toán dữ liệu gốc**, chưa phải tổng hoạt động cuối cùng. Đừng xóa hoàn toàn phone/P1 khỏi kho raw chỉ vì watch/W1 được ưu tiên; nó có thể hữu ích để kiểm tra nguồn, lịch sử nhập hoặc thay đổi chính sách.

### 4.3. Identity trùng nhưng payload khác

Xét **một tình huống kiểm tra riêng, không cộng vào dữ liệu bài tập**:

~~~text
import #1: watch,W1,07:00,07:10,960
import #2: watch,W1,07:00,07:10,970
~~~

Đây không còn là duplicate byte-equivalent. Có ít nhất ba khả năng:

- Nguồn đã **sửa cùng mẫu** và phát phiên bản mới.
- Dữ liệu bị **hỏng, mapping sai hoặc race** trong pipeline.
- sample_id do app tự tạo **không ổn định** hoặc không được đặt scope đúng.

Khi chưa có version/modifiedAt/change token đáng tin cậy, đưa trường hợp này vào **CONFLICTING_IDENTITY / QUARANTINE**; không tự giữ dòng đến sau theo thời gian máy và cũng không cộng cả hai. Nếu tích hợp hỗ trợ upsert có phiên bản hoặc change feed, phải dùng **quy tắc cập nhật được công bố**, rồi tính lại kết quả theo snapshot nhất quán.

### 4.4. Dấu vết nguồn và lý do loại

Một bảng kết quả có thể giữ:

| Khóa mẫu | trạng thái raw | trạng thái đối chiếu | Lý do |
| --- | --- | --- | --- |
| phone/P1 | UNIQUE | SHADOWED_BY_WATCH | Watch/W1 cùng interval [07:00,07:10). |
| watch/W1 | UNIQUE | SELECTED | Ưu tiên nguồn watch. |
| phone/P2 | UNIQUE | SELECTED | Chỉ có phone trong interval này. |
| watch/W2 | UNIQUE | SELECTED | Chỉ có watch trong interval này. |
| watch/W1, dòng nhập thứ 2 | DUPLICATE_IMPORT | NOT_A_NEW_SAMPLE | Cùng source/sample_id và payload. |

Không gắn nhãn **“sensor sai”** cho phone/P1. Bản ghi đó không được dùng trong **tổng theo chính sách**, nhưng không có bằng chứng nó đo sai. Phân biệt **duplicate import**, **sample bị ưu tiên nguồn khác che**, **invalid sample** và **thiếu quyền đọc**.

### 4.5. Khử trùng là một bất biến qua các lần đồng bộ

Nếu import lại đúng năm dòng:

- Số lần nhận có thể tăng từ 5 thành 10.
- Số identity duy nhất **vẫn là 4**.
- Tổng raw unique **vẫn 3380**.
- Tổng đã đối chiếu **vẫn 2480**.

Đây là **idempotency ở tầng nghiệp vụ**. Một bộ đếm “số dòng ingest” vẫn có thể tăng để phục vụ telemetry, nhưng **không dùng nó để tính bước chân**.

## 5. Áp dụng ưu tiên nguồn theo từng khoảng

### 5.1. Định nghĩa chính sách trong phạm vi đã cho

Với **các khoảng trùng khít hoặc không giao nhau như fixture**:

1. Nhóm các sample theo interval `[start,end)`.
2. Nếu **cả phone và watch** cùng phủ toàn bộ interval đó, chọn **watch**.
3. Nếu **chỉ có phone**, chọn phone.
4. Nếu **chỉ có watch**, chọn watch.
5. Nếu các interval của những nhóm khác nhau **giao nhau với độ dài dương**, phải kiểm tra một quy tắc bao phủ/chia cửa sổ cụ thể trước khi cộng. Phiên bản bài này trả về **NEEDS_POLICY**.

Đây là chiến lược **bảo thủ nhưng xác định**: tự tính cho các nhóm đủ rõ, không giả phân bố đều của steps khi dữ liệu không cho phép suy luận.

### 5.2. Từng interval trong fixture

| Interval | Sample duy nhất | Có hai nguồn cùng phủ trọn? | Chọn | Steps |
| --- | --- | --- | --- | ---: |
| [07:00,07:10) | phone/P1=900, watch/W1=960 | Có | watch/W1 | 960 |
| [07:10,07:20) | phone/P2=700 | Không | phone/P2 | 700 |
| [07:20,07:30) | watch/W2=820 | Không | watch/W2 | 820 |

**Tổng đã đối chiếu:**

\[
960 + 700 + 820 = \boxed{2\,480\ \text{bước}}.
\]

Hai số kết quả cần luôn kèm nhãn:

- `raw_unique_steps = 3380`: tổng 4 mẫu duy nhất, **có chồng nguồn**.
- `reconciled_steps = 2480`: tổng theo **watch ưu tiên ở interval trùng**, còn interval đơn nguồn vẫn được chọn.

Độ chênh 900 bước là do **phone/P1 không tham gia tổng đã đối chiếu**, **không phải** do trừ đi một mẫu duplicate W1 960 lần nữa. Duplicate đã bị xử lý ở bước trước.

### 5.3. Ưu tiên không phải thao tác “giữ watch, bỏ mọi phone”

Nếu chọn `source == watch` trên cả ngày, người dùng chỉ còn 960+820=1780 và **mất 700 bước P2**. Nếu cộng mọi mẫu sau khử trùng, lại ra 3380 vì **đếm cả P1 và W1** trong cùng interval.

Thứ tự đúng là:

~~~text
RAW_INPUT
  -> VALIDATE
  -> IDENTITY_DEDUP
  -> INTERVAL_RELATION
  -> WATCH_PRIORITY_FOR_FULL_MATCH
  -> CHECK_NO_UNRESOLVED_OVERLAP
  -> RECONCILED_TOTAL
~~~

### 5.4. Nếu có hơn một watch sample cùng interval?

Giả sử nguồn watch có **W3 và W4**, khác sample_id nhưng cùng [07:00,07:10), mỗi sample chứa một số bước khác nhau. Đây không phải trùng identity. Nếu không có metadata cho biết đó là **hai phép đo thay thế**, **hai luồng hoạt động khác nhau** hay **hai mẫu con độc lập**, không tự chọn mẫu mới nhất hoặc cộng cả hai. Đưa về **AMBIGUOUS_SAME_SOURCE_INTERVAL** hoặc dùng chính sách có chứng cứ rõ.

Tương tự, nếu có **hai điện thoại** đều được gắn nhãn nguồn phone, bài toán không còn đủ thông tin để chọn một mẫu chỉ bằng hai giá trị `phone/watch`. Cần mở rộng provenance bằng device/source identity trước khi áp quy tắc.

### 5.5. Lưu cả kết quả và lời giải thích

UI có thể trình bày:

~~~text
Bước chân đã đối chiếu: 2.480
Khoảng dữ liệu: 07:00–07:30 (cùng ngày/múi giờ)
Quy tắc: ưu tiên đồng hồ khi hai nguồn cùng phủ trọn khoảng
Nguồn:
  07:00–07:10: đồng hồ W1
  07:10–07:20: điện thoại P2
  07:20–07:30: đồng hồ W2
Trùng import được bỏ: watch/W1
~~~

Trong sản phẩm thật, nếu chưa xác định quyền đọc hoặc có khoảng chồng lấn chưa xử lý, **không hiển thị 2480 như “tổng chính xác đã xác nhận”** cho dữ liệu khác fixture. Trạng thái kết quả cần diễn đạt phần đã biết và ràng buộc của dữ liệu.

## 6. Vì sao chồng lấn một phần cần quy tắc riêng?

### 6.1. Ca độc lập số 1: giao nhau 5 phút

Giả sử có hai mẫu **mới, không cộng vào P1/W1/P2/W2**:

~~~text
phone PX: [07:05,07:15), steps=600
watch WX: [07:10,07:20), steps=750
overlap : [07:10,07:15), 5 phút
~~~

Chúng **không trùng khít interval**. Watch WX không phủ toàn bộ khoảng 07:05–07:15 của PX; phone PX cũng không phủ toàn bộ 07:10–07:20 của WX. Bài tập không đưa ra cách xác định bước trong phần giao 5 phút.

Không có đủ thông tin để nói:

- Phần PX trước 07:10 có 300 bước.
- Phần WX sau 07:15 có 375 bước.
- Tổng không trùng là 600+750−300, hoặc một công thức tỷ lệ khác.

Những số đó **chỉ là giả định bước phân bố đều**, chưa được dữ liệu hỗ trợ. **Đầu ra đúng với chính sách hiện có: NEEDS_POLICY**, kèm danh sách mẫu/interval gây mâu thuẫn.

### 6.2. Ca độc lập số 2: khoảng watch giao khác điểm

~~~text
phone PY: [08:00,08:12), steps=610
watch WY: [08:08,08:18), steps=680
overlap : [08:08,08:12), 4 phút
~~~

Một lần nữa, không thể tự gán 4 phút giao nhau bằng 4/12 hay 4/10 tổng steps để tính phần giao. **Cần quy tắc riêng hoặc mẫu chi tiết hơn**, rồi mới có thể đối chiếu.

Hai ca PX/WX và PY/WY **độc lập với nhau**, không cộng các số này vào kết quả fixture 2480. Mục đích của chúng là chứng minh bộ kiểm tra overlap biết **từ chối kết quả thiếu cơ sở**, không phải tìm một tổng cụ thể.

### 6.3. Tại sao không thể cắt một count sample theo thời gian?

Giả sử nguồn báo **600 bước trong 10 phút**. Người đi có thể:

- Đi gần hết 600 bước trong 3 phút rồi đứng yên.
- Đi với tốc độ biến động.
- Chạy rồi nghỉ; điện thoại/đồng hồ nhận dạng hoạt động khác nhau.
- Ghi mẫu trễ, gộp hoặc xử lý theo lịch đồng bộ.

Từ chỉ `start, end, steps`, **không suy ra phân bố bước theo từng giây**. Việc phân đoạn đòi hỏi một trong các dữ liệu/giả định bổ sung, ví dụ:

1. Sample nhỏ hơn với ranh giới đã được chuẩn hóa.
2. Dữ liệu sự kiện/nhịp bước có độ phân giải đủ và nguồn có provenance rõ.
3. Một phương pháp thống kê có độ bất định được **nghiệp vụ chấp nhận**, nhãn rõ là ước tính, có test độ lệch.
4. Một chuẩn aggregation chính thức được nền tảng cung cấp và sản phẩm chấp nhận **ngữ nghĩa** của nó.

Không coi cách 4 luôn tương đương **watch priority của bài tập**, vì nền tảng có thể có quy tắc tổng hợp/nguồn riêng.

### 6.4. Trường hợp một interval chứa hoàn toàn interval khác

Ví dụ phone [07:00,07:10) và watch [06:55,07:15). Watch **có phủ trọn khoảng phone** về thời gian, nhưng 1.000 bước watch bao gồm cả thời gian **ngoài** [07:00,07:10). Muốn có tổng theo từng cửa sổ không overlap, phải biết:

- Định nghĩa **cửa sổ tổng hợp mục tiêu**: cả [06:55,07:15) hay chỉ [07:00,07:10)?
- Bước watch ngoài khoảng phone được xử lý thế nào?
- Có sample phone khác giao phần trước/sau không?
- Quy tắc “ưu tiên watch khi cùng phủ trọn interval” có được **mở rộng chính thức** sang containment không?

Không tự suy count watch trong khoảng con từ count của khoảng lớn. Trong **phiên bản thuật toán minh họa**, chồng lấn không trùng khít được đưa vào **NEEDS_POLICY**, kể cả containment, để tránh cam kết một kết quả không được dữ liệu đề bài bảo đảm.

### 6.5. Kết quả không chỉ có kiểu Long

Nếu một API luôn trả `Long steps`, caller rất dễ lấy 0 hoặc một tổng tạm làm kết quả khi thiếu dữ kiện. Hãy mô hình hóa:

~~~text
ReconcileResult
  READY(totalSteps, selectedSampleKeys, excludedKeys, policyVersion)
  NEEDS_POLICY(overlapPairs, explanation)
  MISSING_PERMISSION(sourceOrStore, requestedScope)
  SOURCE_UNKNOWN(unmappedProvenance)
  INVALID_INPUT(sampleKeys, errors)
  PARTIAL_DATA(availableCoverage, unresolvedIntervals)
~~~

Chỉ `READY` mới cho phép hiển thị **tổng đối chiếu cuối**. Nếu có những khoảng riêng biệt không xung đột, có thể trình bày **subtotal với nhãn partial**, nhưng không gắn nhãn “toàn ngày” hoặc tự điền số 0 cho phần không quan sát được.

## 7. Thuật toán Kotlin thuần cho các mẫu có interval rõ ràng

### 7.1. Lựa chọn thiết kế

Chúng ta cần một lõi thuật toán **không phụ thuộc Activity, Health Connect, HealthKit, Room hay UI**. Mỗi platform chuyển kết quả đọc SDK thành DTO/domain đã được chuẩn hóa, sau đó gọi logic đối chiếu theo **cùng một hợp đồng**. Nhờ đó unit test có thể chứng minh phép tính 3380/2480 mà không cần quyền sức khỏe hay thiết bị thật.

Input của thuật toán dùng **Instant** trong production: start/end phải được chuyển từ thời gian địa phương bằng ngày và timezone xác định; không lấy đơn thuần chuỗi `07:00` làm khóa xuyên nhiều ngày. Để đọc bài dễ, ví dụ dữ liệu dùng các mốc phút tương đối `t(0), t(10), t(20), t(30)`, tương ứng 07:00–07:30 của fixture.

### 7.2. Mô hình dữ liệu

~~~kotlin
import java.time.Instant

enum class Source { PHONE, WATCH }

data class StepSample(
    val source: Source,
    val sampleId: String,
    val start: Instant,
    val end: Instant,
    val steps: Long
)

data class SampleKey(
    val source: Source,
    val sampleId: String
)

data class TimeWindow(
    val start: Instant,
    val end: Instant
)

sealed interface ReconcileResult {
    data class Ready(
        val uniqueSamples: Int,
        val rawUniqueSteps: Long,
        val reconciledSteps: Long,
        val selected: List<StepSample>,
        val shadowed: List<StepSample>
    ) : ReconcileResult

    data class NeedsPolicy(
        val reason: String
    ) : ReconcileResult

    data class InvalidInput(
        val reason: String
    ) : ReconcileResult
}
~~~

**Tại sao steps là Long?** Một mẫu có thể lớn hơn giới hạn ngắn của một kiểu số nhỏ, và tổng ngày có thể gồm nhiều mẫu. Production vẫn phải kiểm soát **overflow** và tính hợp lệ; không dùng `Int` mặc định chỉ vì fixture có vài trăm bước.

### 7.3. Code đối chiếu deterministic

~~~kotlin
fun reconcileStepSamples(
    input: List<StepSample>
): ReconcileResult {
    val byIdentity = linkedMapOf<SampleKey, StepSample>()

    // 1. Validate và khử trùng theo source + sample ID.
    for (sample in input) {
        if (sample.sampleId.isBlank() ||
            sample.end <= sample.start ||
            sample.steps < 0L
        ) {
            return ReconcileResult.InvalidInput(
                "Sample thiếu ID, có interval rỗng/ngược hoặc steps âm"
            )
        }

        val key = SampleKey(sample.source, sample.sampleId)
        val existing = byIdentity[key]

        if (existing == null) {
            byIdentity[key] = sample
        } else if (existing != sample) {
            return ReconcileResult.InvalidInput(
                "Trùng identity nhưng payload khác: " +
                    sample.source.name + "/" + sample.sampleId
            )
        }
        // Cùng identity + payload: duplicate import, không thêm.
    }

    val unique = byIdentity.values.toList()

    // 2. Nhóm theo interval chính xác. Chưa suy phân bố bước.
    val groups = unique.groupBy {
        TimeWindow(it.start, it.end)
    }.entries.sortedWith(
        compareBy<Map.Entry<TimeWindow, List<StepSample>>> {
            it.key.start
        }.thenBy { it.key.end }
    )

    // 3. Các nhóm thời gian khác nhau có giao nhau:
    //    chính sách hiện tại chưa định nghĩa cách chia/count.
    for (index in 1 until groups.size) {
        val previous = groups[index - 1].key
        val current = groups[index].key
        if (current.start < previous.end) {
            return ReconcileResult.NeedsPolicy(
                "Các interval khác nhau overlap; cần chính sách riêng"
            )
        }
    }

    // 4. Chọn đúng một đại diện cho từng interval.
    val selected = mutableListOf<StepSample>()
    val shadowed = mutableListOf<StepSample>()

    for (group in groups) {
        val candidates = group.value
        when {
            candidates.size == 1 -> {
                selected += candidates.single()
            }

            candidates.size == 2 &&
                candidates.map { it.source }.toSet().size == 2 -> {
                selected += candidates.single {
                    it.source == Source.WATCH
                }
                shadowed += candidates.single {
                    it.source == Source.PHONE
                }
            }

            else -> {
                return ReconcileResult.NeedsPolicy(
                    "Nhiều mẫu cùng interval chưa có quy tắc chọn"
                )
            }
        }
    }

    // 5. Long cộng checked để không lặng lẽ overflow.
    return try {
        val raw = unique.fold(0L) { total, sample ->
            Math.addExact(total, sample.steps)
        }
        val reconciled = selected.fold(0L) { total, sample ->
            Math.addExact(total, sample.steps)
        }
        ReconcileResult.Ready(
            uniqueSamples = unique.size,
            rawUniqueSteps = raw,
            reconciledSteps = reconciled,
            selected = selected,
            shadowed = shadowed
        )
    } catch (overflow: ArithmeticException) {
        ReconcileResult.InvalidInput("Tràn kiểu số khi cộng steps")
    }
}
~~~

**Phạm vi chính xác của code:** một sample là một count trên một interval; một interval chỉ có **một mẫu mỗi nguồn**, hoặc đúng hai mẫu phone/watch; các nhóm interval không được overlap. Đây là những giả định đủ để tính fixture. Thuật toán trả `NeedsPolicy` cho các hình thái chưa được đề bài giải quyết, **không tự chọn phương pháp chia bước**.

Đoạn code không tự xử lý **Health Connect permission, HealthKit read privacy, đồng bộ thay đổi/xóa sample, device provenance mapping**. Các tầng đó phải xác nhận nguồn và quyền trước khi đưa DTO hợp lệ vào đây.

### 7.4. Vì sao kiểm tra overlap giữa các nhóm đã sắp xếp là đủ cho điều kiện này?

Các nhóm interval được sắp theo **start tăng**, rồi theo **end tăng**. Nếu tồn tại một cặp interval giao nhau có độ dài dương, sẽ tồn tại cặp nhóm kế cận vi phạm việc các khoảng không chồng lấn, miễn là kiểm tra trên danh sách các khoảng đã sắp; khi các cửa sổ lồng nhau, cặp lân cận ngay trước **chưa chắc** là khoảng có end xa nhất. Ví dụ:

~~~text
[07:00,07:30)
[07:05,07:10)
[07:20,07:25)
~~~

Hai nhóm cuối không giao nhau, nhưng **nhóm đầu** giao với cả hai. Code phía trên vẫn phát hiện ở cặp **[07:00,07:30)** và **[07:05,07:10)**, đủ để trả về NeedsPolicy cho **toàn bộ lần đối chiếu**. Nếu muốn **liệt kê mọi cặp conflict**, cần sweep-line giữ end lớn nhất hoặc phân tích đầy đủ; kiểm tra chỉ cặp kề nhau không đủ để xuất **danh sách đầy đủ mọi conflict**. Không dùng kết quả một cặp để suy “chỉ có đúng một overlap”.

### 7.5. Độ phức tạp và tính ổn định

Với `n` input rows, khử trùng bằng map trung bình gần `O(n)`; group+sort các interval tốn tối đa `O(n log n)`; lựa chọn và cộng tối đa `O(n)`. Bộ nhớ khoảng `O(n)`. Đây là cấu trúc đủ rõ cho một ngày vài nghìn samples; với kho cực lớn nên streaming/page + transaction và ghi nhớ boundary state.

**Không tự tối ưu bằng cách bỏ kiểm tra identity collision/overlap.** Một phép tính nhanh nhưng sai còn nguy hiểm hơn một trạng thái `NeedsPolicy` có giải thích.

## 8. Kiểm thử lõi Kotlin bằng chính fixture

### 8.1. Test fixture nhất quán

Sử dụng một thời điểm gốc giả để các mốc cách nhau 10 phút, không phụ thuộc đồng hồ người chạy test:

~~~kotlin
import java.time.Instant

private val origin = Instant.parse("2026-01-01T00:00:00Z")

private fun t(minutes: Long): Instant =
    origin.plusSeconds(minutes * 60L)

private fun fixture(): List<StepSample> = listOf(
    StepSample(Source.PHONE, "P1", t(0), t(10), 900L),
    StepSample(Source.WATCH, "W1", t(0), t(10), 960L),
    StepSample(Source.WATCH, "W1", t(0), t(10), 960L),
    StepSample(Source.PHONE, "P2", t(10), t(20), 700L),
    StepSample(Source.WATCH, "W2", t(20), t(30), 820L)
)
~~~

**origin** chỉ là mốc UTC giả để unit test ổn định. Các `t(0),t(10),...` mô phỏng thứ tự/mức dài của các khoảng 07:00–07:30 trong đề bài; **không khẳng định ngày 01/01/2026 là ngày dữ liệu được thu thập**.

### 8.2. Assert số mẫu, tổng và nguồn chọn

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ReconciliationTest {
    @Test
    fun exactIntervalsPreferWatchAndKeepSingleSource() {
        val result = reconcileStepSamples(fixture())
        assertTrue(result is ReconcileResult.Ready)

        val ready = result as ReconcileResult.Ready
        assertEquals(4, ready.uniqueSamples)
        assertEquals(3380L, ready.rawUniqueSteps)
        assertEquals(2480L, ready.reconciledSteps)

        val keys = ready.selected.map {
            SampleKey(it.source, it.sampleId)
        }.toSet()
        assertEquals(
            setOf(
                SampleKey(Source.WATCH, "W1"),
                SampleKey(Source.PHONE, "P2"),
                SampleKey(Source.WATCH, "W2")
            ),
            keys
        )
        assertEquals(
            listOf(SampleKey(Source.PHONE, "P1")),
            ready.shadowed.map {
                SampleKey(it.source, it.sampleId)
            }
        )
    }
}
~~~

### 8.3. Re-import phải không đổi

~~~kotlin
@Test
fun reimportOfSameDataIsIdempotent() {
    val original = reconcileStepSamples(fixture())
    val importedTwice = reconcileStepSamples(fixture() + fixture())

    assertTrue(original is ReconcileResult.Ready)
    assertTrue(importedTwice is ReconcileResult.Ready)

    val a = original as ReconcileResult.Ready
    val b = importedTwice as ReconcileResult.Ready
    assertEquals(a.uniqueSamples, b.uniqueSamples)
    assertEquals(4, b.uniqueSamples)
    assertEquals(a.rawUniqueSteps, b.rawUniqueSteps)
    assertEquals(3380L, b.rawUniqueSteps)
    assertEquals(a.reconciledSteps, b.reconciledSteps)
    assertEquals(2480L, b.reconciledSteps)
}
~~~

Đoạn test này đặt trong **cùng test class** hoặc cùng file test được cấu hình; không phải lời nhắc tạo thêm file trong STEP 4. Với Room/Core Data hoặc SQLite còn cần **integration test idempotency qua nhiều transaction/process restart**, vì unit function thuần chỉ chứng minh logic trong memory.

### 8.4. Một identity nhưng payload khác

~~~kotlin
@Test
fun sameIdentityDifferentCountIsNotSilentDuplicate() {
    val altered = StepSample(
        Source.WATCH, "W1", t(0), t(10), 970L
    )
    val result = reconcileStepSamples(fixture() + altered)
    assertTrue(result is ReconcileResult.InvalidInput)
}
~~~

Đây là **một test lỗi riêng**. Nếu một tích hợp thực hỗ trợ **record update có version** thì pipeline phải xử lý thay đổi ở tầng ingest trước khi gọi `reconcileStepSamples`; không nên sửa test thành “giữ bản đến sau” khi chưa có contract.

### 8.5. Chồng lấn một phần trả NeedsPolicy

~~~kotlin
@Test
fun partialOverlapRequiresExplicitPolicy() {
    val partial = listOf(
        StepSample(Source.PHONE, "PX", t(5), t(15), 600L),
        StepSample(Source.WATCH, "WX", t(10), t(20), 750L)
    )
    val result = reconcileStepSamples(partial)
    assertTrue(result is ReconcileResult.NeedsPolicy)
}
~~~

**Không đặt assert tổng 600+750, 675 hay bất kỳ số tự chia nào**; test này chứng minh chính sách biết từ chối tính toán khi thông tin không đủ.

### 8.6. Hai interval tiếp giáp không overlap

~~~kotlin
@Test
fun adjacentWindowsDoNotOverlap() {
    val adjacent = listOf(
        StepSample(Source.PHONE, "P2", t(10), t(20), 700L),
        StepSample(Source.WATCH, "W2", t(20), t(30), 820L)
    )
    val result = reconcileStepSamples(adjacent)
    assertTrue(result is ReconcileResult.Ready)
    assertEquals(
        1520L,
        (result as ReconcileResult.Ready).reconciledSteps
    )
}
~~~

**1520** ở đây chỉ là subtotal của **một ca test hai mẫu liền kề**, không thay cho kết quả 2480 của fixture chính.

### 8.7. Kiểm thử thứ tự input

Thử import W2 trước P1, W1 sau P2: **tập identity và tổng phải không đổi**, dù danh sách nguồn selected có thể được sắp theo interval trong output. Đầu ra nên có thứ tự deterministic để UI không đổi hàng ngẫu nhiên sau re-import.

### 8.8. Phân biệt test logic với test SDK

Các test ở mục 8 **không chứng minh**:

- Health Connect cấp quyền và trả đầy đủ nguồn watch/phone.
- HealthKit cho đọc đủ samples từ Apple Watch và iPhone.
- Metadata trong sample thực là ánh xạ đáng tin cậy tới nguồn phone/watch.
- Foreground/background sync trên thiết bị chạy đúng lúc.

Đó là **test boundary riêng**; chúng ta cần xử lý trong phần SDK và ma trận kiểm thử thiết bị.

## 9. Android Health Connect: nguồn, interval và quyền đọc

### 9.1. Health Connect là kho dữ liệu, không phải cảm biến bước chân

Trong hệ sinh thái Android, **Health Connect** cung cấp cơ chế lưu/truy cập dữ liệu sức khỏe theo quyền người dùng và loại bản ghi. Nó không đồng nghĩa một cảm biến duy nhất, cũng không bảo đảm `source=phone` hoặc `source=watch` chỉ từ việc record tồn tại.

Một ứng dụng có thể **ghi dữ liệu step count vào Health Connect** từ nhiều thiết bị hoặc từ một kênh đồng bộ. Vì vậy, khi đọc `StepsRecord`, cần phân biệt:

- **Record identity** trong Health Connect: ID do kho cung cấp và metadata client nếu có.
- **Data origin**: package/ứng dụng đã đưa dữ liệu vào kho.
- **Device metadata**: thông tin phần cứng nếu nhà ghi cung cấp và có thể tin cậy.
- **Sample interval**: startTime, endTime.
- **Steps count**: count được báo trong khoảng.
- **Read permission**: ứng dụng có được xem loại dữ liệu đó trong phạm vi người dùng cấp hay không.

**Data origin không phải thiết bị thu thập.** Một ứng dụng trên điện thoại có thể nhập dữ liệu từ đồng hồ; tên package của ứng dụng đó không đủ để kết luận record là phone. Nếu không có metadata/quan hệ nguồn đáng tin cậy, trả `SOURCE_UNKNOWN` và không tự áp ưu tiên watch.

### 9.2. Trước khi đọc: kiểm tra Health Connect availability

Tùy phiên bản Android và cách phân phối, Health Connect có thể là một phần của hệ thống hoặc phụ thuộc thành phần/provider cập nhật. App cần:

1. Kiểm tra **SDK/feature availability** theo API được phiên bản thư viện hỗ trợ.
2. Không gọi read như thể Health Connect luôn sẵn.
3. Giải thích nhu cầu **đọc số bước** ở thời điểm người dùng bật tính năng.
4. Yêu cầu đúng **read permission cho StepsRecord**, không xin cả danh mục sức khỏe nếu không cần.
5. Đọc trạng thái quyền hiện hành và xử lý khi user thay đổi/revoke.
6. Phân biệt **không có provider**, **thiếu quyền**, **không có record**, **truy vấn lỗi**.

**Không tự động mở Health Connect authorization dialog khi user chỉ đang đọc một màn hình khác**. Việc xử lý dữ liệu sức khỏe cần purpose, consent và data minimization rõ ràng.

### 9.3. Ví dụ Kotlin: quyền đọc StepsRecord

~~~kotlin
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.permission.HealthPermission
import androidx.health.connect.client.records.StepsRecord

val readStepsPermission = HealthPermission.getReadPermission(
    StepsRecord::class
)

suspend fun hasStepsReadPermission(
    client: HealthConnectClient
): Boolean {
    return readStepsPermission in client.permissionController
        .getGrantedPermissions()
}
~~~

Đây là **đoạn minh họa theo khái niệm AndroidX Health Connect**; phiên bản SDK/thư viện, cách tạo `HealthConnectClient`, permission request contract, Manifest declarations và những yêu cầu bổ sung có thể khác. Khi triển khai cần đối chiếu **tài liệu của version đang dùng**, không copy snippet rồi suy rằng PermissionController tự hiện prompt.

Nếu hàm trả false hoặc không đọc được do provider unavailable, kết quả nghiệp vụ là **NOT_AUTHORIZED/ACCESS_UNAVAILABLE**, **không phải 0 bước**. Nếu user từng cho đọc một phần và sau đó revoke, cần invalidate/re-evaluate các bản tổng hợp theo policy.

### 9.4. Đọc StepsRecord trong khoảng rõ ràng

~~~kotlin
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.records.StepsRecord
import androidx.health.connect.client.request.ReadRecordsRequest
import androidx.health.connect.client.time.TimeRangeFilter
import java.time.Instant

suspend fun readStepRecords(
    client: HealthConnectClient,
    from: Instant,
    until: Instant
): List<StepsRecord> {
    require(from < until)

    // Ví dụ rút gọn: production cần xử lý paging, quyền,
    // availability, exceptions và read-range policy.
    val response = client.readRecords(
        ReadRecordsRequest(
            recordType = StepsRecord::class,
            timeRangeFilter = TimeRangeFilter.between(from, until)
        )
    )
    return response.records
}
~~~

**Lưu ý quan trọng:** một truy vấn real-world có thể cần **phân trang** để đọc hết record; code cố tình rút gọn, không tuyên bố đã đọc toàn bộ. Các record **chồng ranh giới cửa sổ truy vấn** cũng cần chính sách riêng: không được tự chia `StepsRecord.count` để khớp từng phút nếu bản ghi gốc chỉ có tổng trên một interval lớn.

### 9.5. Mapping từ StepsRecord sang domain

~~~text
Health Connect StepsRecord
  metadata.id                 -> identity trong kho Health Connect
  metadata.clientRecordId     -> identity client nếu nhà ghi cung cấp
  metadata.dataOrigin         -> package/data origin
  metadata.device             -> device hints nếu có
  startTime / endTime         -> Instant của khoảng
  count                       -> Long steps
~~~

Trong một tích hợp thật, nên giữ **storeRecordId** và client IDs (nếu có) trong provenance; `sample_id` của dữ liệu tình huống có thể được **map từ ID ổn định** tương ứng nhưng không được tự giả P1/W1 là ID do Health Connect tạo. Scope của identity phải chứa **kho/tài khoản/dataset/source** phù hợp để tránh va chạm giữa nhiều nguồn.

Ví dụ `DataOrigin.packageName` chỉ cho biết **ứng dụng ghi dữ liệu**. Nếu package đó đồng bộ cả phone/watch, cần metadata hoặc mapping tin cậy hơn để biết bản ghi thực sự là watch. Không tự phân loại bằng cách tên package chứa chữ “wear” hoặc một model string người dùng có thể chỉnh sửa.

### 9.6. Đọc raw records và đọc aggregate là hai contract khác

Health Connect có API truy vấn **records** và API **aggregate**. Nếu ứng dụng tự áp quy tắc phone/watch của `doi-chieu-buoc-chan`, phải biết:

- Đang nhận **raw StepsRecords** hay **một aggregated step count**?
- Aggregation của nền tảng có quy tắc **deduplication/data origin priority** riêng không?
- Dữ liệu đã được nền tảng chọn nguồn hay còn đầy đủ provenance để tự chọn?
- Query có tính cả record crossing boundaries, đổi thời gian và các nguồn do user quản lý không?

**Không lấy một tổng aggregate do nền tảng tính, rồi “trừ P1” lần nữa** nếu aggregate đã loại P1 theo một chính sách riêng; sẽ tạo double correction. **Không coi số bước Health Connect aggregate mặc định là 2480** nếu chưa cấu hình/kiểm chứng nó thực hiện chính sách watch ưu tiên như bài tập.

### 9.7. Khi thiếu quyền đọc, UI phải làm gì?

Ví dụ:

~~~text
Health Connect available: true
READ_STEPS: not granted
Query: not performed
UI: "Chưa có quyền đọc số bước từ Health Connect"
Result: MISSING_PERMISSION
NOT: "Hôm nay bạn đi 0 bước"
~~~

Nếu user cấp quyền sau đó, query lại và đánh giá dữ liệu thực. Nếu chỉ có phone records vì watch chưa đồng bộ/không thuộc nguồn được đọc, app không được nói **“đồng hồ ghi 0 bước”** trừ khi có bằng chứng coverage và ngữ nghĩa phù hợp.

### 9.8. Quyền lịch sử và giới hạn truy cập

Phạm vi đọc Health Connect có thể bị giới hạn bởi quyền và **lịch sử dữ liệu được phép truy cập** theo Android/Health Connect version, loại permission, chính sách của người dùng và app. Không dựa vào một query rỗng cách đây nhiều tháng để kết luận người dùng không vận động.

Với bài toán “hôm nay”, đọc đúng **cửa sổ ngày theo timezone người dùng đã xác nhận**, nhưng không tự suy quyền lịch sử từ việc được phép đọc hiện tại. Kết quả có thể là **PARTIAL_COVERAGE** nếu thiếu giai đoạn mà người dùng kỳ vọng.

### 9.9. Đồng bộ và thay đổi bản ghi

Record trong Health Connect có thể được sửa/xóa bởi ứng dụng nguồn hoặc thay đổi thông qua sync. Nếu ứng dụng mirror raw records vào Room:

- Có cơ chế phát hiện **record inserted/updated/deleted** theo API hỗ trợ.
- Áp dụng thay đổi bằng transaction và identity đã scope.
- Tính lại tổng từ **snapshot có tính nhất quán**, không chỉ cộng thêm delta vào một biến tổng dễ sai.
- Nếu re-import không có thay đổi, số mẫu duy nhất/tổng **không đổi**.
- Nếu có source update thực, không báo là duplicate và âm thầm bỏ update.

Ứng dụng không sở hữu dữ liệu do ứng dụng khác ghi **không được xóa record gốc** chỉ để tránh trùng trong UI. Cần lưu dấu `SHADOWED_BY_WATCH` trong **kết quả của ứng dụng mình** thay vì can thiệp vào dữ liệu sức khỏe của nguồn.

## 10. Apple HealthKit: cùng ý tưởng, khác ngữ nghĩa SDK

### 10.1. HealthKit quản lý health samples theo quyền riêng tư

Trên hệ sinh thái Apple, **HealthKit** là một kho/cơ chế truy vấn dữ liệu sức khỏe. Step count thường biểu diễn bằng **HKQuantitySample** của loại `stepCount`. Các trường cần chú ý:

- **Sample UUID**: identity bản ghi trong HealthKit.
- **HKSourceRevision / source**: ứng dụng/nguồn ghi và revision liên quan.
- **HKDevice** (nếu có): device metadata, không phải bảo đảm luôn đủ.
- **startDate / endDate**: timestamp có thể chuyển thành cùng miền thời gian.
- **quantity**: bước chân dưới đơn vị `count()`.
- **Authorization/privacy**: đọc sample phụ thuộc người dùng và chính sách của HealthKit.

Giống Health Connect, **source application không tự chứng minh đó là đồng hồ**. Một app iPhone có thể nhập dữ liệu Apple Watch hoặc một dịch vụ khác. Phải định nghĩa mapping nguồn tin cậy nếu sản phẩm muốn quy tắc watch ưu tiên.

### 10.2. Kiểm tra HealthKit availability và request quyền

Một flow điển hình:

~~~swift
import HealthKit

let healthStore = HKHealthStore()

func requestStepReadAccess(
    completion: @escaping (Bool, Error?) -> Void
) {
    guard HKHealthStore.isHealthDataAvailable(),
          let stepType = HKObjectType.quantityType(
            forIdentifier: .stepCount
          ) else {
        completion(false, nil)
        return
    }

    healthStore.requestAuthorization(
        toShare: [],
        read: [stepType]
    ) { completed, error in
        completion(completed, error)
    }
}
~~~

**Lưu ý bảo mật quan trọng:** `requestAuthorization` hoàn tất thành công **không phải bằng chứng ứng dụng đã được cấp quyền đọc từng loại dữ liệu**. HealthKit cố ý hạn chế khả năng ứng dụng suy ra quyết định **read permission** của người dùng để bảo vệ quyền riêng tư. Đặc biệt, **authorizationStatus(for:) không được dùng để xác định chắc trạng thái quyền đọc**; API này chủ yếu liên quan trạng thái chia sẻ/ghi.

Vì vậy, không chuyển một kết quả `completed=true` thành `READ_STEPS_GRANTED` chắc chắn. Phải giữ trạng thái quyền/độ đầy đủ dữ liệu theo **ngữ nghĩa riêng của HealthKit**, hiển thị hướng dẫn cấp quyền khi hợp lý, và **không coi query trả 0 samples là 0 bước hoặc bằng chứng user đã từ chối**.

### 10.3. Truy vấn raw step samples

~~~swift
import HealthKit

func fetchStepSamples(
    from start: Date,
    until end: Date,
    completion: @escaping ([HKQuantitySample]?, Error?) -> Void
) {
    guard start < end,
          let sampleType = HKObjectType.quantityType(
            forIdentifier: .stepCount
          ) else {
        completion(nil, nil)
        return
    }

    let predicate = HKQuery.predicateForSamples(
        withStart: start,
        end: end,
        options: []
    )

    let query = HKSampleQuery(
        sampleType: sampleType,
        predicate: predicate,
        limit: HKObjectQueryNoLimit,
        sortDescriptors: nil
    ) { _, results, error in
        completion(results as? [HKQuantitySample], error)
    }
    healthStore.execute(query)
}
~~~

**Ví dụ minh họa**, cần giữ `HKHealthStore` sống theo lifecycle, bảo đảm entitlement/purpose descriptions thích hợp, xử lý lỗi và tránh tải số lượng samples quá lớn vào memory không giới hạn trong sản phẩm. Query có thể trả samples **giao với cửa sổ**; nếu sample chỉ chồng lấn một phần với ngày/cửa sổ mục tiêu, đừng tự prorate quantity để coi sample nằm đúng trong khoảng.

### 10.4. Mapping sample và đơn vị bước

~~~swift
func describeSteps(_ sample: HKQuantitySample) {
    let storeSampleID = sample.uuid.uuidString
    let sourceBundle = sample.sourceRevision.source.bundleIdentifier
    let device = sample.device  // optional provenance
    let start = sample.startDate
    let end = sample.endDate
    let steps = sample.quantity.doubleValue(for: .count())

    // Validate end > start, value hữu hạn, không âm,
    // integer/count policy và trusted source mapping.
    // Không tự kết luận sourceBundle == phone/watch.
    _ = (storeSampleID, sourceBundle, device, start, end, steps)
}
~~~

HealthKit trả quantity ở dạng số, có thể được đọc như `Double`; nếu domain muốn `Long` **bước nguyên**, cần chính sách validate/convert rõ (ví dụ kiểm tra hữu hạn, không âm và phù hợp số nguyên), **không tự làm tròn mọi kết quả theo ý thích** khi nguồn chưa bảo đảm ngữ nghĩa.

Để đối chiếu identity, dùng sample UUID và **provenance scope** hợp lệ; `sample_id=W1` trong dữ liệu học tập không phải UUID thật của HealthKit. Nếu copy/import dữ liệu qua thiết bị/kho khác, record ID có thể thay đổi theo cơ chế nguồn; cần mapping và dedup semantics riêng, không coi mọi bản được import là cùng sample dựa vào thời gian.

### 10.5. HKStatisticsQuery có thể cho số khác raw sum

Các API HealthKit như **HKStatisticsQuery/HKStatisticsCollectionQuery** có thể được sử dụng cho tổng bước theo thời gian và có ngữ nghĩa tổng hợp dữ liệu sức khỏe của nền tảng. Nếu sản phẩm muốn **tái hiện đúng quy tắc “watch ưu tiên khi cùng phủ trọn interval”**, không được mặc định `cumulativeSum` sẽ trả 2480 của fixture.

Trước khi so sánh hai kết quả, ghi rõ:

| Hình thức | Ý nghĩa |
| --- | --- |
| **Raw sample sum** | Tổng các quantity samples được đọc — có thể chồng nguồn hoặc duplicate từ import. |
| **Our reconciled sum** | Tổng 2480 trên fixture theo identity dedup và watch priority. |
| **HealthKit statistics** | Kết quả theo semantics của HealthKit, availability, sources, query window và quyền đọc. |

Không dùng con số khác nhau làm bằng chứng HealthKit “sai”. Muốn giải thích phải xem **cùng cửa sổ thời gian, nguồn, sample identity, loại query, quyền và chính sách aggregation**.

### 10.6. Khi người dùng từ chối đọc HealthKit

HealthKit bảo vệ **quyết định quyền đọc**; ứng dụng có thể không biết chắc “người dùng từ chối” chỉ từ kết quả truy vấn. Một query rỗng có thể nghĩa là:

- Người dùng không có sample trong cửa sổ.
- Ứng dụng không được đọc những mẫu tồn tại.
- Nguồn watch/phone chưa đồng bộ.
- Filter/cửa sổ timezone sai hoặc record nằm ngoài khoảng.
- Có lỗi hoặc gián đoạn khác phải được xử lý.

**Không hiển thị “0 bước” như một kết luận từ truy vấn rỗng không rõ nguyên nhân**. Cần một UX như “Chưa có dữ liệu bước chân để hiển thị; kiểm tra quyền Health và đồng bộ thiết bị”, tránh khẳng định biết user đã từ chối khi API cố ý không tiết lộ.

### 10.7. HealthKit source vs device

Một sample có thể có `HKSourceRevision` và `HKDevice`; **device có thể nil hoặc không đủ để suy phone/watch**. Nếu muốn ưu tiên Apple Watch, cần xác minh:

1. Record nào thực sự đến từ đồng hồ theo metadata đáng tin hoặc ingestion contract?
2. Còn record iPhone cho cùng interval không?
3. Dữ liệu từ ứng dụng bên thứ ba hoặc import lại có làm nguồn bị gán nhầm không?
4. Người dùng đã cho phép đọc loại dữ liệu/nguồn trong phạm vi thực tế chưa?
5. Samples có chồng lấn một phần hoặc được HealthKit tổng hợp trước hay chưa?

Nếu không phân loại được nguồn, đừng âm thầm gán mọi record không rõ device thành phone. Kết quả có thể là `SOURCE_UNKNOWN` hoặc hiển thị raw data theo chính sách khác đã được công bố.

### 10.8. Truy vấn theo ngày và vòng đời HealthKit

Không suy rằng **ngày trên đồng hồ = ngày trên iPhone** khi người dùng đi du lịch qua múi giờ. Xác định timezone sản phẩm sử dụng để tạo cửa sổ ngày (ví dụ timezone hiện tại, timezone tại thời điểm thu thập hoặc timezone được user chọn), rồi truy vấn Instants tương ứng. Dữ liệu lưu dưới dạng absolute timestamps giúp tránh tính một sample vào hai ngày khi view đổi timezone.

Background delivery/anchored queries (nếu ứng dụng sử dụng) có điều kiện OS, entitlement và lịch chạy riêng. **Đừng hứa đồng bộ tức thì** chỉ vì app đăng ký background update; xử lý khi callback đến trễ và bảo đảm import lại không tăng tổng.

## 11. Kiến trúc lưu trữ: bản gốc, quyết định đối chiếu và cache kết quả

### 11.1. Ba lớp khác nhau

Một ứng dụng native nên phân tách:

~~~text
OS health store (Health Connect / HealthKit)
          |
          v
Reader / Permission / Provenance adapter
          |
          v
Validated raw samples (account-scoped, versioned)
          |
          v
Reconciliation engine (policy versioned)
          |
          +-- selected records, shadowed records
          +-- unresolved overlaps / unknown source
          |
          v
Presentation snapshot / UI
~~~

Nếu chỉ lưu một cột `dailySteps = 2480`, khó giải thích vì sao kết quả đổi sau khi người dùng thay đồng hồ, gỡ quyền, record bị sửa hoặc policy ưu tiên thay đổi. Giữ **provenance tối thiểu cần thiết** và **quyết định được kiểm toán** giúp tính lại từ cùng raw snapshot, thay vì cộng/trừ một biến tổng theo callback đến bất kỳ thứ tự nào.

### 11.2. Schema local minh họa

~~~text
raw_step_samples
  owner_scope       // account/profile của dữ liệu sức khỏe
  health_store      // HEALTH_CONNECT | HEALTHKIT | OTHER
  source_key        // nguồn ổn định trong phạm vi store
  sample_id         // identity record trong phạm vi đã định nghĩa
  start_instant
  end_instant
  step_count
  source_kind       // PHONE | WATCH | UNKNOWN
  source_proof      // metadata/integration mapping đã kiểm chứng
  provider_version  // nếu nguồn hỗ trợ
  imported_at

PRIMARY KEY:
  (owner_scope, health_store, source_key, sample_id)

reconciliation_snapshots
  owner_scope
  window_start_instant
  window_end_instant
  policy_version
  import_snapshot_id
  result_status
  raw_unique_steps
  reconciled_steps_or_null
  computed_at

reconciliation_decisions
  snapshot_id
  source_key
  sample_id
  decision              // SELECTED | SHADOWED | UNRESOLVED
  reason_code
~~~

Đây là **phác thảo thiết kế**, không phải schema bắt buộc cho Room/SwiftData. Với dữ liệu bài tập, khóa rút gọn chính xác là `(source,sample_id)`. Trong hệ thống thật, thêm `owner_scope,health_store,source_key` để tránh trùng ID giữa tài khoản/kho/ứng dụng nguồn; **không thay quy tắc bài tập** bằng một khóa không thể kiểm chứng.

### 11.3. Snapshot và policyVersion

Khi áp quy tắc của bài tập, có thể ghi:

~~~text
policyVersion: watch-preferred-exact-interval-v1
rawUniqueSamples: 4
rawUniqueSteps: 3380
selected: [watch/W1, phone/P2, watch/W2]
shadowed: [phone/P1]
reconciledSteps: 2480
status: READY
~~~

Nếu sau này chính sách thay đổi thành ưu tiên record có chất lượng nguồn cao hơn hoặc theo confidence, **không âm thầm sửa ý nghĩa của snapshot cũ**. Ghi version của rule, recompute khi được user/sản phẩm cho phép, bảo toàn khả năng đối chiếu kiểm toán.

### 11.4. Transaction và rollback

Một ingest batch nên:

1. Kiểm tra owner, permissions, thời gian, identity và count.
2. Phân trang đọc đủ theo phạm vi truy vấn (nếu API yêu cầu).
3. Stage các samples và các thay đổi/deletions từ nguồn.
4. Trong transaction, **upsert raw records theo key và version hợp lệ**.
5. Tạo snapshot reconciliation từ một **trạng thái nhất quán** của raw table.
6. Lưu quyết định selected/shadowed hoặc lưu phiên bản đủ để tái dựng.
7. Commit cùng version/cursor nếu cần để tránh mất update khi process chết.

Nếu app bị kill giữa import, không được xuất một tổng `READY` dựa trên **nửa batch**, trừ khi thiết kế rõ dạng partial và UI ghi nhãn. Với Room/SQLite dùng transactions; với SwiftData/Core Data sử dụng context/save/transaction pattern thích hợp. Đừng coi `SharedPreferences` hoặc `UserDefaults` là nơi giữ hàng nghìn samples và history.

### 11.5. Re-import có thể có nhiều lần, tổng không được tự tăng

Thử:

~~~text
Ingest batch A:
  five input rows -> four unique -> reconciled=2480

Ingest batch A again:
  same source/sample_id/payload -> no new unique samples
  rawUniqueSteps remains 3380
  reconciledSteps remains 2480
~~~

Trong production, **same sample ID but changed payload** cần handler update/version; **sample deleted from source** cần tombstone/change feed hoặc full-refresh strategy phù hợp. Nếu chỉ upsert mà không xử lý deletion, tổng có thể giữ bước chân đã bị người dùng xóa ở Health Connect/HealthKit.

### 11.6. Phân biệt sample trùng từ import và source conflict

| Tình huống | Dữ liệu có trong kho | Hành động |
| --- | --- | --- |
| Import lại cùng key, cùng payload | Đã có `watch/W1` 960 | Không thêm; ghi thống kê duplicate nếu cần. |
| Key trùng nhưng payload khác | `watch/W1` 960 và bản đến 970 | Reject/quarantine hoặc apply versioned update hợp đồng. |
| Cùng interval nhưng phone/watch khác ID | `P1` 900, `W1` 960 | Cả hai raw được giữ; chọn watch trong snapshot. |
| Một source không rõ là watch/phone | `unknown/U1` | SOURCE_UNKNOWN; không tự gán priority. |
| Hai interval giao một phần | `PX`, `WX` | NEEDS_POLICY; không prorate. |
| User revoke quyền đọc | Dữ liệu chưa thể truy vấn đủ | MISSING/UNCONFIRMED_ACCESS; không đổi thành 0. |

### 11.7. Không tạo đồng bộ vòng lặp

Nếu app đọc Health Connect/HealthKit rồi **ghi tổng đã đối chiếu trở lại chính kho như một StepsRecord/HKQuantitySample mới**, các ứng dụng khác có thể đọc lại tổng này cùng raw samples, tạo **vòng lặp double count**. Đừng ghi `2480` trở lại thành **một sample cảm biến thô** trừ khi sản phẩm có một data type/provenance/ghi chú cụ thể được nền tảng cho phép và downstream consumers biết đó là derived aggregate.

Ưu tiên lưu total trong **presentation cache riêng**, và bảo vệ metadata đủ để giải thích. Dữ liệu gốc thuộc nhà cung cấp khác không nên bị chỉnh/xóa để “dọn trùng”.

## 12. Quyền đọc: không có dữ liệu khác với không được xem dữ liệu

### 12.1. Các trạng thái nghiệp vụ phải phân biệt

| Trạng thái | Ví dụ | UX nên nói |
| --- | --- | --- |
| **NOT_CONFIGURED** | Người dùng chưa bật tính năng sức khỏe. | “Kết nối nguồn bước chân để bắt đầu.” |
| **PROVIDER_UNAVAILABLE** | Health Connect không sẵn trên thiết bị/build. | “Nguồn dữ liệu chưa khả dụng trên thiết bị này.” |
| **PERMISSION_MISSING** | Android chưa cấp read steps. | “Cần quyền đọc bước chân để tổng hợp.” |
| **READ_ACCESS_UNCONFIRMED** | HealthKit không tiết lộ trạng thái read; query rỗng. | “Chưa có dữ liệu để hiển thị; kiểm tra nguồn và quyền trong Health.” |
| **NO_RECORDS_OBSERVED** | Truy vấn thành công nhưng không có record được quan sát. | “Chưa tìm thấy mẫu trong khoảng đã chọn”, không suy kết luận sức khỏe. |
| **SOURCE_UNKNOWN** | Không xác định watch/phone từ metadata. | “Nguồn mẫu chưa được xác minh.” |
| **NEEDS_POLICY** | Hai khoảng chồng lấn một phần. | “Cần quy tắc xử lý khoảng chồng lấn.” |
| **PARTIAL_COVERAGE** | Chỉ một phần nguồn/kho được đọc hoặc đồng bộ. | “Kết quả có thể chưa đầy đủ.” |
| **READY** | Mẫu hợp lệ, nguồn rõ, chính sách xử lý được toàn bộ. | “2.480 bước đã đối chiếu theo ưu tiên đồng hồ.” |

**NO_RECORDS_OBSERVED không tự bằng ZERO_STEPS_CONFIRMED.** Kể cả khi không có record, người dùng có thể đã đi bộ mà không mang thiết bị; ứng dụng chỉ biết **không quan sát được mẫu trong phạm vi truy vấn/nguồn được phép**, không biết mọi hoạt động vật lý.

### 12.2. Android: quyền đọc có thể kiểm tra nhưng không phải bằng chứng toàn bộ dữ liệu

Trong Health Connect, app có thể kiểm tra các quyền **đã được cấp cho app** theo API. Tuy nhiên:

- Chỉ có quyền read steps không chứng minh **đồng hồ đã ghi/đã đồng bộ**.
- Một số dữ liệu có thể nằm ngoài **cửa sổ lịch sử được phép đọc**.
- Source package có thể không phản ánh **thiết bị vật lý**.
- Query trả dữ liệu còn phải **phân trang/handle errors** để có coverage thực.

Nếu chỉ thấy phone/P2 mà không thấy W1/W2, chỉ được chọn phone cho những interval thực sự được biết là **đơn nguồn theo phạm vi dữ liệu đã xác minh**, không khẳng định watch ghi 0 bước nếu nguồn watch chưa đồng bộ hoặc chưa được đọc.

### 12.3. iOS: không phát hiện read denial một cách chắc chắn

HealthKit có mô hình privacy đặc biệt: ứng dụng không thể dùng `HKHealthStore.authorizationStatus(for:)` như kiểm tra đầy đủ **quyền đọc**. Người dùng từ chối read có thể khiến query giống **không có dữ liệu**.

Vì vậy, UI cần:

- Cung cấp **hướng dẫn mở Apple Health/Settings** khi người dùng muốn xem/cập nhật quyền.
- Không nói “Bạn đã từ chối quyền” nếu chưa có bằng chứng từ API/UX thích hợp.
- Không điền **0** vào ngày có query rỗng chỉ vì requestAuthorization callback thành công.
- Không dùng sự có mặt của một nguồn để suy đã đọc đầy đủ mọi nguồn còn lại.
- Nếu dữ liệu trước đó đã cache và quyền sau này không rõ/đã thay đổi, áp dụng **chính sách hiển thị/lưu dữ liệu sức khỏe** riêng.

### 12.4. Quyền có thể bị thay đổi ngoài app

User có thể vào Health Connect/Apple Health để:

- Thu hồi quyền đọc bước chân của ứng dụng.
- Thay đổi nguồn dữ liệu được ưu tiên trong ứng dụng sức khỏe.
- Xóa một số samples hoặc cả nguồn dữ liệu.
- Chỉnh quyền của ứng dụng ghi từ watch/phone.
- Không đồng bộ đồng hồ trong một thời gian.

Khi app trở lại foreground hoặc sync chạy lại, **đọc lại quyền/availability phù hợp** và thực hiện reconciliation theo dữ liệu quan sát được. Không giữ mãi cờ `hasPermission=true` trong Room/UserDefaults để vượt quyết định OS.

### 12.5. Quyền đọc và quyền ghi không giống nhau

Ứng dụng chỉ cần hiển thị bước chân đã được hệ thống ghi thì thường chỉ cần **read** cho kiểu dữ liệu liên quan; không tự xin **write steps** để “đồng bộ lại” nếu sản phẩm không có chức năng ghi dữ liệu hoạt động được phép. Việc xin quyền tối thiểu giúp giảm rủi ro quyền riêng tư và đơn giản hóa test matrix.

### 12.6. Không tạo mặc định 0 cho các trường hợp lỗi

Tránh mẫu code:

~~~kotlin
val steps = runCatching { reader.readToday() }
    .getOrDefault(0L) // SAI: permission/error -> 0
~~~

Thay bằng kết quả có loại:

~~~kotlin
sealed interface StepsLoadState {
    data object Loading : StepsLoadState
    data object PermissionRequired : StepsLoadState
    data object DataUnavailable : StepsLoadState
    data object CoverageUnconfirmed : StepsLoadState
    data class Ready(val steps: Long) : StepsLoadState
    data class NeedsPolicy(val reason: String) : StepsLoadState
    data class Failure(val category: String) : StepsLoadState
}
~~~

Đường `Ready(0)` chỉ hợp lệ nếu **hệ thống đã đủ điều kiện để coi tổng quan sát được là 0 theo contract**, không phải catch-all lỗi API. Trong bài tập có dữ liệu rõ, `Ready(2480)` là trạng thái duy nhất sau đầy đủ validation và policy.

## 13. Thời gian thực: timezone, ranh giới ngày và số bước tổng hợp

### 13.1. Fixture đã đơn giản hóa có chủ đích

Tình huống `doi-chieu-buoc-chan` nói **cùng ngày, cùng múi giờ**. Vì vậy có thể so trực tiếp `07:00,07:10,07:20,07:30` sau khi gắn ngày/timezone thống nhất. Không được tự gắn một ngày thực tế của người dùng hay dùng đồng hồ hệ thống hiện tại để thay dữ kiện.

Trong production, cần ghi **Instant UTC (hoặc equivalent absolute time)** cho record, kèm timezone nguồn/hiển thị khi cần. Hai mẫu có cùng chuỗi giờ địa phương ở hai timezone khác nhau **không nhất thiết cùng một khoảng thực**.

### 13.2. Tính cửa sổ ngày bằng timezone

Một ngày người dùng chọn `D` theo timezone `Z` nên được biểu diễn:

~~~text
dayStart = LocalDate(D).atStartOfDay(Z).toInstant()
nextDayStart = LocalDate(D + 1 day).atStartOfDay(Z).toInstant()
queryWindow = [dayStart, nextDayStart)
~~~

Không dùng `23:59:59` làm end inclusive rồi trừ một millisecond. **Ngày có daylight saving transition** có thể dài 23 hoặc 25 giờ trong một số timezone; đừng mặc định ngày luôn chính xác 86.400 giây.

### 13.3. Khi đồng hồ đổi timezone

Ví dụ độc lập:

~~~text
Phone timezone khi tạo record: UTC+07
Watch timezone khi đồng bộ: UTC+09
Raw sample time: absolute Instants
UI day: người dùng chọn một timezone rõ ràng
~~~

Nếu chỉ so chuỗi local time, một mẫu có thể bị gắn vào sai ngày hoặc bị xem là trùng interval khi thực tế không cùng Instants. **Chuẩn hóa sang absolute time trước khi so start/end**, đồng thời giữ timezone metadata nếu cần giải thích cho user.

### 13.4. Ranh giới ngày không cho phép chia steps vô điều kiện

Nếu một sample bước chân **[23:55,00:05)** có `steps=600` và đi qua midnight, không thể tự gán **300 bước cho ngày trước** và **300 bước cho ngày sau** chỉ vì thời gian chia đôi. Cần:

- Mẫu nhỏ hơn có ranh giới rõ, hoặc
- Một API nền tảng có ngữ nghĩa aggregation theo ngày mà app chấp nhận, hoặc
- Một chính sách phân bổ/ước lượng được công bố và kiểm thử riêng.

Khi chưa có, đánh dấu **BOUNDARY_NEEDS_POLICY** cho daily aggregation, không lặng lẽ “slice 50/50”.

### 13.5. Đồng hồ thiết bị có thể không đồng bộ

Sự kiện thực có thể bị ghi với timestamp lệch do clock drift, offline clock change hoặc round-to-minute trong một ứng dụng nguồn. Không mặc định hai interval **gần bằng nhau** là trùng tuyệt đối và hợp nhất sample bằng cách làm tròn timestamp.

Nếu muốn có **tolerance**, ví dụ ±5 giây, phải định nghĩa rõ:

1. Loại sai lệch nào được coi tương đương?
2. Có bằng chứng hai sample mô tả cùng hoạt động không?
3. Việc làm tròn có thể khiến hai interval liền kề thành overlap không?
4. Có cho phép normalize start/end để ra identical window không?
5. Trong audit có giữ raw timestamps để truy lại không?

**Bài tập hiện tại dùng exact boundaries**, không cần tolerance. Không tự thêm “±n phút” rồi làm kết quả khác 2480.

### 13.6. Time zone và permission đều ảnh hưởng coverage

Nếu ứng dụng không biết timezone của bản ghi hoặc không được đọc một phần dữ liệu lịch sử, **READY daily total** có thể là kết luận quá mạnh. Các trạng thái `TIME_SCOPE_UNKNOWN`, `PARTIAL_COVERAGE` và `PERMISSION_MISSING` giúp phân biệt lý do thiếu dữ liệu; không tự điền khoảng trống bằng bước bằng 0.

## 14. Tác vụ nền, đồng bộ ngoại tuyến và thay đổi sau khi tính tổng

### 14.1. Pipeline phải idempotent qua process death

Mobile app thường bị hệ điều hành dừng, trì hoãn công việc nền hoặc mất mạng. Một job import có thể chạy:

~~~text
T0: đọc Health Connect/HealthKit một phần dữ liệu
T1: ghi bản raw đã xác minh vào local DB
T2: process bị kết thúc trước khi cập nhật snapshot
T3: app restart; job import lại cùng các samples
T4: dedup/upsert giữ đúng identity
T5: tính lại kết quả từ một snapshot nhất quán
~~~

Với fixture, dù T3 nhận lại W1 một lần nữa, **tổng vẫn là 2480**. Không cập nhật `dailySteps += importedSample.steps` mỗi lần job chạy; cách này sẽ cộng trùng bất cứ khi nào retry.

### 14.2. Android WorkManager không phải nguồn sự thật của bước chân

WorkManager giúp điều phối tác vụ nền cần điều kiện phù hợp, nhưng không bảo đảm **luôn chạy ngay khi đồng hồ ghi được một bước**. Dữ liệu gốc thuộc Health Connect/nguồn cảm biến; local DB lưu snapshot và cursor; worker chỉ là **người thực thi nhập lại**.

Khi chạy:

- Kiểm tra provider availability và quyền đọc.
- Xử lý giới hạn background/foreground policy theo target Android.
- Đọc dữ liệu với cửa sổ và pagination đúng.
- Retry lỗi tạm thời, không retry permission denial vô hạn.
- Không xóa dữ liệu gốc do ứng dụng khác sở hữu.
- Đánh dấu trạng thái `STALE` khi snapshot chưa cập nhật, không gọi đó là 0 steps.

### 14.3. iOS HealthKit background delivery không hứa realtime

HealthKit có cơ chế quan sát/thông báo dữ liệu và truy vấn thay đổi được hỗ trợ, nhưng thời gian callback còn tùy hệ điều hành, quyền, năng lượng, cấu hình và lifecycle. Khi app được mở lại, cần **đồng bộ lại từ mốc/cursor/anchor hợp lệ**, kiểm tra source/version và áp reconciliation deterministic.

Nếu người dùng không cho background update/health read, app có thể hiển thị **dữ liệu lần cập nhật cuối** hoặc hướng dẫn rõ, không tự tăng số bước theo dự đoán.

### 14.4. Record được sửa hoặc xóa

Tình huống riêng:

~~~text
T0: watch/W1 count=960 đã được import.
T1: Nguồn gốc hợp lệ sửa W1 thành 970 với version mới.
T2: App nhận thông báo change.
T3: Upsert versioned replacement trong transaction.
T4: Tính lại snapshot theo chính sách.
~~~

Đây **không phải re-import không thay đổi**. Không thể vẫn assert tổng 2480 sau khi nguồn thực sự sửa steps mà chưa làm lại phép tính. Nếu dữ liệu sửa là W1=970 và mọi mẫu khác không đổi, theo chính sách watch ưu tiên tổng **sẽ thành 2490**; ví dụ chỉ minh họa **versioned update**, không thay đổi đáp án của **fixture gốc**.

Nếu nguồn xóa W1 và P1 vẫn còn, một snapshot mới có thể chọn P1 cho interval đầu **nếu quyền/coverage còn đầy đủ**; không giữ shadow decision của một watch record đã bị xóa. Mọi thay đổi cần provenance và trạng thái quyền phù hợp.

### 14.5. Quyền bị thu hồi trong lúc sync

Nếu user đổi quyền sức khỏe khi job đang chạy:

- Không lấy **grant cũ** làm bằng chứng được tiếp tục mọi truy vấn sau đó.
- Xử lý lỗi permission/resource và dừng/điều chỉnh job theo contract.
- Những bản raw đã lưu trước đó phải có chính sách retention/hiển thị phù hợp với quyền riêng tư hiện tại.
- Không gắn “0 bước” để thay dữ liệu không đọc được.
- Không gửi dữ liệu sức khỏe sang backend nếu người dùng chưa đồng ý và product purpose chưa cho phép.

### 14.6. Đổi tài khoản trong lúc import

~~~text
T0: User A bật đọc dữ liệu bước chân.
T1: Import A đọc sample P1/W1, callback chờ DB.
T2: User logout A và login B.
T3: Callback A hoàn tất.
Expected:
  không ghi samples của A vào partition B;
  không hiển thị tổng A trong UI B;
  worker lưu/dừng theo owner và session generation.
~~~

Quyền Health Connect/HealthKit là quyền ứng dụng/nền tảng, **không tự giới hạn theo backend account đang active**. Khi dữ liệu có thể gắn với nhiều profile, đội phát triển phải xác minh cả **OS health store scope** và **account/business scope** trước commit.

### 14.7. Source mất đồng bộ không phải source bằng 0

Đồng hồ có thể hết pin, không đeo, tắt Bluetooth, chưa sync với điện thoại hoặc không ghi bước trong khoảng cần đọc. Những tình huống này có ý nghĩa khác nhau nhưng có thể đều làm **không thấy sample watch**. Nếu chính sách chỉ cho phép ưu tiên watch khi được xác nhận có sample và coverage, đừng tự gán **watch 0** hoặc tuyên bố “đồng hồ không hoạt động” chỉ vì query thiếu dữ liệu.

## 15. Quyền riêng tư, độ tin cậy và cách trình bày kết quả

### 15.1. Số bước là dữ liệu hành vi liên quan sức khỏe

Dữ liệu steps theo thời gian có thể tiết lộ **nhịp sinh hoạt, thời gian hoạt động, khoảng nghỉ, thói quen di chuyển và việc sử dụng thiết bị**. Ngay cả khi không có GPS, các khoảng bước chân chi tiết vẫn có thể nhạy cảm trong bối cảnh làm việc, bảo hiểm, y tế hoặc các mối quan hệ cá nhân.

Ứng dụng cần:

1. Chỉ đọc **loại dữ liệu và khoảng thời gian thực sự phục vụ mục đích**.
2. Giải thích **phone/watch priority** và mức độ chắc chắn của kết quả.
3. Tách lựa chọn **đọc từ kho sức khỏe** khỏi lựa chọn **gửi lên server/chia sẻ với bên khác**.
4. Giới hạn retention của raw samples, source metadata và derived snapshots.
5. Mã hóa/bảo vệ local storage/transport theo threat model, không lưu token trong record bước chân.
6. Có chính sách **thu hồi quyền, xóa dữ liệu đã import và thay đổi tài khoản**.

OS Health permission là một phần ranh giới, **không phải giấy phép vĩnh viễn cho mọi mục đích xử lý**.

### 15.2. Không gửi dữ liệu sức khỏe đi chỉ vì đã đọc được

Ví dụ người dùng bật “Hiển thị bước chân hôm nay” trên điện thoại. Nếu tính năng chỉ cần local UI, không mặc định upload từng interval lên analytics hoặc backend:

~~~text
Health Connect / HealthKit -> app-local aggregation -> UI
                                         |
                                         +-> optional export
                                             chỉ khi user chủ động,
                                             product policy cho phép.
~~~

Việc upload raw steps/thiết bị/sự kiện hoạt động để “chẩn đoán lỗi” có thể làm lộ thói quen của người dùng. Với telemetry, thường chỉ cần **mã lỗi, policyVersion, số lượng mẫu, status và thời lượng xử lý**, không cần raw activity history.

### 15.3. Data minimization cho provenance

Không thu thập serial number, Apple ID, account email, vị trí chi tiết hoặc device hardware ID nếu chính sách chọn nguồn chỉ cần một định danh **source class đã được xác minh**. Trong một số tình huống, việc xác minh nguồn đòi device metadata, nhưng hãy giữ **trường tối thiểu và hạn chế truy cập**.

Một mẫu log an toàn:

~~~text
event=steps_reconciliation_finished
policy=watch-preferred-exact-interval-v1
unique_sample_count=4
selected_count=3
status=READY
duration_ms=12
~~~

**Không log raw health samples hoặc source-specific user IDs** vào crash analytics. Con số duration chỉ là ví dụ định dạng log, không phải thời gian benchmark thực tế.

### 15.4. Giao diện cần chỉ rõ trạng thái dữ liệu

| Điều kiện | Ví dụ UI |
| --- | --- |
| Fixture đủ và đối chiếu hợp lệ | **“2.480 bước — đã đối chiếu; ưu tiên đồng hồ ở khoảng trùng.”** |
| Có mẫu raw nhưng overlap chưa xử lý | “Một số khoảng dữ liệu chồng lấn; chưa thể tính tổng đối chiếu.” |
| Android chưa cấp read permission | “Cần quyền đọc bước chân trong Health Connect.” |
| HealthKit query không có record, read access không xác minh được | “Chưa có dữ liệu để hiển thị; kiểm tra quyền và nguồn trong Health.” |
| Watch chưa sync, chỉ có phone được quan sát | “Dữ liệu hiện có từ điện thoại; có thể thiếu đồng hồ.” |
| Snapshot cũ khi app offline | “Cập nhật lần cuối lúc …; dữ liệu có thể đã thay đổi.” |
| Record bị nguồn sửa/xóa | “Đang đối chiếu lại dữ liệu đã thay đổi.” |

Chỉ hiển thị tổng 2480 ở **fixture cụ thể**, hoặc ở một tập dữ liệu khác khi phép tính thực sự ra kết quả đó. Trên thiết bị thật, số steps có thể khác và không được cố ép khớp fixture.

### 15.5. Những khác biệt cần tránh khi so Android và iOS

| Chủ đề | Health Connect | HealthKit |
| --- | --- | --- |
| Kho dữ liệu | Trên môi trường Android được hỗ trợ. | Trên hệ sinh thái Apple hỗ trợ HealthKit. |
| Identity record | Metadata record ID/client ID tùy nguồn. | Sample UUID trong HealthKit. |
| Data origin | Ứng dụng/package ghi dữ liệu. | SourceRevision/source ứng dụng, device optional. |
| Timestamp | StepsRecord startTime/endTime. | HKQuantitySample startDate/endDate. |
| Đơn vị steps | StepsRecord count. | Quantity count() phải kiểm tra/conversion. |
| Read permission | Có API kiểm tra quyền được cấp theo thư viện/OS. | Quyền đọc được bảo vệ riêng tư; không suy grant từ authorizationStatus(for:). |
| Raw vs aggregate | Records vs aggregate query có semantics riêng. | SampleQuery vs statistics query có semantics riêng. |
| Background sync | Hạn chế WorkManager/OS/provider. | HealthKit observer/anchored queries và OS scheduling. |

Không gọi cả hai “đồng bộ bước chân chuẩn” rồi giả số luôn giống nhau; nền tảng có thể dùng nguồn, query window và aggregation khác nhau. **Điểm thống nhất là contract ứng dụng định nghĩa**, không phải lớp UI bắt buộc hiển thị cùng con số với ứng dụng Health của hệ điều hành.

### 15.6. Quyền nguồn và quyền người dùng sau khi đổi tài khoản

Nếu thiết bị được sử dụng chung, ứng dụng cần biết dữ liệu kho sức khỏe thuộc **profile/user nào** và backend account nào được phép xem. Nếu không có cơ chế liên kết an toàn, không tự áp sample của OS user A vào account B.

Khi user logout, app có thể phải **ẩn/giải phóng cached health data**, dừng background import và xử lý retention theo policy. Điều này không đồng nghĩa xóa dữ liệu gốc trong Health Connect/HealthKit mà người dùng hoặc một ứng dụng khác sở hữu.

### 15.7. Hiển thị độ bất định là hành vi đúng

Một hệ thống đối chiếu tốt không cần “tạo ra số mọi lúc”. Khi có interval chưa có quy tắc, missing permission hoặc source không rõ, **từ chối kết luận tổng cuối** là một hành vi đúng và có ích. Nó giúp người dùng và đội QA phân biệt:

- Chưa có dữ liệu.
- Chưa có quyền.
- Dữ liệu có nhưng thiếu provenance.
- Dữ liệu có nhưng overlap không phân xử được.
- Dữ liệu đủ và đã tính theo policy được công bố.

## 16. Kiểm thử theo tầng: logic, lưu trữ, SDK và thiết bị thật

### 16.1. Cần các lớp bằng chứng riêng

| Lớp test | Công cụ ví dụ | Chứng minh | Chưa chứng minh |
| --- | --- | --- | --- |
| **Domain unit test** | Kotlin JUnit, Swift XCTest, fake samples. | Identity dedup, interval half-open, tổng 3380/2480, NeedsPolicy. | Health permission, OS source metadata và đồng bộ thật. |
| **Persistence integration test** | Room/SQLite/SwiftData/Core Data test store. | Unique key, transaction, re-import, update/delete. | Watch/sensor xuất dữ liệu thật. |
| **SDK adapter test** | Fake Health Connect/HealthKit gateway, query stubs. | DTO mapping, lỗi/paging/permission states. | Hành vi OS/health store ngoài fake. |
| **Device test** | Điện thoại Android/iPhone thật, đồng hồ, kho sức khỏe thử. | Quan sát record thực, quyền, nguồn, timezone/lifecycle trong môi trường đó. | Tất cả OEM/OS/watch model. |
| **End-to-end user workflow** | Một tài khoản test với phone/watch và consent rõ. | Các trạng thái UI, import, revoke, reimport, giải thích nguồn. | Tính chính xác y tế hoặc tương đương số trong mọi kho. |

Nếu chỉ chạy thuật toán trên fixture giả, báo **UNIT PASS**. Không báo “Health Connect/HealthKit đồng bộ trên mọi thiết bị đã PASS” khi chưa kiểm tra permission/source/query thật.

### 16.2. Hệ thống phép thử phải ghi đúng phạm vi

Đối với mỗi ca:

~~~text
Test ID:
Purpose:
Platform / OS / device / watch model:
App build / SDK version / health provider:
Source metadata:
Read permission and health-store availability:
Time window + timezone + interval semantics:
Input raw samples / record count:
Expected dedup + reconciliation status:
Actual output:
Selected vs shadowed sample keys:
Evidence (sanitized):
Status: PASS / FAIL / NOT RUN
Remaining risk:
~~~

Không ghi raw sample UUID/health IDs của người dùng thật vào ticket công khai. Nếu cần chứng minh record identity trong môi trường QA, dùng **sample IDs giả/được mã hóa có kiểm soát** và lưu evidence trong quyền hạn phù hợp.

### 16.3. Các nhóm kiểm thử cần có

1. **Identity:** duplicate import cùng payload và collision khác payload.
2. **Time:** half-open, equal, adjacent, partial overlap, containment, crossing midnight.
3. **Source:** only watch, only phone, both, unknown, nhiều cùng nguồn.
4. **Aggregation:** raw sum vs reconciled sum vs nền tảng aggregate.
5. **Permission:** missing/changed/limited read; đặc biệt HealthKit privacy.
6. **Lifecycle:** WorkManager/HealthKit background update, process death, retry.
7. **Data changes:** record modified/deleted, source sync delay, offline cache.
8. **Account/privacy:** đúng user/profile, consent và telemetry không lộ samples.

### 16.4. Không thử bằng “tăng số bước” nếu không an toàn

Để test cảm biến thực, **không cần ép người dùng chạy bộ hoặc thực hiện vận động nguy hiểm** chỉ để đạt một tổng. Có thể dùng synthetic samples ở tầng adapter/kho test theo API được phép, hoạt động nhẹ tự nguyện hoặc record fixture do nhóm sở hữu, rồi kiểm tra provenance và quyền. Quan trọng là test **quy tắc ứng dụng**, không xác nhận hoạt động thể chất của người khác.

Nếu dùng thiết bị thật và dữ liệu sức khỏe thật, phải có đồng ý phù hợp, giới hạn mục đích và không tải dữ liệu người dùng lên hệ thống kiểm thử không được phép.

## 17. Ma trận 48 ca kiểm thử đối chiếu bước chân

Đây là **đề xuất kiểm thử**, không phải kết quả các ca đã được chạy. Mỗi ca có một fixture/precondition độc lập. Đặc biệt, không được lấy steps từ các ca lỗi/chồng lấn rồi cộng vào tổng **2480** của fixture chính.

### 17.1. Nhóm M01–M12: identity, duplicate và tính bất biến

| Mã | Điều kiện/thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **M01** | Nhập đúng 5 dòng fixture được giao. | 4 identity duy nhất theo (source,sample_id). |
| **M02** | Khử trùng dòng watch/W1 thứ hai có payload giống hệt. | Không cộng thêm 960; raw unique steps = 3380. |
| **M03** | Cùng interval P1/W1 nhưng source và ID khác. | Giữ hai raw records; **không** coi P1 là duplicate identity của W1. |
| **M04** | Đối chiếu cả fixture sau khử trùng. | Chọn W1/P2/W2; reconciled = **2480**. |
| **M05** | Import lại 5 dòng đúng như lần đầu. | 4 mẫu duy nhất; raw 3380; reconciled 2480. |
| **M06** | Đảo thứ tự năm dòng input. | Cùng tập selected/shadowed và cùng hai tổng. |
| **M07** | Có phone/P1 và watch/W1 cùng sample_id giả định là X. | Khóa `(source,X)` vẫn phân biệt hai mẫu. |
| **M08** | Cùng `watch/W1` nhưng count đổi 960→970, không có version. | INVALID_INPUT hoặc CONFLICTING_IDENTITY, không silently override. |
| **M09** | Cùng key nhưng start/end bị thay đổi không có version. | Collision được phát hiện; không coi duplicate y nguyên. |
| **M10** | sample_id rỗng, count âm hoặc end ≤ start. | Reject sample/INVALID_INPUT; không cộng dữ liệu lỗi. |
| **M11** | Đọc lại snapshot sau process restart. | Unique constraint và tổng không đổi; không dựa counter RAM. |
| **M12** | Giả lập tổng Long overflow khi nhập số rất lớn. | Controlled error, không wrap thành số âm/tổng hợp lệ. |

### 17.2. Nhóm M13–M24: thời gian và quy tắc nguồn

| Mã | Điều kiện/thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **M13** | P1 và W1 cùng [07:00,07:10). | WATCH W1=960 được chọn; P1=900 shadowed. |
| **M14** | Interval [07:10,07:20) chỉ có phone/P2. | Chọn P2=700, không bỏ phone toàn ngày. |
| **M15** | Interval [07:20,07:30) chỉ có watch/W2. | Chọn W2=820. |
| **M16** | P2 [07:10,07:20) và W2 [07:20,07:30). | Không overlap vì end exclusive; cả hai được chọn. |
| **M17** | PX [07:05,07:15) và WX [07:10,07:20), ca riêng. | NEEDS_POLICY; không chia 600/750 theo phút. |
| **M18** | PY [08:00,08:12) và WY [08:08,08:18), ca riêng. | NEEDS_POLICY; không suy tổng từ 610/680. |
| **M19** | Watch chứa trọn phone nhưng có phần ngoài cửa sổ phone. | Không tự prorate; yêu cầu chính sách containment nếu tổng cửa sổ chưa định nghĩa. |
| **M20** | Hai watch samples khác identity cùng interval. | AMBIGUOUS_SAME_SOURCE_INTERVAL/NEEDS_POLICY, không cộng bừa. |
| **M21** | Một record nguồn chưa xác minh là phone hay watch. | SOURCE_UNKNOWN; không tự áp ưu tiên từ package name. |
| **M22** | Sample nằm qua midnight trong ngày cần tính. | BOUNDARY_NEEDS_POLICY; không chia đều steps giữa hai ngày. |
| **M23** | Chuỗi 07:00 cùng local time nhưng khác timezone. | Chuyển Instants trước khi so, không coi trùng sai. |
| **M24** | Một ngày có daylight-saving transition. | Cửa sổ là local midnight tới local midnight kế tiếp; không cố định 24 giờ. |

### 17.3. Nhóm M25–M36: Health Connect, HealthKit và quyền đọc

| Mã | Điều kiện/thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **M25** | Android Health Connect provider không khả dụng. | PROVIDER_UNAVAILABLE; không hiển thị 0 bước giả. |
| **M26** | Android READ_STEPS chưa được cấp hoặc đã revoke. | PERMISSION_MISSING, không query trái quyền và không đổi thành 0. |
| **M27** | Android có quyền, đọc StepRecords với start/end/count. | Adapter giữ ID, Instants, count và provenance có kiểm tra. |
| **M28** | Health Connect readRecords trả nhiều trang. | Import đủ các trang theo API; không báo READY từ trang đầu. |
| **M29** | Health Connect data origin là app đồng bộ cả phone/watch. | Không suy package đó là watch nếu thiếu device mapping. |
| **M30** | Health Connect aggregate trả số khác raw/reconciled. | Ghi rõ khác semantics, không double-correct hoặc tuyên bố platform sai. |
| **M31** | User xóa hoặc sửa một record trong health store. | Import deletion/update rồi recompute snapshot đúng, không giữ record cũ. |
| **M32** | iOS HealthKit không khả dụng hoặc không có entitlement phù hợp. | Có hướng xử lý availability/error, không coi 0 bước. |
| **M33** | iOS requestAuthorization completion thành công nhưng read query rỗng. | Không suy đã được cấp đọc hoặc đã từ chối; trạng thái coverage chưa xác định. |
| **M34** | HealthKit sample sourceRevision và device nil/unknown. | SOURCE_UNKNOWN nếu không phân loại phone/watch đáng tin. |
| **M35** | HealthKit sample có quantity không hữu hạn/âm/không phù hợp count policy. | Controlled validation error, không làm tròn tùy tiện. |
| **M36** | HealthKit statistics khác tổng raw steps. | So cửa sổ/nguồn/quyền/aggregation semantics trước khi kết luận. |

### 17.4. Nhóm M37–M48: vòng đời, quyền riêng tư và UI

| Mã | Điều kiện/thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **M37** | Android worker import bị process death giữa batch. | Sau restart/retry, không double count và snapshot nhất quán. |
| **M38** | iOS anchored/background update đến trễ. | Import cùng record theo identity, không tăng tổng do callback lặp. |
| **M39** | Android user cấp rồi thu hồi read steps từ Settings/Health Connect. | Recheck, trạng thái quyền thích hợp, không hiển thị 0 giả. |
| **M40** | iOS user đổi quyền read trong Apple Health. | UX không suy denial từ query rỗng; hướng dẫn phù hợp và bảo vệ cache. |
| **M41** | Đồng hồ chưa đồng bộ, chỉ thấy phone. | Có thể chỉ là partial coverage; không khẳng định watch ghi 0. |
| **M42** | User A logout, B login trước callback import A. | Không ghi/hiển thị dữ liệu A dưới owner B. |
| **M43** | User revoke quyền đọc sau khi dữ liệu đã cache. | App xử lý cached health data theo consent/retention, không tiếp tục truy vấn trái quyền. |
| **M44** | Backend upload bước chân chưa được user cho phép. | Không gửi dữ liệu nhạy cảm chỉ vì có OS health read permission. |
| **M45** | Logs/crash reports khi reconcile lỗi. | Không chứa raw health samples, token, GPS hay ID nhạy cảm. |
| **M46** | UI gặp NEEDS_POLICY do partial overlaps. | Không hiển thị subtotal như tổng ngày đã xác nhận. |
| **M47** | UI nhận READY với fixture và provenance đầy đủ. | Hiển thị 2480 + policy/nguồn đã chọn, không gắn nhãn 3380 là tổng sau đối chiếu. |
| **M48** | Thiết bị thật không trả record/không có dữ liệu test. | Ghi NOT RUN hoặc NO_RECORDS_OBSERVED theo bằng chứng; không suy user đi 0 bước. |

### 17.5. Tiêu chí đánh giá theo lớp

**M01–M24:** cần chạy unit test có fixture hoặc thuật toán tương đương. Đây là test ngữ nghĩa **record/time/policy**, không đòi ứng dụng Health thực. **M25–M36:** cần SDK adapter/mock tests và ít nhất một số đường **thiết bị thật** để kiểm chứng provider, metadata và privacy semantics. **M37–M48:** cần persistence/lifecycle/UI/security tests với data fixture, account và quyền trong môi trường kiểm soát.

Không đánh dấu M33 PASS bằng cách kiểm tra `authorizationStatus(for:)` của HealthKit như read grant; đó chính là điều test cần tránh. Không đánh dấu M27 PASS từ DTO giả mà chưa từng chạy adapter trên Health Connect thật nếu kết quả báo cáo là **DEVICE PASS**.

### 17.6. Bản mẫu kiểm thử dùng dữ liệu tổng hợp

~~~text
Test ID: M04
Policy: watch-preferred-exact-interval-v1
Input: fixture doi-chieu-buoc-chan, cùng ngày/timezone
Precondition:
  5 input rows, source classification verified by fixture
  1 duplicate (watch,W1)
Steps:
  validate -> identity dedup -> interval classify
  -> watch priority -> reconcile
Expected:
  unique_samples = 4
  raw_unique_steps = 3380
  selected = [watch/W1, phone/P2, watch/W2]
  shadowed = [phone/P1]
  reconciled_steps = 2480
Actual: ...
Evidence: sanitized input fixture, assertions, decisions
Status: PASS / FAIL / NOT RUN
~~~

Ví dụ này là **mẫu báo cáo**, không khẳng định code Kotlin/Swift hoặc Health SDK đã chạy thực. Khi test thực, `Actual` cần được điền từ kết quả quan sát, không sao chép `Expected`.

## 18. Bài thực hành tích hợp `doi-chieu-buoc-chan` — phần đề

**Mục tiêu:** xây một pipeline đọc và đối chiếu số bước theo **khoảng thời gian và nguồn mẫu** cho ứng dụng mobile chạy trên cả Android lẫn iOS, giải thích được kết quả và giới hạn dữ liệu. **Bộ dữ kiện chuẩn nằm ở mục 2.1**; không tạo một bộ số liệu khác rồi gọi là đáp án của bài tập.

### 18.1. Nhiệm vụ A — Chuẩn hóa dữ liệu

Từ năm dòng input trong mục 2.1:

1. Viết một cấu trúc `StepSample(source, sampleId, start, end, steps)`.
2. Ghi rõ đơn vị `steps` là **bước**, không phải phút hay mét.
3. Khẳng định mọi khoảng dùng quy ước `[start,end)`, cùng ngày và cùng timezone đã được cấp.
4. Chọn một miền thời gian chuẩn cho production (**Instant**) và nêu cách giữ `LocalDate + ZoneId` khi dựng cửa sổ ngày.
5. Validate `start < end`, steps không âm, identity không rỗng.
6. Giải thích vì sao `(source,sample_id)` là khóa khử trùng của **bài này**, còn dữ liệu Health Connect/HealthKit thật có identity/provenance riêng.

**Đầu ra A:** bảng mẫu đã validate và lời giải thích khóa/interval, chưa chọn nguồn ưu tiên.

### 18.2. Nhiệm vụ B — Khử trùng theo identity

1. Liệt kê các identity duy nhất sau khi import.
2. Chỉ rõ dòng nào được xem là duplicate và vì sao.
3. Tính **raw unique steps** nhưng chưa áp nguồn ưu tiên.
4. Giải thích vì sao P1 và W1 **không phải duplicate identity**.
5. Import lại toàn bộ input và chứng minh count/tổng unique không đổi.
6. Tạo một test **cùng W1 nhưng steps khác** để thể hiện collision, không dùng kết quả test đó như một mẫu mới của fixture.

**Đầu ra B:** danh sách identity duy nhất, số mẫu, tổng raw unique, test re-import và test collision.

### 18.3. Nhiệm vụ C — Chọn nguồn theo interval

1. Nhóm các mẫu duy nhất theo interval.
2. Với mỗi interval, nêu cả nguồn có mặt và nguồn được chọn.
3. Nếu phone và watch cùng phủ trọn interval, ưu tiên watch.
4. Nếu chỉ một nguồn có mặt trong interval, giữ nguồn đó.
5. Tính tổng reconciled theo các mẫu được chọn.
6. Ghi ít nhất một **reason code** cho mẫu không chọn và giải thích tại sao nó không phải “cảm biến đo sai”.

**Đầu ra C:** bảng interval → selected sample → steps → reason, kèm hai con số **raw unique** và **reconciled**, có nhãn khác nhau.

### 18.4. Nhiệm vụ D — Hai ca overlap độc lập

Không sử dụng tổng các ca này để sửa đáp án của fixture chính.

**Ca D1:**

~~~text
phone PX: [07:05,07:15), steps=600
watch WX: [07:10,07:20), steps=750
~~~

**Ca D2:**

~~~text
phone PY: [08:00,08:12), steps=610
watch WY: [08:08,08:18), steps=680
~~~

Với **mỗi ca độc lập**, hãy:

1. Tính interval giao nhau theo quy ước half-open.
2. Nêu vì sao hai khoảng **không trùng khít**.
3. Giải thích tại sao dữ liệu không cho biết bước phân bố trong phần giao.
4. Chọn trạng thái `NEEDS_POLICY` và ghi **cần quy tắc riêng**.
5. Đề xuất **dữ liệu/quyết định nghiệp vụ bổ sung** để có thể giải quyết trong phiên bản tương lai, nhưng **không tự áp dụng** hay tính tổng thay thế.

**Đầu ra D:** hai bản ghi trạng thái NEEDS_POLICY với overlap intervals và lời giải thích; **không có một con số reconciled giả**.

### 18.5. Nhiệm vụ E — Đối chiếu Health Connect và HealthKit

Thiết kế hai adapter, **không cần viết một ứng dụng đầy đủ**:

**Android:**

- Xác định record type tương ứng với steps.
- Mô tả permission check và request path hợp lệ.
- Map record ID, data origin, device metadata (nếu có), start/end/count.
- Trình bày lúc nào **không thể xác định record là watch/phone** chỉ từ package.
- Phân biệt raw records và aggregate query.

**iOS:**

- Xác định sample type và đơn vị steps.
- Mô tả authorization request và **giới hạn khả năng biết read permission**.
- Map sample UUID, sourceRevision, device, startDate/endDate, quantity.
- Phân biệt sample query và statistics query.
- Khi query rỗng, đề xuất UI **không nói user đi 0 bước hoặc chắc chắn từ chối quyền**.

**Đầu ra E:** một bảng `platform → identity → source/provenance → interval → count → permission semantics`, cùng ít nhất hai lỗi SDK có trạng thái riêng.

### 18.6. Nhiệm vụ F — Bảo đảm tính nhất quán và riêng tư

Thiết kế:

1. Bảng raw sample có unique key theo owner/source/sampleId phù hợp.
2. Snapshot reconciliation có `policyVersion` và trạng thái `READY/NEEDS_POLICY/MISSING_PERMISSION`.
3. Transaction import/reconcile để không tính từ nửa batch.
4. Retry sau process death mà không làm tổng tăng.
5. Đường nhận versioned update/delete từ nguồn; khác với re-import cùng payload.
6. Trường hợp user A logout/B login khi callback A về muộn.
7. Chính sách không log raw health data và không upload khi chưa có mục đích/consent.
8. Bộ test trên device thật với dữ liệu giả và quyền OS thực.

**Đầu ra F:** sơ đồ pipeline, tối thiểu sáu test cases M01–M48 và một mẫu test report `Actual/PASS/FAIL/NOT RUN`.

### 18.7. Mẫu worksheet để người học tự điền

~~~text
Practice ID: doi-chieu-buoc-chan
Assumptions:
  Same day/timezone: ...
  Interval semantics: ...
  Source priority: ...

Input row count: ...
Unique identity keys: ...
Unique sample count: ...
Duplicate rows: ...
Raw unique steps: ...

Interval decisions:
  07:00-07:10: ...
  07:10-07:20: ...
  07:20-07:30: ...

Reconciled steps: ...
Reimport expected: ...

Partial overlap D1: ...
Partial overlap D2: ...

Android Health Connect permission/state: ...
iOS HealthKit read access caveat: ...
When no records returned: ...

Evidence and unverified assumptions: ...
~~~

**Không dùng kết quả các mẫu PX/WX/PY/WY làm dữ liệu bổ sung của fixture**, vì mục đích bài tập là tách **phép tính có đủ quy tắc** khỏi **các tình huống chưa được phép suy tổng**.

### 18.8. Tiêu chí chấm theo năng lực

| Tiêu chí | Dấu hiệu đạt |
| --- | --- |
| **Định danh** | Khử trùng đúng source/sample_id, phát hiện W1 lặp và collision khác payload. |
| **Thời gian** | Dùng [start,end); nhận ra P2/W2 liền kề không giao. |
| **Ưu tiên nguồn** | Chọn watch ở interval trùng nhưng vẫn giữ phone ở interval đơn nguồn. |
| **Phép tính** | Phân biệt raw unique total và reconciled total, không đếm W1 hai lần. |
| **Thiếu quy tắc** | Hai ca overlap riêng đều NEEDS_POLICY; không chia bước. |
| **Nền tảng** | Nêu đúng kiểu record, metadata và read-permission caveats ở Android/iOS. |
| **Tính bền vững** | Re-import idempotent, transaction, versioned update khác duplicate. |
| **Quyền riêng tư** | Không coi thiếu quyền là 0 và không log/upload health data tùy tiện. |

## 19. Tự đối chiếu kết quả và checklist bàn giao

### 19.1. Đáp án cho dữ liệu gốc

**Sau identity dedup:** 4 khóa **phone/P1, watch/W1, phone/P2, watch/W2**. Dòng `watch/W1` thứ hai không làm tăng số mẫu hoặc số bước.

\[
\text{raw unique} = 900 + 960 + 700 + 820 = \boxed{3380}.
\]

**Theo watch priority** ở interval được cả hai nguồn phủ trọn:

~~~text
[07:00,07:10) -> watch/W1 = 960
[07:10,07:20) -> phone/P2 = 700
[07:20,07:30) -> watch/W2 = 820

Reconciled = 960 + 700 + 820 = 2480 steps
Shadowed = phone/P1 (900 steps)
~~~

Đây là **đáp án của fixture**, không phải tổng bước chân ngày hôm nay của một người dùng. **Re-import cùng dữ liệu:** vẫn 4 identity, **3380 raw unique**, **2480 reconciled**.

### 19.2. Đáp án cho hai ca partial overlap riêng

**D1:** `[07:05,07:15)` giao `[07:10,07:20)` ở **[07:10,07:15)**. Một khoảng chứa 600 bước, khoảng kia 750 bước; không biết có bao nhiêu bước thuộc phần giao. **Trả NEEDS_POLICY; không tính tổng đã đối chiếu.**

**D2:** `[08:00,08:12)` giao `[08:08,08:18)` ở **[08:08,08:12)**. Một khoảng có 610 bước, khoảng kia 680 bước; không thể suy steps trong bốn phút giao nhau chỉ bằng thời lượng. **Trả NEEDS_POLICY; không tính tổng đã đối chiếu.**

Hai đáp án này **không sửa 2480** của fixture ban đầu.

### 19.3. Các điều kiện phải giữ trong bài nộp

- [ ] Cùng ngày và timezone trong fixture; mọi interval bao đầu, loại cuối.
- [ ] `source/sample_id` là identity; không coi `start/end` là khóa khử trùng.
- [ ] Mẫu watch/W1 lặp chỉ có **một** raw record sau dedup.
- [ ] Dòng phone/P1 vẫn được giữ trong dữ liệu gốc, nhưng `SHADOWED_BY_WATCH` khi tính tổng.
- [ ] Khoảng 07:10–07:20 chỉ có phone/P2 nên **không bị loại**.
- [ ] Khoảng 07:20–07:30 chỉ có watch/W2 nên **được chọn**.
- [ ] Tổng raw unique **3380** và reconciled **2480** có nhãn đúng.
- [ ] Re-import không đổi số mẫu/tổng; không cộng incrementally từ duplicate callbacks.
- [ ] Same ID khác payload không bị âm thầm cộng hoặc xóa; cần version/update policy.
- [ ] Partial overlap không bị chia tỷ lệ bước hay cắt số steps không có căn cứ.
- [ ] Health Connect data origin và HealthKit source không bị tự động đồng nhất với thiết bị vật lý.
- [ ] Missing Health Connect read grant và read access HealthKit không rõ đều **không bị đổi thành 0**.
- [ ] Timezone và local-day boundaries được làm rõ khi đưa ra production.
- [ ] Backend account/health-store profile, privacy purpose và retention được kiểm tra.
- [ ] Test report ghi **Actual, environment, PASS/FAIL/NOT RUN** trung thực.

### 19.4. Câu hỏi để tự đánh giá

1. **Vì sao W1 xuất hiện hai lần nhưng vẫn chỉ có 4 mẫu duy nhất?** Vì khóa `watch/W1` và payload lặp, không phải hai hoạt động khác nhau.
2. **Vì sao P1 không bị coi là duplicate của W1?** Khác source/identity; nó bị shadow theo priority chứ không bị khử khỏi raw records.
3. **Vì sao 3380 khác 2480?** Số đầu cộng tất cả raw unique; số sau loại trùng hoạt động theo chính sách chọn nguồn trong interval.
4. **Vì sao P2 được giữ khi đã có hai watch samples trong ngày?** Quy tắc ưu tiên theo từng interval, không bỏ mọi phone.
5. **Vì sao [07:10,07:20) và [07:20,07:30) không overlap?** Half-open loại mốc end của khoảng trước.
6. **Vì sao không chia PX=600 theo 5/10 phút?** Dữ liệu không nói bước phân bố đều theo thời gian.
7. **Health Connect DataOrigin cho biết điều gì?** Ứng dụng/nguồn dữ liệu ghi vào kho, không bảo đảm thiết bị thu thập.
8. **`authorizationStatus(for:)` trên HealthKit có xác nhận quyền đọc steps không?** Không; không dùng API đó suy read permission.
9. **Tại sao read query không có samples không đủ kết luận 0 bước?** Có thể thiếu quyền, coverage, sync hoặc user không mang thiết bị.
10. **Nếu watch/W1 được sửa hợp lệ thành 970, có còn assert 2480 không?** Không với snapshot mới; phải xử lý update có version và recompute. 2480 vẫn là đáp án **fixture gốc**.
11. **Nếu process chết khi import, nên làm gì?** Retry/upsert idempotently, tính lại từ snapshot nhất quán.
12. **Nếu user đổi tài khoản trong lúc read, quyền OS có tự bảo vệ account B không?** Không; phải kiểm tra owner/session generation ở repository.

### 19.5. Tiêu chí nghiệm thu bản mobile

Trước release Android/iOS, đội phát triển nên chứng minh:

1. Hai bản native hiểu cùng một **StepSample/interval/source rule** và cùng fixture đạt 2480.
2. Khử trùng đúng identity, quyết định nguồn có audit, không chỉnh/xóa raw health data của ứng dụng khác.
3. Một source unknown hoặc partial overlap không bị lặng lẽ tính thành READY.
4. Bộ read adapter phản ánh đúng **availability, permission, provenance, quantity và time range** theo platform.
5. Các kết quả query thiếu/không được đọc **không hiển thị là 0 hoạt động**.
6. Đồng bộ lại sau restart/offline không làm tổng tăng, update/delete có đường xử lý riêng.
7. Dữ liệu health samples được scope theo người dùng và bảo vệ trong logs/storage/transport.
8. Test **thiết bị thật** có bằng chứng riêng, không thay bằng unit test giả.

Nếu thiếu một điều kiện quan trọng, ghi **known limitation/NOT RUN** và chặn lời hứa “tổng tuyệt đối chính xác” trong UI. Việc công khai **NEEDS_POLICY** là lựa chọn đúng hơn tạo một con số không có chứng cứ.

## 20. Tài liệu tham khảo và tổng kết

### 20.1. Android Health Connect và hạ tầng ứng dụng

- [Android Developers — Health Connect](https://developer.android.com/health-and-fitness/health-connect): tổng quan kho dữ liệu sức khỏe, permission model, record types và hướng dẫn tích hợp SDK.
- [Android Developers — Health Connect Guides](https://developer.android.com/health-and-fitness/guides/health-connect): hướng dẫn đọc/ghi dữ liệu, quản lý quyền và kiểm soát truy cập theo phiên bản thư viện.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): local database, unique constraints, DAO và transactions.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): retry/background work có constraints, không thay nguồn sự thật dữ liệu bước chân.
- [Android Developers — App architecture](https://developer.android.com/topic/architecture): repository, state và phân tách UI/data layers.
- [Android Developers — Testing](https://developer.android.com/training/testing): unit, instrumentation, device và các nguyên tắc đo kết quả.

### 20.2. Apple HealthKit và Swift

- [Apple Developer — HealthKit](https://developer.apple.com/documentation/healthkit): loại dữ liệu, permission/privacy và query APIs.
- [Apple Developer — HKHealthStore](https://developer.apple.com/documentation/healthkit/hkhealthstore): quản lý HealthKit store, availability và authorization request.
- [Apple Developer — HKQuantitySample](https://developer.apple.com/documentation/healthkit/hkquantitysample): sample quantity theo khoảng thời gian, identity và metadata.
- [Apple Developer — HKSourceRevision](https://developer.apple.com/documentation/healthkit/hksourcerevision): thông tin nguồn ghi dữ liệu.
- [Apple Developer — HKStatisticsQuery](https://developer.apple.com/documentation/healthkit/hkstatisticsquery): statistics/aggregation, cần hiểu khác với đọc raw samples.
- [Apple Developer — HKAnchoredObjectQuery](https://developer.apple.com/documentation/healthkit/hkanchoredobjectquery): nhận thay đổi sample theo query/anchor khi tính năng yêu cầu.
- [Apple Developer — HealthKit Privacy](https://developer.apple.com/documentation/healthkit): xác nhận nguyên tắc read-permission privacy trước khi triển khai.

### 20.3. Thời gian, dữ liệu và bảo mật

- [Java Time API — Instant](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Instant.html): một điểm thời gian tuyệt đối để so các interval.
- [Java Time API — ZoneId](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/ZoneId.html): múi giờ và chuyển đổi ngày địa phương.
- [SQLite — UPSERT](https://www.sqlite.org/lang_upsert.html): xử lý identity và cập nhật có điều kiện, không thay thế kiểm tra version dữ liệu.
- [OWASP — Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/): lưu trữ dữ liệu, quyền và riêng tư trong ứng dụng mobile.
- [OWASP — Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/): cách tổ chức kiểm thử trên Android/iOS.

**Các API và permission rules có thể thay đổi theo Android, Health Connect SDK, iOS/HealthKit, bản phát hành và khả năng của thiết bị.** Khi áp dụng cho sản phẩm thật, kiểm tra tài liệu phiên bản đang dùng và thử trên môi trường có quyền, đồng hồ/điện thoại và mẫu dữ liệu phù hợp; ví dụ trong bài chỉ minh họa contract, không phải kết quả kiểm chứng hệ thống thật.

### 20.4. Quy tắc nhớ ngắn

1. **Định danh trước:** loại trùng theo `(source,sample_id)`, không khử bằng thời gian đơn thuần.
2. **Khoảng thời gian sau:** `[start,end)`; trùng khít khác liền kề khác chồng lấn một phần.
3. **Chọn nguồn sau khử trùng:** khi phone/watch cùng phủ trọn interval trong fixture, chọn watch; đơn nguồn vẫn giữ.
4. **Không bịa bước:** partial overlap không cho phép prorate steps khi chưa có quy tắc.
5. **SDK không bảo đảm provenance:** nguồn ghi vào Health Connect/HealthKit không tự chứng minh là watch/phone vật lý.
6. **Quyền không phải dữ liệu:** thiếu quyền hoặc query rỗng không chứng minh 0 bước.
7. **Import không làm tăng hoạt động:** re-import cùng identity/payload phải idempotent.
8. **Bản ghi thay đổi cần recompute:** versioned update/delete khác duplicate import.
9. **Bảo vệ quyền riêng tư:** không log/chia sẻ raw health history ngoài mục đích và quyền.
10. **Kết luận có trạng thái:** READY, PARTIAL_COVERAGE, SOURCE_UNKNOWN, NEEDS_POLICY và lỗi quyền phải được phân biệt.

### 20.5. Kết luận

**Đối chiếu bước chân giữa điện thoại và đồng hồ là bài toán về danh tính mẫu, khoảng thời gian, provenance và quyền đọc — không phải phép cộng tất cả số bước nhận được.** Với dữ liệu tổng hợp `doi-chieu-buoc-chan`, năm dòng nhập chỉ chứa **bốn mẫu duy nhất** vì watch/W1 lặp; tổng thô sau khử trùng là **3.380 bước**. Khi áp đúng quy tắc ưu tiên watch ở interval có đủ hai nguồn, còn interval đơn nguồn được giữ, kết quả là **960 + 700 + 820 = 2.480 bước**. Import lại nguyên bộ dữ liệu không làm thay đổi kết quả.

Trong ứng dụng Android/iOS thật, cần xác minh nguồn và metadata của Health Connect/HealthKit, quyền đọc, thời gian tuyệt đối, ranh giới ngày, dữ liệu bị sửa/xóa và điều kiện đồng bộ. **Hai khoảng chồng lấn một phần phải được đánh dấu cần quy tắc riêng, không tự chia bước**, còn **thiếu quyền không bao giờ được âm thầm diễn giải thành 0 bước**. Khi duy trì các bất biến này qua local storage, background jobs, account switching và test thiết bị thật, sản phẩm có thể hiển thị tổng bước chân **có nguồn gốc rõ, giải thích được và nhất quán khi nhập lại dữ liệu**, thay vì một con số có vẻ chính xác nhưng không đủ căn cứ.
