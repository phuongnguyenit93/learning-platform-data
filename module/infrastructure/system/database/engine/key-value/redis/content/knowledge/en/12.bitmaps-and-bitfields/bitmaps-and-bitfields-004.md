# BITOP và kết hợp nhiều bitmap trong Redis

Bitmap trong Redis là cách dùng các **bit của một giá trị String** để biểu diễn trạng thái nhị phân. Thay vì tạo một khóa riêng cho từng học viên và từng ngày, hệ thống có thể dùng bit tại một vị trí xác định để ghi nhận “đã hoạt động”, “đã hoàn thành bài” hoặc “đang thuộc nhóm được xét”. Khi cần kết hợp các tập trạng thái này, **`BITOP`** thực hiện những phép toán bit **AND, OR, XOR, NOT** trực tiếp trên Redis.

Ví dụ, hệ thống học trực tuyến muốn trả lời: “Bao nhiêu học viên vừa đăng nhập **và** hoàn thành bài học?”, “Có bao nhiêu học viên có **ít nhất một** trong hai hoạt động?”, hay “Ai chỉ xuất hiện trong **một** tập?”. Nếu các bitmap dùng cùng một cách ánh xạ học viên thành vị trí bit, những câu hỏi đó có thể được giải bằng `BITOP` rồi `BITCOUNT` mà không cần truyền toàn bộ danh sách học viên về Java.

Bài thuộc chương **Bitmap và Bitfield** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Trọng tâm là cách kết hợp nhiều bitmap, hiểu chiều dài kết quả, dữ liệu bị thiếu, TTL, hiệu năng, Redis Cluster và lựa chọn kiến trúc phù hợp. Các phép tính ở đây tạo dữ liệu trên những khóa String; chúng **không** tự giải quyết vấn đề ánh xạ ID, tính nhất quán giữa Redis và database, persistence, replication hoặc cache invalidation.

## 1. Ôn tập: Redis bitmap là String được nhìn theo bit

Redis không có kiểu `bitmap` độc lập. Bitmap được lưu bên trong **String**, và các lệnh như `SETBIT`, `GETBIT`, `BITCOUNT`, `BITFIELD`, `BITOP` thao tác với những byte của String đó. Vì vậy:

```redis
SETBIT lab:bitmap:intro 0 1
SETBIT lab:bitmap:intro 3 1
TYPE lab:bitmap:intro
STRLEN lab:bitmap:intro
BITCOUNT lab:bitmap:intro
GETBIT lab:bitmap:intro 0
GETBIT lab:bitmap:intro 3
```

Kết quả dự kiến:

- `TYPE` trả `string`, không phải `bitmap`.
- `STRLEN` trả **1 byte** vì bit cao nhất đã dùng là offset 3, nằm trong byte đầu.
- `BITCOUNT` trả **2** vì có đúng hai bit bằng 1.
- `GETBIT ... 0` và `GETBIT ... 3` đều trả `1`.

### Bit offset không phải byte offset

Redis đánh số bit từ **0**. Trong mỗi byte, bit ở vị trí **cao nhất** (most significant bit) được đánh số trước:

```text
Offset bit:     0 1 2 3 4 5 6 7 | 8 9 10 11 12 13 14 15
Byte index:     0 0 0 0 0 0 0 0 | 1 1  1  1  1  1  1  1

SETBIT key 0 1 -> byte đầu có dạng 10000000 (0x80)
SETBIT key 7 1 -> byte đầu có dạng 00000001 (0x01)
SETBIT key 8 1 -> byte thứ hai có dạng 10000000
```

Một byte chứa 8 bit; khoảng 8 vị trí là offset `0..7`, tiếp theo `8..15`. Nếu ghi `SETBIT key 1000000 1`, Redis phải tạo giá trị String đủ dài để chứa offset đó, kể cả phần lớn các bit ở giữa bằng 0. **ID học viên rất lớn nhưng thưa thớt có thể làm bộ nhớ tăng bất thường**; không nên dùng trực tiếp ID database làm offset nếu chưa đánh giá độ phân bố.

Với tất cả các bitmap cần kết hợp, **cùng một offset phải mang cùng ý nghĩa**. Nếu offset 7 trong bitmap hoạt động đại diện học viên 42 nhưng trong bitmap hoàn thành lại đại diện học viên 99, kết quả `AND` hay `OR` vẫn hợp lệ ở mức byte nhưng **sai ở mức nghiệp vụ**.

## 2. BITOP làm gì và trả về gì?

Cú pháp:

```text
BITOP AND destkey srckey [srckey ...]
BITOP OR  destkey srckey [srckey ...]
BITOP XOR destkey srckey [srckey ...]
BITOP NOT destkey srckey
```

| Phép toán | Quy tắc cho từng vị trí bit | Ví dụ nhu cầu |
| --- | --- | --- |
| **AND** | Kết quả là 1 **chỉ khi mọi nguồn** có bit 1 | Học viên vừa online **và** hoàn thành |
| **OR** | Kết quả là 1 khi **ít nhất một nguồn** có bit 1 | Có hoạt động online **hoặc** hoàn thành |
| **XOR** | Kết quả là 1 khi số nguồn có bit 1 là **lẻ** | Với hai tập: chỉ thuộc đúng một tập |
| **NOT** | Đảo mọi bit 0 ↔ 1 của **một nguồn duy nhất** | Tạo mặt nạ bù trong phạm vi các byte nguồn |

**`BITOP` không trả về số bit bằng 1.** Nó ghi kết quả vào `destkey` và trả về **số byte của String kết quả**. Muốn đếm thành viên thỏa điều kiện, gọi `BITCOUNT destkey`; muốn xem một offset cụ thể, gọi `GETBIT destkey offset`.

Các đặc tính khác:

1. Nguồn và đích đều là **Redis String**. Nếu một khóa nguồn có kiểu Hash, Set, List hoặc Sorted Set, lệnh có thể trả `WRONGTYPE`.
2. `AND`, `OR`, `XOR` nhận một hoặc nhiều khóa nguồn; `NOT` yêu cầu **đúng một** nguồn vì là phép phủ định đơn ngôi.
3. `BITOP` **ghi đè** giá trị cũ của đích. Không nên chọn đích là khóa nguồn quan trọng hoặc một khóa đang chứa dữ liệu khác mà chưa có kế hoạch thay thế.
4. Khi nguồn có chiều dài khác nhau, Redis tính kết quả trên chiều dài **nguồn dài nhất** với các bit thiếu của nguồn ngắn hơn được coi là **0**. Với `NOT`, kết quả dài đúng bằng chiều dài của nguồn duy nhất.
5. Nguồn **không tồn tại** được coi như có những bit 0 trong phép tính. Khi sử dụng nhiều nguồn, cần phân biệt “không có dữ liệu vì chưa khởi tạo” với “mọi bit thật sự bằng 0” ở tầng nghiệp vụ.

Trong Redis Cluster, các khóa nguồn và đích của một `BITOP` nhiều khóa phải được định tuyến sao cho thỏa quy tắc **cùng hash slot**. Phần 10 trình bày cách chọn hash tag và đánh đổi khi phân vùng.

## 3. Ví dụ chính: hai bitmap có chung bảng ánh xạ

Một hệ thống lớp học có thể giữ bảng ánh xạ ổn định từ chỉ số bit sang ID học viên:

| Bit offset | ID học viên minh họa |
| ---: | --- |
| 0 | `student:7` |
| 2 | `student:8` |
| 4 | `student:12` |
| 5 | `student:15` |
| 6 | `student:20` |

Các offset khác trong byte đầu hiện **chưa có người học tương ứng**. Cần quản lý bảng ánh xạ này ở nơi có độ bền phù hợp; Redis không tự tạo hay bảo vệ quan hệ “offset ↔ ID”.

Ta đặt:

- Bitmap **A = active**: các offset `0, 2, 4, 6` bằng 1.
- Bitmap **B = completed**: các offset `2, 4, 5` bằng 1.

Tạo hai String bitmap từ Redis CLI trên môi trường thực hành riêng:

```redis
DEL lab:bitmap:active lab:bitmap:completed
SETBIT lab:bitmap:active 0 1
SETBIT lab:bitmap:active 2 1
SETBIT lab:bitmap:active 4 1
SETBIT lab:bitmap:active 6 1

SETBIT lab:bitmap:completed 2 1
SETBIT lab:bitmap:completed 4 1
SETBIT lab:bitmap:completed 5 1

BITCOUNT lab:bitmap:active
BITCOUNT lab:bitmap:completed
STRLEN lab:bitmap:active
STRLEN lab:bitmap:completed
```

`BITCOUNT` lần lượt trả **4** và **3**; mỗi String dài **1 byte**. Các byte là:

```text
Offset             0 1 2 3 4 5 6 7
Active      (A)    1 0 1 0 1 0 1 0  = 10101010 = 0xAA = 170
Completed   (B)    0 0 1 0 1 1 0 0  = 00101100 = 0x2C =  44
```

Có thể quan sát số nguyên của một byte đầu bằng lệnh Bitfield:

```redis
BITFIELD lab:bitmap:active GET u8 0
BITFIELD lab:bitmap:completed GET u8 0
```

`BITFIELD ... GET u8 0` giải nghĩa 8 bit tại offset 0 dưới dạng số nguyên không dấu; kết quả là **170** và **44**. Khi `GET` trả dữ liệu nhị phân, đừng dùng khả năng hiển thị ký tự của terminal để suy đoán byte.

## 4. BITOP AND — giao của các tập trạng thái

Nếu API cần biết những người **vừa active vừa completed**:

```redis
BITOP AND lab:bitmap:both lab:bitmap:active lab:bitmap:completed
BITCOUNT lab:bitmap:both
GETBIT lab:bitmap:both 2
GETBIT lab:bitmap:both 5
BITFIELD lab:bitmap:both GET u8 0
```

Kết quả:

```text
A             10101010
B             00101100
A AND B       00101000 = 0x28 = 40
Offset = 1:         2, 4
```

`BITOP` trả **1** vì chuỗi kết quả dài 1 byte; `BITCOUNT` trả **2** vì chỉ offset **2 và 4** cùng bằng 1 ở cả hai nguồn. `GETBIT ... 2` trả 1, còn `GETBIT ... 5` trả 0. `BITFIELD` trả số nguyên **40**.

Phép AND đặc biệt hữu ích khi có **nhiều** nhóm điều kiện cùng ánh xạ offset, ví dụ người học vừa mở bài, đã đạt bài quiz và có quyền truy cập:

```text
BITOP AND result key:opened key:passed key:authorized
```

Đây là ví dụ cú pháp, không phải một thiết kế phân quyền đã hoàn chỉnh: thông tin phân quyền quan trọng cần được cập nhật nhất quán và có nguồn dữ liệu có thẩm quyền. **Một bitmap cache lỗi thời không tự trở thành bằng chứng cấp quyền an toàn.**

## 5. BITOP OR — hợp của các tập

Để tìm những người đã thực hiện **ít nhất một** trong hai hành động:

```redis
BITOP OR lab:bitmap:either lab:bitmap:active lab:bitmap:completed
BITCOUNT lab:bitmap:either
BITFIELD lab:bitmap:either GET u8 0
GETBIT lab:bitmap:either 5
```

```text
A             10101010
B             00101100
A OR B        10101110 = 0xAE = 174
Offset = 1:   0, 2, 4, 5, 6
```

Kết quả `BITOP` dài **1 byte**, `BITCOUNT` bằng **5** và `BITFIELD ... GET u8 0` bằng **174**. Đây là công thức tập hợp:

\[
|A \cup B| = |A| + |B| - |A \cap B| = 4 + 3 - 2 = 5
\]

Một ứng dụng có thể dùng OR để hợp nhất bitmap hoạt động của nhiều ngày, nhưng cần xác định rõ thời gian, tenant, lớp học và phiên bản bảng ánh xạ. Nếu các bitmap không cùng bộ ID, kết quả hợp nhất sẽ sai dù số học bit vẫn chạy.

## 6. BITOP XOR — các vị trí khác nhau

Với **hai** bitmap, XOR biểu diễn phần tử có trong **đúng một** tập:

```redis
BITOP XOR lab:bitmap:only-one lab:bitmap:active lab:bitmap:completed
BITCOUNT lab:bitmap:only-one
BITFIELD lab:bitmap:only-one GET u8 0
```

```text
A             10101010
B             00101100
A XOR B       10000110 = 0x86 = 134
Offset = 1:   0, 5, 6
```

`BITCOUNT` trả **3**. Các offset 2, 4 xuất hiện trong cả A và B nên bị loại khỏi XOR.

**Chú ý khi có ba bitmap trở lên:** XOR không còn nghĩa là “thuộc đúng một tập”. Với ba nguồn, một offset bằng 1 trong **cả ba** tập vẫn cho kết quả 1 (ba là số lẻ). Với nhiều nguồn, XOR phù hợp khi cần kiểm tra **tính chẵn lẻ (parity)**, không phải phép “chọn những người chỉ có một loại hoạt động” theo nghĩa tổng quát.

Muốn kiểm tra “chính xác một trong ba điều kiện”, bạn phải xây logic phù hợp, ví dụ kết hợp những phép giao/phủ định có giới hạn hoặc xử lý đếm điều kiện theo từng offset. Không thể suy trực tiếp từ một kết quả XOR nhiều nguồn.

## 7. BITOP NOT — đảo bit và bẫy phần không sử dụng

`NOT` là phép đảo từng bit **trong số byte thực sự đang có** của một nguồn. Nó **không** biết bitmap có bao nhiêu ID hợp lệ.

```redis
BITOP NOT lab:bitmap:not-active lab:bitmap:active
BITCOUNT lab:bitmap:not-active
BITFIELD lab:bitmap:not-active GET u8 0
```

```text
A             10101010
NOT A         01010101 = 0x55 = 85
Offset = 1:   1, 3, 5, 7
```

Kết quả dài 1 byte, `BITCOUNT` = **4**. Nhưng trong bảng ánh xạ của phần 3, offset 1, 3 và 7 **chưa chắc đại diện cho học viên nào**. Nếu đọc “NOT active” là “bốn học viên vắng mặt”, bạn đã đếm cả những offset **không thuộc tập học viên hợp lệ**.

### Muốn đếm người không active, cần mặt nạ universe

Đặt **U** là bitmap các offset có người học hợp lệ trong phạm vi đang xét. Muốn tính người hợp lệ nhưng không active:

\[
U \setminus A = U \land \neg A
\]

Nếu bitmap U và A cùng chiều dài, có thể dùng `NOT` trên A rồi `AND` với U. Tuy nhiên, nếu chiều dài khác nhau, cách này dễ gây lỗi padding. Một cách khác dựa trên giao và XOR, không phụ thuộc việc đảo những byte chưa tồn tại:

\[
U \setminus A = U \oplus (U \land A)
\]

```redis
BITOP AND lab:bitmap:intersect lab:bitmap:universe lab:bitmap:active
BITOP XOR lab:bitmap:universe-not-active lab:bitmap:universe lab:bitmap:intersect
BITCOUNT lab:bitmap:universe-not-active
```

Hai lệnh trên minh họa **công thức**; phải tạo `lab:bitmap:universe` với đúng các offset hợp lệ trước khi chạy để có kết quả nghiệp vụ. Nếu nguồn không tồn tại, Redis coi như toàn bit 0, và kết quả có thể không như mong đợi. Hai lệnh là hai thao tác riêng, nên nếu nguồn thay đổi giữa chúng, kết quả cũng có thể không nhất quán; phần 10 giải thích cách xử lý.

Không nhầm `NOT` với thao tác “đảo toàn bộ một bitmap 2³² bit”. Nó chỉ đảo bit trong **chuỗi byte nguồn hiện có**, không tự mở rộng tới mọi offset có thể tồn tại.

## 8. Độ dài khác nhau, khóa thiếu và phép hiệu tập hợp

### 8.1. BITOP xử lý nguồn có chiều dài khác nhau thế nào?

Giả sử:

```redis
DEL lab:bitmap:long lab:bitmap:short
SETBIT lab:bitmap:long 0 1
SETBIT lab:bitmap:long 15 1
SETBIT lab:bitmap:short 0 1
STRLEN lab:bitmap:long
STRLEN lab:bitmap:short
```

`long` có **2 byte** (vị trí 0 và 15 bằng 1), còn `short` có **1 byte** (chỉ vị trí 0 bằng 1).

```redis
BITOP AND lab:bitmap:long-and-short lab:bitmap:long lab:bitmap:short
STRLEN lab:bitmap:long-and-short
BITCOUNT lab:bitmap:long-and-short
GETBIT lab:bitmap:long-and-short 0
GETBIT lab:bitmap:long-and-short 15
```

`BITOP` trả **2** (số byte kết quả), `STRLEN` trả **2**, `BITCOUNT` trả **1**, bit 0 bằng 1 và bit 15 bằng 0. Với `AND`, byte thứ hai bị coi là 0 từ `short` nên bit 15 không còn.

Lệnh `OR` trên hai nguồn trên sẽ giữ các bit 0 và 15 (count 2), còn `XOR` chỉ còn bit 15 (count 1). **Độ dài kết quả không phản ánh số bit 1**; ngay cả một chuỗi kết quả toàn byte 0 cũng có thể chiếm nhiều byte.

### 8.2. Nguồn không tồn tại

Nếu một khóa nguồn không tồn tại, Redis xử lý các bit của nó như 0:

```redis
DEL lab:bitmap:missing
BITOP AND lab:bitmap:and-missing lab:bitmap:active lab:bitmap:missing
BITCOUNT lab:bitmap:and-missing
BITOP OR lab:bitmap:or-missing lab:bitmap:active lab:bitmap:missing
BITCOUNT lab:bitmap:or-missing
```

`AND` có `BITCOUNT` = **0**, còn `OR` giữ bốn bit của `active`, có `BITCOUNT` = **4**. Điều này hữu ích khi một bitmap ngày chưa được tạo, nhưng cũng có thể **che giấu lỗi cập nhật dữ liệu** nếu hệ thống coi “không có key” là “không ai hoạt động”.

### 8.3. Lấy hiệu A trừ B, tránh bẫy độ dài NOT

Để lấy những người **active nhưng chưa completed**, ta muốn:

\[
A \setminus B = A \land \neg B
\]

Tuy nhiên `NOT B` chỉ đảo **những byte đang có của B**. Nếu A dài 2 byte còn B dài 1 byte, `NOT B` vẫn chỉ dài 1 byte. `AND A (NOT B)` sẽ xem phần byte còn thiếu ở toán hạng thứ hai là 0, vô tình loại những người của A nằm ngoài chiều dài B.

Công thức an toàn hơn khi hai bitmap có thể dài khác nhau:

\[
A \setminus B = A \oplus (A \land B)
\]

```redis
BITOP AND lab:bitmap:common lab:bitmap:active lab:bitmap:completed
BITOP XOR lab:bitmap:active-only lab:bitmap:active lab:bitmap:common
BITCOUNT lab:bitmap:active-only
GETBIT lab:bitmap:active-only 0
GETBIT lab:bitmap:active-only 6
```

Trong dữ liệu phần 3, kết quả là hai offset **0 và 6**; `BITCOUNT` trả **2**. Phép XOR thứ hai không đổi những bit của A không có trong B, đồng thời loại bit chung. Nếu bạn cần một ảnh chụp nhất quán trong khi nguồn có thể bị ghi đồng thời, phải phối hợp hai phép tính như một giao dịch/script phù hợp; đừng cho rằng **hai** lệnh `BITOP` riêng đã tạo thành một phép toán nguyên tử ở cấp quy trình.

## 9. Phạm vi khóa, TTL và dữ liệu đích

### 9.1. BITOP tạo hoặc ghi đè khóa đích

`BITOP` không chỉ “trả một bitmap tạm thời”. Nó **ghi kết quả vào key đích**, là String có thể được đọc bằng `GETBIT`, `BITCOUNT`, `STRLEN` hoặc kết hợp thêm với một `BITOP` khác:

```redis
BITOP AND lab:bitmap:report:both lab:bitmap:active lab:bitmap:completed
TYPE lab:bitmap:report:both
STRLEN lab:bitmap:report:both
BITCOUNT lab:bitmap:report:both
```

Nếu key đích đã có dữ liệu, lệnh thay thế giá trị của đích. Dữ liệu cũ **không được nối thêm**; `BITOP` không tạo quan hệ động giữa nguồn và đích. Khi nguồn được cập nhật sau đó, đích **không tự cập nhật**. Ứng dụng phải tính lại bitmap kết quả khi cần dữ liệu mới.

### 9.2. TTL của nguồn và đích

`BITOP` đọc dữ liệu nguồn tại thời điểm lệnh thực thi; nó **không gia hạn TTL** của nguồn. Khóa đích được ghi đè giống một kết quả mới: **không trông chờ TTL cũ của đích được giữ lại**. Nếu cần kết quả chỉ sống trong một khoảng thời gian, hãy chủ động đặt TTL sau khi tính:

```redis
BITOP OR lab:bitmap:report:any lab:bitmap:active lab:bitmap:completed
EXPIRE lab:bitmap:report:any 300
TTL lab:bitmap:report:any
```

Ví dụ này đặt TTL 300 giây cho **bản kết quả**, không thay TTL của hai bitmap nguồn. `BITCOUNT` chỉ đọc kết quả và không gia hạn TTL. Nếu tính lại `BITOP` lên cùng key đích, hãy đặt hạn mới theo chính sách ứng dụng, kể cả trong trường hợp lệnh đang chạy trên cùng một key đã có TTL.

**Cẩn thận với cửa sổ thời gian giữa `BITOP` và `EXPIRE`**: đây là hai lệnh riêng. Nếu client lỗi sau lệnh đầu, key kết quả có thể tồn tại không có hạn. Nếu đó là ràng buộc vận hành quan trọng, cân nhắc giao dịch Redis `MULTI`/`EXEC` hoặc script để gộp các thao tác trên **các key hợp lệ cùng slot** ở Redis Cluster; việc này không thay thế yêu cầu xử lý lỗi và khôi phục.

### 9.3. Không lấy key kết quả đặt trùng nguồn nếu muốn giữ nguồn

`BITOP` có thể dùng key đích trùng tên một nguồn trong những tình huống Redis cho phép, nhưng sau phép toán giá trị nguồn đó đã trở thành **kết quả**. Để dễ kiểm chứng và tránh mất bitmap gốc, nên đặt các key kết quả theo namespace riêng, ví dụ `lab:bitmap:report:*` hoặc `lab:bitmap:tmp:*`, và dọn chúng sau khi dùng.

## 10. Tính nguyên tử, nhiều nguồn và Redis Cluster

### 10.1. Một BITOP là một lệnh nguyên tử

Trên một Redis primary, lệnh:

```redis
BITOP AND lab:bitmap:both lab:bitmap:active lab:bitmap:completed
```

được xử lý như **một lệnh Redis**, không bị các lệnh client khác xen vào giữa trong lúc Redis thực hiện phép toán. Nhưng nếu ứng dụng ghi vào hai bitmap nguồn bằng hai lệnh riêng, có thể xuất hiện khoảng thời gian A đã cập nhật mà B chưa cập nhật. Một lần `BITOP` chạy ở thời điểm đó phản ánh **trạng thái các khóa nguồn đang có**, không tự bảo đảm một transaction nghiệp vụ đã hoàn tất ở cả hai phía.

```mermaid
sequenceDiagram
    participant J as Java service
    participant R as Redis
    J->>R: SETBIT active offset 1
    Note over J,R: completed chưa kịp được cập nhật
    J->>R: BITOP AND result active completed
    R-->>J: Số byte được ghi
    J->>R: SETBIT completed offset 1
    Note over J,R: result cũ không tự thay đổi
```

Nếu cần snapshot nhất quán của **nhiều lần ghi** thuộc một nghiệp vụ, phải thiết kế cách công bố kết quả sau commit, version dữ liệu, giao dịch hoặc script tùy mục đích. `MULTI`/`EXEC` không tạo giao dịch phân tán với PostgreSQL và không tự rollback những lệnh đã chạy thành công khi một lệnh khác lỗi lúc thực thi.

### 10.2. Cluster yêu cầu các key cùng hash slot

Redis Cluster phân phối key theo các **hash slot**. `BITOP` vừa đọc nhiều source vừa ghi một destination, nên tất cả key của lệnh phải được định tuyến vào **cùng slot**. Với các key đặt tên tùy ý, một cluster có thể trả lỗi `CROSSSLOT Keys in request don't hash to the same slot`.

Một cách gom các bitmap liên quan là dùng chung **hash tag**:

```text
edu:v1:bitmap:{course42:20261129}:active
edu:v1:bitmap:{course42:20261129}:completed
edu:v1:bitmap:{course42:20261129}:both
```

Vì phần nằm trong `{...}` giống nhau, ba key ở cùng hash slot. Lệnh ví dụ:

```redis
BITOP AND edu:v1:bitmap:{course42:20261129}:both edu:v1:bitmap:{course42:20261129}:active edu:v1:bitmap:{course42:20261129}:completed
```

Nếu muốn kết hợp bitmap **nhiều ngày**, các key có tag theo từng ngày sẽ nằm ở slot khác nhau; cần cân nhắc thiết kế tag cho nhóm phép toán hoặc thực hiện tổng hợp ở tầng ứng dụng. **Không gom toàn bộ dữ liệu của tất cả tenant/ngày vào một tag duy nhất**: một slot nóng khiến Redis Cluster không phân phối tải đều.

## 11. Độ phức tạp, bộ nhớ và khả năng mở rộng

`BITOP` là phép toán trên dữ liệu dạng byte, không phải chỉ số phần tử của Set. Thời gian xử lý phụ thuộc kích thước byte của bitmap lớn nhất và số lượng nguồn cần kết hợp; Redis thường mô tả nó là **O(N)** theo chiều dài nguồn lớn nhất trong một phép toán với số lượng nguồn cố định. Trong thực tế, càng nhiều nguồn, càng nhiều byte phải đọc và xử lý.

| Vấn đề | Tác động | Cách giảm rủi ro |
| --- | --- | --- |
| Offset học viên rất lớn, thưa | String phải mở rộng để chứa offset, lấp nhiều bit 0 | Dùng ID nội bộ dày đặc/bảng ánh xạ ổn định, giới hạn offset |
| Một nguồn dài bất thường | Đích kết quả có thể dài theo nguồn lớn nhất, cả khi số bit 1 ít | Quan sát `STRLEN` và kiểm tra giới hạn dữ liệu đầu vào |
| Nhiều nguồn hoặc bitmap rất lớn | Lệnh `BITOP` có thể chiếm thời gian xử lý và làm tăng độ trễ các request khác | Chia nhóm dữ liệu, tính theo lô, chạy benchmark với tải thực |
| Tạo nhiều key kết quả không TTL | RAM tăng do các báo cáo trung gian không được dọn | Chính sách đặt tên, TTL, `UNLINK` đúng key kết quả |
| Đọc lại danh sách từng offset bằng GETBIT | Nhiều network round trip | Dùng `BITCOUNT` cho đếm; tính toán tổng hợp/batch ở tầng phù hợp |
| Một bitmap được truy cập quá thường xuyên | Hot key trên một primary/slot | Chia dữ liệu theo ngày/nhóm/tenant với trade-off tổng hợp |

Redis String có thể đạt tới **512 MiB** ở nhiều cấu hình phổ biến; bitmap thường có giới hạn offset tương ứng với không gian bit của String. Đừng xem mức tối đa lý thuyết là kích thước mục tiêu: một vài bitmap lớn kèm các key kết quả có thể tăng đáng kể RAM, chi phí AOF/RDB, replication, mạng và thời gian failover.

Một vài lệnh chẩn đoán cho bitmap lab:

```redis
TYPE lab:bitmap:active
STRLEN lab:bitmap:active
BITCOUNT lab:bitmap:active
MEMORY USAGE lab:bitmap:active
INFO memory
INFO stats
```

`BITCOUNT` trên toàn bitmap có chi phí quét theo chiều dài dữ liệu, nên không liên tục gọi nó với key rất lớn nếu không có chỉ tiêu đo và phương án cache kết quả. `MEMORY USAGE` ước lượng bộ nhớ của một key; nó không phản ánh đầy đủ toàn bộ chi phí bộ nhớ hệ thống. Đo thêm p95/p99 và số byte truyền từ Redis tới Java ở tầng client.

## 12. Chọn Bitmap/BITOP hay Set, Sorted Set và database?

Bitmap đặc biệt hợp lý khi phần tử có thể ánh xạ sang **offset nguyên, ổn định và tương đối dày đặc**, còn nhu cầu chủ yếu là trạng thái có/không và phép hợp/giao/XOR.

| Nhu cầu | Công cụ gợi ý | Lý do |
| --- | --- | --- |
| Đếm những người thỏa đồng thời hai điều kiện | Bitmap + `BITOP AND` + `BITCOUNT` | Phép toán bit gọn khi ID ánh xạ hợp lệ |
| Đếm người thuộc ít nhất một trong nhiều nhóm | Bitmap + `BITOP OR` | Không cần trả toàn bộ ID về ứng dụng |
| Kiểm tra một ID là thành viên nhóm | `GETBIT` nếu có offset, hoặc `SISMEMBER` nếu có ID String | Cân nhắc chi phí quản lý ánh xạ offset |
| Danh sách ID không liên tục, có thêm/xóa tùy ý | Redis Set | Không đòi ánh xạ offset nhỏ và liên tiếp |
| Xếp hạng theo điểm hoặc timestamp | Redis Sorted Set | Có score và truy vấn theo rank/score |
| Lưu nhật ký sự kiện có ID và consumer | Redis Streams | Có cấu trúc bản ghi và cách đọc sự kiện |
| Báo cáo phức tạp, nhiều điều kiện join, cần giao dịch nguồn | Database/search engine phù hợp | Có truy vấn và ràng buộc ngoài bitmap |

**BITOP không phải công cụ tạo danh sách ID tự động.** Muốn giải mã từng bit 1 thành học viên, phải duyệt các offset có bit 1 và dùng bảng ánh xạ để tìm lại ID. Nếu số lượng phần tử nhỏ hoặc cần trả danh sách ID thường xuyên, Set có thể đơn giản hơn nhiều.

Nếu bitmap chỉ là **chỉ mục đọc nhanh** của dữ liệu đăng ký/điểm danh đang lưu trong database, hãy xác định cách rebuild khi Redis mất dữ liệu, hết hạn hoặc failover. Một kết quả bitmap có thể đúng ở mức bit nhưng vẫn **cũ so với nghiệp vụ**.

## 13. Ví dụ tích hợp trong ứng dụng Java

Giả sử API cần tính số người vừa active vừa completed trong một ngày. Quy trình ở tầng Java:

```text
1. Xác định course/day/tenant.
2. Dùng cùng bảng ánh xạ stable studentId -> bitOffset.
3. Đọc/ghi hai bitmap theo đúng các offset.
4. Gọi BITOP AND để tạo key kết quả ở cùng slot (nếu dùng Redis Cluster).
5. Gọi BITCOUNT trên key kết quả để lấy số lượng.
6. Gắn TTL cho key kết quả hoặc xóa key tạm khi hoàn tất.
7. Ghi nhận metric và xử lý lỗi Redis.
```

Mã **giả lập** cho tầng Java (tên API khác nhau giữa Jedis, Lettuce và Spring Data Redis):

```java
// Pseudocode: ánh xạ tên hàm theo client Java đang dùng.
String active = "edu:bitmap:{course42:day29}:active";
String completed = "edu:bitmap:{course42:day29}:completed";
String both = "edu:bitmap:{course42:day29}:both";

long studentOffset = offsetRegistry.lookup(7L); // ánh xạ ổn định, có kiểm tra giới hạn
redis.setbit(active, studentOffset, true);

long outputBytes = redis.bitop(AND, both, active, completed);
long count = redis.bitcount(both);
redis.expire(both, 300);

// outputBytes là số byte; count mới là số bit bằng 1.
```

**Không sao chép mã giả lập này như một chương trình Java có thể biên dịch ngay.** Jedis/Lettuce/Spring Data Redis có tên class, enum, kiểu offset, khả năng pipeline và phương thức `BITOP` khác nhau theo phiên bản; hãy dùng tài liệu đúng phiên bản client đang triển khai. Quan trọng hơn, ánh xạ `studentOffset` phải ổn định trên các instance Java và trên **mọi bitmap được ghép**. Đừng dùng `hashCode()` của String hay vị trí trong một danh sách thay đổi thứ tự làm offset nghiệp vụ.

Các tác vụ ghi `SETBIT`, tính `BITOP` và đặt TTL là những bước riêng; timeout có thể xảy ra sau khi một bước đã chạy. Nếu có retry, cần xác định trạng thái trung gian có thể tồn tại, giới hạn key tạm, và cách tái tính báo cáo mà không làm sai lệch dữ liệu nguồn. `BITOP` có thể tái tính từ nguồn nhưng báo cáo không tự có snapshot khi các nguồn tiếp tục thay đổi.

## 14. Bài lab tự kiểm tra

Chỉ chạy trên **Redis thực hành riêng**. Ví dụ khởi tạo một container Redis bằng Docker (không mở cổng ra host):

```bash
docker pull redis:7.4
docker run --name redis-bitop-lab --rm -d redis:7.4
docker exec redis-bitop-lab redis-cli PING
docker exec -it redis-bitop-lab redis-cli
```

Các khối `redis` dưới đây được nhập trong phiên `redis-cli` tương tác. Redis 7.4 hỗ trợ `BITOP` và các lệnh cơ bản trong bài. Nếu đã có container tên này, cần xác nhận đó là lab của mình trước khi dừng hoặc xóa. Không chạy trên Redis đang phục vụ sản xuất.

### Bài A — Tạo hai nguồn và đo bằng byte

```redis
DEL lab:bitmap:exercise:a lab:bitmap:exercise:b
SETBIT lab:bitmap:exercise:a 0 1
SETBIT lab:bitmap:exercise:a 2 1
SETBIT lab:bitmap:exercise:a 4 1
SETBIT lab:bitmap:exercise:a 6 1
SETBIT lab:bitmap:exercise:b 2 1
SETBIT lab:bitmap:exercise:b 4 1
SETBIT lab:bitmap:exercise:b 5 1
BITFIELD lab:bitmap:exercise:a GET u8 0
BITFIELD lab:bitmap:exercise:b GET u8 0
```

Dự kiến hai số nguyên lần lượt **170** và **44**.

### Bài B — Tính giao, hợp, XOR và NOT

```redis
BITOP AND lab:bitmap:exercise:and lab:bitmap:exercise:a lab:bitmap:exercise:b
BITOP OR  lab:bitmap:exercise:or  lab:bitmap:exercise:a lab:bitmap:exercise:b
BITOP XOR lab:bitmap:exercise:xor lab:bitmap:exercise:a lab:bitmap:exercise:b
BITOP NOT lab:bitmap:exercise:not lab:bitmap:exercise:a
BITCOUNT lab:bitmap:exercise:and
BITCOUNT lab:bitmap:exercise:or
BITCOUNT lab:bitmap:exercise:xor
BITCOUNT lab:bitmap:exercise:not
```

Mỗi `BITOP` trả **1 byte**. Bốn lệnh `BITCOUNT` trả lần lượt **2, 5, 3, 4**. Giải thích tại sao bốn kết quả BITCOUNT khác nhau nhưng độ dài byte kết quả bằng nhau.

### Bài C — So sánh nguồn ngắn và nguồn dài

```redis
DEL lab:bitmap:exercise:long lab:bitmap:exercise:short
SETBIT lab:bitmap:exercise:long 0 1
SETBIT lab:bitmap:exercise:long 15 1
SETBIT lab:bitmap:exercise:short 0 1
BITOP AND lab:bitmap:exercise:mixed lab:bitmap:exercise:long lab:bitmap:exercise:short
STRLEN lab:bitmap:exercise:mixed
BITCOUNT lab:bitmap:exercise:mixed
GETBIT lab:bitmap:exercise:mixed 15
```

`STRLEN` bằng **2** (dựa vào nguồn dài), `BITCOUNT` bằng **1**, bit 15 bằng **0** vì nguồn ngắn không có byte thứ hai. Thử `BITOP OR` và `BITOP XOR` với hai nguồn đó để kiểm tra suy luận trước khi đọc kết quả.

### Bài D — Tái tính báo cáo khi nguồn đổi

```redis
BITOP AND lab:bitmap:exercise:snapshot lab:bitmap:exercise:a lab:bitmap:exercise:b
BITCOUNT lab:bitmap:exercise:snapshot
SETBIT lab:bitmap:exercise:a 5 1
BITCOUNT lab:bitmap:exercise:snapshot
BITOP AND lab:bitmap:exercise:snapshot lab:bitmap:exercise:a lab:bitmap:exercise:b
BITCOUNT lab:bitmap:exercise:snapshot
```

Kỳ vọng: `BITCOUNT` của snapshot ban đầu là **2**; ngay sau khi A đổi, snapshot **vẫn bằng 2**; sau khi `BITOP` tính lại, snapshot thành **3** (offset 2, 4, 5). Điều này chứng minh kết quả `BITOP` là **giá trị đã được ghi**, không phải quan hệ động tự đồng bộ.

### Dọn đúng dữ liệu đã tạo

```redis
UNLINK lab:bitmap:intro lab:bitmap:active lab:bitmap:completed lab:bitmap:both lab:bitmap:either lab:bitmap:only-one lab:bitmap:not-active lab:bitmap:universe lab:bitmap:intersect lab:bitmap:universe-not-active lab:bitmap:long lab:bitmap:short lab:bitmap:long-and-short lab:bitmap:missing lab:bitmap:and-missing lab:bitmap:or-missing lab:bitmap:common lab:bitmap:active-only lab:bitmap:report:both lab:bitmap:report:any lab:bitmap:exercise:a lab:bitmap:exercise:b lab:bitmap:exercise:and lab:bitmap:exercise:or lab:bitmap:exercise:xor lab:bitmap:exercise:not lab:bitmap:exercise:long lab:bitmap:exercise:short lab:bitmap:exercise:mixed lab:bitmap:exercise:snapshot
```

`UNLINK` chỉ gỡ những khóa được chỉ định; số trả về có thể thấp hơn số tên trong danh sách vì nhiều khóa chỉ được dùng làm ví dụ hoặc đã không tồn tại. Không dùng `FLUSHDB`/`FLUSHALL` với Redis dùng chung. Gõ `exit` để rời CLI rồi dùng `docker stop redis-bitop-lab` từ terminal host nếu bạn đã tạo container lab.

## 15. Lỗi thường gặp và câu hỏi tự kiểm tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm chứng |
| --- | --- | --- |
| `BITOP AND` trả 1 nhưng `BITCOUNT` trả 2 | Nhầm byte được ghi với số bit bằng 1 | `STRLEN`, `BITCOUNT` và bảng bit |
| `AND` cho quá ít người | Một nguồn chưa được tạo, TTL hết hoặc ánh xạ offset khác nhau | `EXISTS`, `STRLEN`, `TTL` và bảng ánh xạ |
| `NOT` đếm cả ID “không tồn tại” | Đảo bit 0 ở những offset chưa gán | Tạo mặt nạ universe hoặc dùng phép hiệu có kiểm soát |
| `AND NOT` trên nguồn khác chiều dài cho sai kết quả | `NOT` chỉ tạo số byte bằng nguồn bị đảo, thiếu byte cao hơn | Dùng `A XOR (A AND B)` hoặc padding/masking hợp lệ |
| `BITOP` trả `CROSSSLOT` | Nguồn và đích nằm ở các slot khác nhau | Dùng hash tag hợp lý cho nhóm key cần tính |
| `WRONGTYPE` | Nguồn hoặc đích không đúng kiểu mong đợi | Kiểm tra `TYPE` và quy ước tên key |
| Key kết quả không tự đổi khi nguồn đổi | `BITOP` ghi ảnh chụp tại thời điểm tính | Gọi lại phép toán hoặc tổ chức cập nhật báo cáo |
| Báo cáo cũ tồn tại quá lâu | Key kết quả không có TTL/không được dọn | `TTL dest` và quy trình `EXPIRE`/`UNLINK` |
| Bộ nhớ tăng đột biến | Offset rất lớn, nhiều bitmap tạm, nguồn không cân kích thước | `STRLEN`, `MEMORY USAGE` và metric RAM |
| Độ trễ Redis tăng khi tổng hợp | `BITOP` trên String rất dài hoặc nhiều nguồn | Benchmark dữ liệu thật, chia workload, quan sát p95/p99 |

Tự trả lời các câu hỏi sau:

1. `BITOP` trả giá trị gì? Nếu nguồn dài 2 byte nhưng chỉ có 1 bit bằng 1, kết quả `BITOP` và `BITCOUNT` khác nhau thế nào?
2. Với A = `10101010` và B = `00101100`, hãy tính bằng tay A AND B, A OR B, A XOR B và NOT A; xác định số bit 1 của từng kết quả.
3. Vì sao `BITOP NOT` có đúng **một** nguồn? Phép toán này có tự biết các offset nào tương ứng với học viên hợp lệ không?
4. Với A dài hai byte, B dài một byte, Redis xử lý các bit bị thiếu ở B như thế nào? Công thức `A XOR (A AND B)` có lợi điểm nào khi lấy hiệu tập hợp?
5. Nếu một source key chưa tồn tại, `AND` và `OR` cho kết quả gì? Có thể từ đó kết luận chắc chắn “không ai hoạt động” không?
6. Tại sao bitmap online và bitmap completed phải dùng **cùng bảng ánh xạ bit offset → student ID**?
7. `BITOP` trên Redis Cluster cần lưu ý điều gì về hash slot? Vì sao không nên gom tất cả bitmap của mọi tenant vào một slot?
8. Tại sao kết quả `BITOP` không tự thay đổi khi có thêm `SETBIT` trên nguồn? Cần thiết kế lại quy trình báo cáo thế nào?
9. Nếu dùng `NOT active` để đếm học viên vắng mặt, cần xác định tập hợp universe ra sao để không đếm offset không có học viên?
10. Khi bitmap có hàng triệu byte nhưng chỉ vài bit 1, vấn đề bộ nhớ, latency và phương án thay bằng Set nên được cân nhắc thế nào?

**Ghi nhớ:** `BITOP` kết hợp các **String bitmap** theo từng bit với `AND` (giao), `OR` (hợp), `XOR` (khác nhau theo tính chẵn lẻ) và `NOT` (đảo). Kết quả được **ghi vào một khóa đích**; giá trị `BITOP` trả về là **số byte**, còn `BITCOUNT` mới đếm số bit 1. Nguồn thiếu được xem là bit 0, nguồn ngắn được đệm 0 cho phép tính, `NOT` chỉ đảo số byte của nguồn, và các offset chỉ có ý nghĩa khi mọi bitmap dùng **cùng ánh xạ ID**. Muốn vận hành hiệu quả phải tính thêm TTL, bộ nhớ, tính nhất quán của dữ liệu nguồn và yêu cầu cùng hash slot trong Redis Cluster.
