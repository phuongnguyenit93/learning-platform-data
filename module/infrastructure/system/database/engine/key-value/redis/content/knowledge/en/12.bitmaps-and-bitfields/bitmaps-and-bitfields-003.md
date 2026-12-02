# BITPOS và tìm vị trí bit thỏa điều kiện trong Redis

> **Chương:** Bitmap và Bitfield  
> **Phạm vi:** Redis Open Source, bitmap được lưu trong String; cách tìm bit `0` hoặc `1` bằng `BITPOS`, phạm vi byte/bit, trường hợp biên, tính toán hiệu năng và ứng dụng Java Jedis. Bài tập trung vào tìm kiếm vị trí bit, không thay thế nội dung chuyên sâu về toàn bộ lệnh `BITFIELD`.

Trong Redis, một tập cờ đúng/sai có thể được biểu diễn bằng **bitmap**: mỗi phần tử được gắn với một vị trí bit và nhận giá trị `0` hoặc `1`. Nếu muốn biết **người dùng đầu tiên có mặt trong một bitmap**, **ngày đầu tiên có sự kiện**, hay **vị trí đầu tiên còn trống trong một vùng bit**, thao tác quét từng bit bằng hàng nghìn lệnh `GETBIT` sẽ tốn nhiều lần trao đổi mạng. Lệnh **`BITPOS`** cho phép Redis tìm vị trí của **bit đầu tiên bằng 0 hoặc 1** trong một String và trả về chỉ số bit đó.

`BITPOS` không chỉ là một phép tra cứu nhanh theo key: nó **quét nội dung bit** từ trái sang phải trong phạm vi yêu cầu. Hiểu đúng biểu diễn nhị phân, ranh giới byte, chỉ số âm, và quy tắc các bit `0` ngoài cuối chuỗi sẽ tránh được những lỗi tinh vi như cấp phát vượt sức chứa hoặc coi key không tồn tại là đã có dữ liệu hợp lệ.

Sau bài học, bạn có thể:

- Giải thích Redis Bitmap được xây dựng từ String và quy ước đánh số bit.
- Viết `BITPOS key 0`, `BITPOS key 1` và các biến thể `start/end`, `BYTE`/`BIT`.
- Dự đoán kết quả với chuỗi có bit `1`, chuỗi toàn `0`, toàn `1`, key không tồn tại và key String rỗng.
- Phân biệt tìm **vị trí** với đếm bit bằng `BITCOUNT` hoặc đọc một bit bằng `GETBIT`.
- Thiết kế vùng chỉ số hợp lệ cho bitmap người dùng, ngày hoạt động hoặc pool slot.
- Hiểu rủi ro race giữa `BITPOS` và `SETBIT` và cách xử lý bằng Lua script/Redis Function.
- Ước lượng ảnh hưởng `O(N)`, bộ nhớ, độ trễ, key TTL và Redis Cluster.
- Thực hành bằng Redis CLI và Java Jedis với các bài kiểm tra có kết quả xác định.

## 1. Redis Bitmap thực chất là gì?

Redis không có một kiểu key riêng tên `bitmap` trong nhóm kiểu dữ liệu lõi thông dụng. Các lệnh bitmap như `SETBIT`, `GETBIT`, `BITCOUNT` và `BITPOS` thao tác lên **chuỗi byte của Redis String**.

Ví dụ ánh xạ tám cờ hoạt động vào tám bit:

```text
Redis key: flags:group:17  (String, 1 byte)

Vị trí bit:    0 1 2 3 4 5 6 7
Giá trị bit:   0 1 0 1 0 0 0 1
Byte nhị phân: 0 1 0 1 0 0 0 1 = 0x51
```

Nếu bit bằng `1` nghĩa là hoạt động và `0` nghĩa là chưa hoạt động, thì vị trí `1`, `3` và `7` đang được đánh dấu. Một byte chứa được tám cờ; khoảng một triệu cờ cần khoảng 125.000 byte dữ liệu thô trước phần overhead của key, allocator và Redis.

**Không bảo đảm cách diễn giải của từng bit:** Redis chỉ lưu giá trị. Ứng dụng phải xác định ý nghĩa offset, ví dụ:

```text
offset 0 → ngày 1 trong tháng
offset 1 → ngày 2 trong tháng
...
offset 30 → ngày 31 trong tháng
```

Hoặc:

```text
offset 0 → slot #0
offset 1 → slot #1
...
offset 999 → slot #999
```

Nếu mapping từ ID sang offset không ổn định, `BITPOS` vẫn tìm chính xác bit nhưng kết quả nghiệp vụ có thể sai.

### 1.1. Quy tắc đánh số bit: bit có trọng số cao nhất trước

Vị trí bit của Redis được tính từ `0`, bắt đầu từ **bit có trọng số cao nhất** (most significant bit, MSB) của byte thứ nhất:

```text
Byte 0          Byte 1          Byte 2
bit: 0..7       bit: 8..15      bit: 16..23

0 1 0 0 0 0 0 1 | 1 1 1 1 0 0 0 0 | 0 0 0 0 0 0 0 0
  ^           ^   ^       ^
  1           7   8      12
```

Một cách tính:

```text
byteIndex = floor(bitPosition / 8)
indexInsideByte = bitPosition % 8   // 0 tương ứng bit MSB của byte
```

Với bit ở vị trí `12`, byte chứa nó là byte chỉ số `1`, còn vị trí bên trong byte là `4` nếu đánh từ MSB. **Không dùng quy ước least-significant-bit-first của một số thư viện khác mà không chuyển đổi**.

`GETBIT` và `SETBIT` dùng cùng hệ quy chiếu bit như `BITPOS`. Điều này giúp lấy offset trả về từ `BITPOS` rồi kiểm tra bằng `GETBIT key offset`.

## 2. Cú pháp BITPOS và kết quả trả về

Cú pháp:

```redis
BITPOS key bit [start [end [BYTE | BIT]]]
```

| Đối số | Ý nghĩa | Bắt buộc? |
| --- | --- | --- |
| `key` | Tên Redis String chứa các bit | Có |
| `bit` | Giá trị cần tìm: chỉ `0` hoặc `1` | Có |
| `start` | Vị trí bắt đầu xét; mặc định là offset **byte** | Không |
| `end` | Vị trí kết thúc **bao gồm** chính vị trí đó | Không |
| `BYTE` hoặc `BIT` | Đơn vị của `start`/`end`; mặc định là `BYTE` | Không; có từ Redis 7.0 |

Một số lệnh hợp lệ:

```redis
BITPOS flags:group:17 1
BITPOS flags:group:17 0
BITPOS flags:group:17 1 2
BITPOS flags:group:17 1 2 5
BITPOS flags:group:17 1 2 5 BYTE
BITPOS flags:group:17 1 8 23 BIT
```

`BITPOS` trả về **một số nguyên chỉ vị trí bit tuyệt đối** bắt đầu từ `0`. Nó không trả về cả byte, không trả về chuỗi member, không có giá trị `nil` thông thường cho “không tìm thấy”. Trong những trường hợp không có bit phù hợp, lệnh trả `-1` — với các ngoại lệ đặc biệt khi tìm bit `0` ngoài chuỗi sẽ trình bày ở mục 5.

**Chú ý cú pháp:** để chọn đơn vị `BIT`, cần truyền `start` và `end` trước đó. Ví dụ `BITPOS key 1 8 23 BIT` hợp lệ từ Redis 7.0; `BITPOS key 1 8 BIT` không phải cú pháp tương đương.

### 2.1. BITPOS có từ Redis 2.8.7; đơn vị BIT xuất hiện từ 7.0

- `BITPOS` cơ bản tồn tại từ Redis 2.8.7.
- Trong các phiên bản cũ hơn 7.0, phạm vi `start/end` của `BITPOS` dùng **byte**.
- Redis 7.0 bổ sung lựa chọn `BYTE | BIT` để tìm chính xác trong một vùng chỉ số bit.

Khi triển khai Redis được quản lý hoặc cluster có nhiều phiên bản, phải xác minh server hỗ trợ cú pháp nào. Driver Java cũng cần tương thích với phiên bản Redis đó.

## 3. Ví dụ đơn giản: tìm bit 1 đầu tiên và bit 0 đầu tiên

Có thể thử với một ký tự ASCII dễ quan sát:

```redis
SET lab:bitpos:003:ascii "A"
BITPOS lab:bitpos:003:ascii 1
BITPOS lab:bitpos:003:ascii 0
STRLEN lab:bitpos:003:ascii
```

Ký tự ASCII `A` là byte `0x41`, dạng nhị phân `01000001`:

```text
Vị trí:  0 1 2 3 4 5 6 7
Giá trị: 0 1 0 0 0 0 0 1

BITPOS key 1 → 1
BITPOS key 0 → 0
STRLEN key   → 1 (byte)
```

Lưu ý: `BITPOS` tìm **bit**, không tìm ký tự `A`. Nếu String là UTF-8 nhiều byte, mỗi byte vẫn được đọc như tám bit; vị trí trả về không phải vị trí ký tự Unicode.

### 3.1. Dùng SETBIT để tạo dữ liệu không phụ thuộc ký tự

Trên Redis test, trước tiên xóa đúng key ví dụ để kết quả không phụ thuộc lần thực hành trước:

```redis
DEL lab:bitpos:003:flags
SETBIT lab:bitpos:003:flags 15 0
SETBIT lab:bitpos:003:flags 1 1
SETBIT lab:bitpos:003:flags 3 1
SETBIT lab:bitpos:003:flags 8 1
```

`SETBIT ... 15 0` tạo String có đủ **hai byte** (16 bit), ban đầu các bit đều `0`; ba lệnh tiếp theo đánh dấu bit `1`, `3` và `8`.

```text
Offset:  0 1 2 3 4 5 6 7 | 8 9 10 11 12 13 14 15
Bit:     0 1 0 1 0 0 0 0 | 1 0  0  0  0  0  0  0
Byte:          0x50       |         0x80
```

Đọc:

```redis
BITPOS lab:bitpos:003:flags 1
BITPOS lab:bitpos:003:flags 0
GETBIT lab:bitpos:003:flags 1
GETBIT lab:bitpos:003:flags 2
BITCOUNT lab:bitpos:003:flags
STRLEN lab:bitpos:003:flags
```

Kết quả kỳ vọng:

| Lệnh | Trả về | Vì sao? |
| --- | --- | --- |
| `BITPOS ... 1` | `1` | Bit `1` đầu tiên ở offset 1 |
| `BITPOS ... 0` | `0` | Bit `0` đầu tiên ở offset 0 |
| `GETBIT ... 1` | `1` | Offset 1 đã được đánh dấu |
| `GETBIT ... 2` | `0` | Offset 2 chưa được đánh dấu |
| `BITCOUNT ...` | `3` | Có ba bit bằng `1` |
| `STRLEN ...` | `2` | String có hai byte |

Từ ví dụ có thể thấy: `BITPOS` trả vị trí **một bit phù hợp đầu tiên**, còn `BITCOUNT` đếm **tất cả bit 1**. Hai lệnh trả thông tin khác nhau.

## 4. Giới hạn phạm vi tìm kiếm: BYTE hay BIT?

Một thao tác tìm bit trên bitmap lớn không nhất thiết phải quét toàn bộ String. Redis cho phép truyền `start` và `end` để tìm trong một khoảng nhất định.

### 4.1. BYTE là mặc định

Không truyền từ khóa `BYTE`/`BIT`, Redis hiểu `start/end` là **chỉ số byte**:

```redis
BITPOS key 1 1 2
```

Nghĩa là tìm bit `1` trong **byte thứ hai và thứ ba**, tương ứng phạm vi bit `8..23`. `end` được tính **bao gồm**, không phải kiểu khoảng mở như trong Java `subList(start, end)`.

Với bitmap `lab:bitpos:003:flags` đã tạo ở mục 3:

```redis
BITPOS lab:bitpos:003:flags 1 0 0
BITPOS lab:bitpos:003:flags 1 1 1
BITPOS lab:bitpos:003:flags 0 1 1
```

Kết quả:

```text
1 0 0  → 1  (bit 1 thuộc byte 0)
1 1 1  → 8  (bit 8 thuộc byte 1)
0 1 1  → 9  (bit 0 đầu tiên trong byte 1 ở offset 9)
```

**Chỉ số trả về vẫn là offset bit tuyệt đối**, không đổi thành vị trí tương đối so với `start`. Với `BITPOS key 1 1 1`, trả `8` chứ không phải `0`.

### 4.2. BIT chỉ định phạm vi theo bit (Redis 7.0+)

Khi cần tìm trong một cửa sổ không trùng ranh giới byte, dùng modifier `BIT`:

```redis
BITPOS lab:bitpos:003:flags 1 2 7 BIT
BITPOS lab:bitpos:003:flags 1 4 7 BIT
BITPOS lab:bitpos:003:flags 1 7 10 BIT
BITPOS lab:bitpos:003:flags 0 8 8 BIT
```

Dựa trên mẫu đã tạo:

| Lệnh | Trả về | Diễn giải |
| --- | --- | --- |
| `BITPOS ... 1 2 7 BIT` | `3` | Bit 3 là bit `1` đầu tiên trong đoạn 2..7 |
| `BITPOS ... 1 4 7 BIT` | `-1` | Đoạn 4..7 toàn bit `0` |
| `BITPOS ... 1 7 10 BIT` | `8` | Đoạn 7..10 chứa bit 8 bằng `1` |
| `BITPOS ... 0 8 8 BIT` | `-1` | Duy nhất bit 8 có giá trị `1` |

Đây là khác biệt rất quan trọng khi giải bài toán “tìm slot trống trong [start, end]”: nếu dùng phạm vi byte, Redis sẽ xét những bit lân cận ngoài khoảng nghiệp vụ dù chúng nằm trong cùng byte.

### 4.3. Chỉ số âm

`start` và `end` có thể âm để tham chiếu từ **cuối String**:

- Với đơn vị mặc định `BYTE`: `-1` là byte cuối, `-2` là byte áp chót.
- Với `BIT`: `-1` là bit cuối, `-2` là bit áp chót.

Ví dụ trên String hai byte ở mục 3:

```redis
BITPOS lab:bitpos:003:flags 1 -1 -1 BYTE
BITPOS lab:bitpos:003:flags 1 -2 -2 BYTE
BITPOS lab:bitpos:003:flags 1 -8 -1 BIT
```

Kết quả lần lượt là `8`, `1` và `8`. Chỉ số âm được dùng để **xác định vùng tìm**, không có nghĩa kết quả trả về là số âm khi tìm được bit. Giá trị `-1` trong **kết quả** có ý nghĩa riêng: không tìm thấy theo quy tắc lệnh.

## 5. Các trường hợp biên quan trọng: bit 0, bit 1, key rỗng

Phần dễ gây lỗi nhất của `BITPOS` là cách Redis xử lý **bit `0` ở ngoài cuối chuỗi**.

### 5.1. Tìm 1 trong chuỗi không có bit 1

Nếu String chứa toàn bit `0`:

```redis
SETBIT lab:bitpos:003:all-zero 15 0
BITPOS lab:bitpos:003:all-zero 1
BITPOS lab:bitpos:003:all-zero 0
```

Kết quả:

```text
BITPOS key 1 → -1  (không có bit 1)
BITPOS key 0 →  0  (bit 0 đầu tiên tại offset 0)
```

Đó là trường hợp tương đối trực quan.

### 5.2. Tìm 0 trong chuỗi toàn bit 1: vị trí ngoài cuối chuỗi

Dùng Redis CLI để tạo đúng một byte có tám bit `1`:

```redis
SET lab:bitpos:003:full "\xff"
STRLEN lab:bitpos:003:full
BITPOS lab:bitpos:003:full 0
BITPOS lab:bitpos:003:full 0 0
BITPOS lab:bitpos:003:full 0 0 0 BYTE
BITPOS lab:bitpos:003:full 0 0 7 BIT
```

Trong `redis-cli`, chuỗi `"\xff"` là một byte `0xFF`, không phải bốn ký tự ASCII. Kỳ vọng:

| Lệnh | Kết quả | Lý do |
| --- | --- | --- |
| `STRLEN ...:full` | `1` | Một byte, tám bit |
| `BITPOS ... 0` | `8` | Redis coi phía phải chuỗi là các bit `0` ngầm định khi không giới hạn phạm vi |
| `BITPOS ... 0 0` | `8` | Chỉ truyền `start` vẫn có quy tắc đệm `0` về bên phải |
| `BITPOS ... 0 0 0 BYTE` | `-1` | Chỉ xét byte 0 toàn bit `1` |
| `BITPOS ... 0 0 7 BIT` | `-1` | Chỉ xét đúng tám bit 0..7 toàn bit `1` |

**Bài học:** `BITPOS bitmap 0` có thể trả **vị trí bằng đúng độ dài String tính bằng bit**, ngay cả khi vị trí ấy **chưa phải slot hợp lệ**. Nếu hệ thống có đúng tám slot 0..7, nhận `8` và lập tức `SETBIT bitmap 8 1` sẽ mở rộng bitmap ra ngoài capacity.

Với dữ liệu có vùng quản lý hữu hạn, luôn kiểm tra giới hạn `position < capacity`. Trên Redis 7.0+, tốt hơn nữa dùng khoảng `BITPOS key 0 0 capacity-1 BIT` để không coi bit `0` ngoài vùng như một slot còn trống.

### 5.3. Vì sao có start mà không có end vẫn khác phạm vi tường minh?

Hai lệnh này không tương đương khi tìm bit `0` trong chuỗi toàn `1`:

```redis
BITPOS lab:bitpos:003:full 0 0
BITPOS lab:bitpos:003:full 0 0 0
```

- `BITPOS key 0 0`: Redis vẫn xem phần bên phải chuỗi như các bit `0` ngầm định; kết quả `8`.
- `BITPOS key 0 0 0`: phạm vi giới hạn chỉ byte 0, không có `0`; kết quả `-1`.

Do đó, cần chọn cú pháp dựa trên ý nghĩa nghiệp vụ, không chỉ để “làm lệnh ngắn hơn”.

### 5.4. Key không tồn tại khác String rỗng tồn tại

Theo tài liệu Redis hiện hành:

| Tình trạng key | `BITPOS key 1` | `BITPOS key 0` |
| --- | --- | --- |
| Key **không tồn tại** | `-1` | `0` |
| Key tồn tại nhưng String có độ dài **0 byte** | `-1` | `-1` |
| Key tồn tại gồm một byte `0x00` | `-1` | `0` |
| Key tồn tại gồm một byte `0xFF` | `0` | `8` (khi không giới hạn vùng) |

Thực hành:

```redis
DEL lab:bitpos:003:absent
BITPOS lab:bitpos:003:absent 1
BITPOS lab:bitpos:003:absent 0
SET lab:bitpos:003:empty ""
STRLEN lab:bitpos:003:empty
BITPOS lab:bitpos:003:empty 0
BITPOS lab:bitpos:003:empty 1
```

**Không dùng `BITPOS key 0 == 0` để kết luận bitmap đã được khởi tạo.** Trên key không tồn tại, bit `0` là kết quả do ngữ nghĩa bit `0` ngầm định, không phải bằng chứng có String hợp lệ. Phân biệt bằng `EXISTS`/`STRLEN` khi cần; nếu nhiều client cùng sửa, các lần kiểm tra riêng vẫn có thể gặp race và cần giải pháp nguyên tử.

### 5.5. Key sai kiểu và tham số không hợp lệ

`BITPOS` chỉ thao tác trên Redis String. Nếu `key` tồn tại dưới dạng Hash, Set, List hoặc Sorted Set, lệnh thường trả `WRONGTYPE`. Đối số bit chỉ nhận `0` hoặc `1`; các giá trị như `2` và cú pháp `BIT` không đúng vị trí sẽ gây lỗi.

```redis
HSET lab:bitpos:003:wrongtype name An
BITPOS lab:bitpos:003:wrongtype 1
```

Một key dùng làm bitmap phải có namespace rõ ràng để writer khác không vô tình ghi thành dữ liệu kiểu khác.

## 6. BITPOS, GETBIT, SETBIT, BITCOUNT và BITFIELD khác nhau gì?

| Lệnh | Câu hỏi/trách nhiệm | Độ phức tạp/cảnh báo |
| --- | --- | --- |
| `GETBIT key offset` | Bit tại vị trí `offset` là 0 hay 1? | Tra cứu một offset; ngoài chuỗi thường được coi là 0 |
| `SETBIT key offset value` | Ghi bit 0/1 tại vị trí được chỉ định | Có thể làm String mở rộng, nhất là offset cao |
| `BITPOS key bit ...` | **Bit đầu tiên** có giá trị mong muốn nằm ở đâu? | Quét vùng; `O(N)` theo số byte được kiểm tra |
| `BITCOUNT key [range]` | Có bao nhiêu bit `1` trong vùng? | Không trả vị trí |
| `BITOP AND/OR/XOR/NOT ...` | Kết hợp nhiều String bitmap | Sinh/ghi String kết quả, có ràng buộc nhiều key trong Cluster |
| `BITFIELD key ...` | Đọc/ghi/cộng trường số nguyên gồm **nhiều bit** | Không phải công cụ tìm vị trí bit đầu tiên |

Ví dụ:

```redis
GETBIT lab:bitpos:003:flags 3
BITPOS lab:bitpos:003:flags 1 4 15 BIT
BITCOUNT lab:bitpos:003:flags
```

Đọc:
- `GETBIT` xác định trạng thái **bit 3**.
- `BITPOS` tìm **bit 1 đầu tiên trong vùng 4..15**, dự kiến ở vị trí `8`.
- `BITCOUNT` đếm tổng số bit 1, dự kiến `3`.

`BITFIELD` phù hợp khi mỗi đơn vị chiếm nhiều bit (ví dụ trường điểm `u8`, `u16`) và cần đọc/ghi/increment trường integer bit-packed. `BITPOS` chỉ so sánh từng bit riêng lẻ với `0` hoặc `1`. Không dùng `BITPOS` để tìm “trường 8-bit đầu tiên có giá trị 5” khi dữ liệu là các số nguyên packed.

## 7. Chi phí O(N): BITPOS không phải phép tìm kiếm O(1)

Tài liệu Redis phân loại `BITPOS` với độ phức tạp **`O(N)`**, trong đó `N` liên quan đến **độ dài vùng dữ liệu cần quét**. Redis có thể dừng sớm khi gặp bit phù hợp, nhưng trong trường hợp xấu nó phải kiểm tra toàn vùng.

Ví dụ:
- Bitmap một triệu bit ≈ 125.000 byte; tìm `1` đầu tiên ở gần đầu chuỗi có thể ngắn.
- Nếu các bit đầu đều `0` và bit `1` đầu tiên ở gần cuối, Redis phải quét phần lớn chuỗi.
- Nếu tìm `1` không tồn tại, chi phí có thể gần quét hết vùng.
- Nếu `BITPOS key 0` trên chuỗi toàn `1`, Redis phải xác định không có bit `0` trong chuỗi trước khi trả vị trí ngoài cuối.

Với một API gọi `BITPOS` trên cùng bitmap khổng lồ hàng nghìn lần mỗi giây, áp lực CPU và p95/p99 có thể tăng, dù phản hồi chỉ là một integer rất nhỏ.

### 7.1. Vì sao giới hạn phạm vi giúp hiệu năng?

Nếu ứng dụng chỉ quan tâm tuần hiện tại (7 bit) hoặc một trang 512 slot, phạm vi `BIT` có thể giúp Redis tránh tìm qua mọi byte của cả bitmap.

```redis
BITPOS user:activity:2026 1 308 314 BIT
BITPOS pool:slots 0 0 511 BIT
```

Các ví dụ chỉ minh họa phạm vi; trước khi áp dụng, mapping offset cần được tính đúng từ ngày hoặc slot theo nghiệp vụ. Khi tìm trong vùng hữu hạn, việc trả `-1` phải được coi là **không có bit phù hợp trong vùng**, không được hiểu là “Redis hỏng”.

**Không nên lặp `BITPOS key 1 start ...` hàng nghìn lần từ vị trí gần đầu mà không cập nhật start đúng cách**. Nếu cần liệt kê mọi bit `1`, có thể dùng các lần tìm tiếp với `start = previousPosition + 1` (đơn vị `BIT` từ Redis 7.0), hoặc chọn cấu trúc Set/Sorted Set tùy yêu cầu truy vấn. Với nhiều lượt tìm, tổng chi phí phải được đánh giá chứ không chỉ một lệnh.

### 7.2. Rủi ro offset rất lớn

`SETBIT` tại offset cao có thể khiến Redis cấp phát String đủ lớn để chứa toàn bộ các bit từ 0 tới offset đó, dù phần lớn bit bằng 0. Hệ thống dùng user ID dạng số thưa, chẳng hạn `userId = 5_000_000_000`, không nên mặc định dùng trực tiếp ID làm bit offset.

Chọn ánh xạ ID → offset **dày đặc và có giới hạn**, ví dụ số thứ tự trong một cohort, tenant hoặc cửa sổ thời gian. Với ID rời rạc mà chỉ có rất ít ID xuất hiện, Redis Set hoặc cấu trúc index khác có thể tiết kiệm RAM hơn.

### 7.3. Không nhầm O(N) của BITPOS với chi phí GETBIT

`GETBIT` tra một vị trí xác định; `BITPOS` phải tìm bit đầu tiên thỏa điều kiện. Nếu nghiệp vụ biết sẵn ID/offset, `GETBIT key offset` thường phù hợp hơn và có mô hình chi phí dễ dự đoán hơn việc tìm trước rồi so sánh offset.

## 8. Use case 1: tìm bit 1 đầu tiên trong danh sách hoạt động

Giả sử một nhóm thiết bị được gán số hiệu liên tục 0..15, với bit `1` nghĩa là thiết bị đang hoạt động. Ứng dụng dùng:

```redis
SETBIT lab:bitpos:003:devices 15 0
SETBIT lab:bitpos:003:devices 2 1
SETBIT lab:bitpos:003:devices 5 1
SETBIT lab:bitpos:003:devices 12 1
BITPOS lab:bitpos:003:devices 1
```

Kết quả `2`: thiết bị có offset nhỏ nhất đang được đánh dấu. Không có nghĩa “thiết bị vừa hoạt động gần đây nhất” hay “thiết bị chạy lâu nhất” — bitmap không lưu timestamp.

Nếu chỉ quan tâm thiết bị số 8..15:

```redis
BITPOS lab:bitpos:003:devices 1 8 15 BIT
```

Kết quả `12`. Để kiểm tra chính xác thiết bị `12`, dùng:

```redis
GETBIT lab:bitpos:003:devices 12
```

### 8.1. Khi cần lọc nhiều điều kiện

Có thể tạo bitmap riêng cho các điều kiện như `online`, `paid`, `eligible` và dùng `BITOP AND` để kết hợp, rồi `BITPOS kết_quả 1` tìm vị trí đầu tiên cùng thỏa điều kiện. Nhưng `BITOP` làm việc với **nhiều key**, tạo dữ liệu đích và có chi phí theo byte; trên Redis Cluster phải xét ràng buộc hash slot của mọi key liên quan.

Đừng dùng một lần `BITPOS online 1` rồi mặc định vị trí đó cũng thuộc `eligible`. Nếu cần tính giao, phép bitwise hoặc kiểm tra điều kiện bổ sung phải nằm trong thiết kế.

## 9. Use case 2: tìm slot trống trong một pool hữu hạn

Giả sử một tài nguyên có đúng **10 slot**, đánh số `0..9`:
- `0`: slot đang trống.
- `1`: slot đã được cấp phát.

Muốn tìm slot trống, ứng dụng có thể gọi:

```redis
BITPOS lab:bitpos:003:pool 0 0 9 BIT
```

Trên Redis 7.0+, phạm vi `BIT` giúp chỉ xét 10 vị trí hợp lệ.

### 9.1. Phải khởi tạo bitmap và bảo vệ capacity

Redis lưu theo byte; 10 bit cần ít nhất 2 byte (16 bit). Có thể khởi tạo **một lần**:

```redis
DEL lab:bitpos:003:pool
SETBIT lab:bitpos:003:pool 9 0
STRLEN lab:bitpos:003:pool
BITPOS lab:bitpos:003:pool 0 0 9 BIT
```

`STRLEN` trả `2` byte; `BITPOS` trả `0` nếu chưa slot nào được đánh dấu. Sáu bit 10..15 thuộc byte thứ hai nhưng **không hợp lệ** theo capacity 10; vì thế tìm trong `0..9 BIT` có ý nghĩa hơn tìm trong toàn String.

Nếu cả 10 slot đều có bit `1`, tìm trong vùng có giới hạn sẽ trả `-1`. Đó là tín hiệu pool đầy, không phải offset mới cần cấp phát.

### 9.2. BITPOS rồi SETBIT riêng là một race condition

Một cách triển khai sai khi có nhiều client:

```text
Client A: BITPOS pool 0 0 9 BIT → 3
Client B: BITPOS pool 0 0 9 BIT → 3
Client A: SETBIT pool 3 1
Client B: SETBIT pool 3 1
```

Hai client đều tin rằng mình nhận được slot 3. `BITPOS` chỉ là lệnh **đọc**; nó không chiếm slot. `SETBIT` có tính nguyên tử riêng, nhưng cặp lệnh `BITPOS → SETBIT` không phải một transaction nguyên tử.

### 9.3. Giải pháp nguyên tử: script tìm và đánh dấu

Trên Redis 7.0+ có thể thực hiện tìm vị trí `0` và đánh dấu `1` **trong một Lua script** chạy trên server. Ví dụ sau giả định bitmap đã được khởi tạo sẵn và Redis đang quản lý một pool với capacity có giới hạn:

```lua
-- KEYS[1] = key bitmap được khởi tạo trước
-- ARGV[1] = số slot hợp lệ, ví dụ 10
local capacity = tonumber(ARGV[1])
if not capacity or capacity < 1 or capacity ~= math.floor(capacity) then
    return redis.error_reply('INVALID_CAPACITY')
end

-- Giới hạn do ứng dụng đặt, để tránh tìm/cấp phát quá lớn.
if capacity > 100000 then
    return redis.error_reply('CAPACITY_TOO_LARGE')
end

-- Với một key mới, phải khởi tạo bitmap theo quy trình riêng.
if redis.call('EXISTS', KEYS[1]) == 0 then
    return redis.error_reply('BITMAP_NOT_INITIALIZED')
end

if redis.call('STRLEN', KEYS[1]) * 8 < capacity then
    return redis.error_reply('BITMAP_TOO_SHORT')
end

local position = redis.call('BITPOS', KEYS[1], 0, 0, capacity - 1, 'BIT')
if position == -1 then
    return -1  -- Hết slot trong phạm vi hợp lệ
end

redis.call('SETBIT', KEYS[1], position, 1)
return position
```

Script giữ việc **chọn offset và đặt bit** trong một lần thực thi nguyên tử trên Redis node đang sở hữu key. Các client cạnh tranh không thể cùng quan sát bit `0` tại một vị trí do script trước đã đánh dấu, miễn dữ liệu chưa bị cập nhật ngoài quy trình.

Cần phân biệt các bảo đảm:

- Có: hai script cấp phát cạnh tranh trên cùng key không nhận cùng slot đang trống vì thao tác chọn–đánh dấu bị chia nhỏ.
- Không tự có: quyền sở hữu slot vĩnh viễn, tự trả slot khi worker chết, lưu bền chắc chắn sau failover, liên kết transaction với hệ thống bên ngoài.
- Không tự có: bảo vệ khi một client khác gọi `SETBIT pool position 0` tùy tiện hoặc xóa key pool.
- Cần thiết kế thêm: chủ sở hữu slot, lease, TTL của quyền sử dụng, idempotency key, thao tác release có điều kiện và audit.

**Không gọi `SETBIT key capacity-1 0` trong mỗi lần cấp phát để “khởi tạo lại”.** Nếu bit cuối đang được cấp cho một client, lệnh đó sẽ đặt về `0` và làm slot cuối được cấp phát lần nữa. Chỉ khởi tạo trong một bước riêng có kiểm soát.

### 9.4. Redis 6.x không có phạm vi BIT

Nếu server dưới Redis 7.0, `BITPOS` chỉ hỗ trợ phạm vi byte. Có thể dùng phạm vi byte và **bắt buộc kiểm tra vị trí trả về nằm trong `0..capacity-1`** trước khi `SETBIT`. Tuy nhiên, bài toán cấp phát nguyên tử phải xây dựng script phù hợp phiên bản và ràng buộc capacity; không copy nguyên Lua sử dụng modifier `BIT` rồi kỳ vọng Redis 6.x chấp nhận.

Một thiết kế thay thế khi số slot ít là Redis Set chứa danh sách slot còn trống: `SPOP` lấy một member nguyên tử, hoặc sử dụng Sorted Set khi cần ưu tiên. Cấu trúc đó có trade-off bộ nhớ và logic thu hồi khác bitmap.

## 10. Use case 3: tìm ngày đầu tiên người dùng hoạt động

Một user được theo dõi trong tháng có 31 ngày. Quy ước:
- Offset `0` = ngày 1.
- Offset `1` = ngày 2.
- …
- Offset `30` = ngày 31.

Mỗi lần có hoạt động trong ngày, ứng dụng đánh dấu:

```redis
SETBIT lab:bitpos:003:attendance 30 0
SETBIT lab:bitpos:003:attendance 4 1
SETBIT lab:bitpos:003:attendance 10 1
SETBIT lab:bitpos:003:attendance 17 1
BITPOS lab:bitpos:003:attendance 1 0 30 BIT
BITCOUNT lab:bitpos:003:attendance
```

Nếu bắt đầu với key mới, kết quả lần tìm là `4`, tức **ngày 5**, vì ngày = offset + 1. `BITCOUNT` trả `3` vì có ba ngày được đánh dấu.

Lưu ý quan trọng:

1. Redis chỉ biết bit, không biết múi giờ hay lịch thực tế. Ứng dụng quyết định ngày theo múi giờ nghiệp vụ và phải xử lý ngày chuyển tháng.
2. Nếu một user hoạt động nhiều lần trong cùng ngày, `SETBIT` 1 lặp lại vẫn giữ một bit `1`; phù hợp đánh dấu “đã có hoạt động”, không đếm số lần hoạt động.
3. Tháng khác nhau nên có key/namespace khác, ví dụ `attendance:{user17}:2026-11`.
4. Trên key bitmap chưa có TTL, `SETBIT` không tự đặt TTL. Cần chính sách retention theo kỳ dữ liệu.
5. `BITPOS` trả offset ngày đầu tiên được đánh dấu, không trả timestamp chính xác của lần hoạt động đầu tiên.

Nếu nghiệp vụ muốn lưu thời gian chính xác, redis Sorted Set theo score timestamp hoặc một cấu trúc event log có thể phù hợp hơn.

## 11. Thiết kế key, TTL và quản lý bộ nhớ

Các ví dụ tên key:

```text
activity:tenant42:user17:2026-11
device:tenant42:online-bitmap
allocator:{pool17}:occupied
flag:campaign2026:cohort7
```

Những điều cần xác định trước khi dùng bitmap:

| Câu hỏi | Quyết định thiết kế |
| --- | --- |
| Một offset đại diện gì? | User ID đã nén, thứ tự ngày, slot hoặc vị trí bản ghi |
| Độ dài tối đa bao nhiêu bit? | Capacity cố định hoặc quy tắc mở rộng có kiểm soát |
| Vị trí không tồn tại được hiểu thế nào? | Bit `0` ngầm định hay ID không hợp lệ? |
| Tại sao tìm bit `0`? | Slot trống, ngày chưa có hoạt động, cờ chưa bật |
| Khi nào key hết hạn? | TTL toàn bitmap theo user/cohort/cửa sổ thời gian |
| Có nhiều tenant không? | Namespace tách biệt và ACL hợp lý |
| Có writer đồng thời không? | Mọi read-modify-write phải có quy tắc nguyên tử |
| Có cần liệt kê mọi ID không? | `BITPOS` chỉ tìm một vị trí; cân nhắc Set nếu ID thưa |

### 11.1. TTL là của toàn String

`EXPIRE key seconds` đặt TTL của **toàn bộ bitmap String**. `SETBIT` in-place trên key hiện có thường giữ TTL; `BITPOS` là lệnh đọc nên không gia hạn TTL. Khi key hết hạn, những bit từng bằng `1` biến mất, và các lần đọc có thể nhận quy tắc như key không tồn tại.

```redis
SETBIT lab:bitpos:003:ttl 7 1
EXPIRE lab:bitpos:003:ttl 120
TTL lab:bitpos:003:ttl
BITPOS lab:bitpos:003:ttl 1
TTL lab:bitpos:003:ttl
```

Nếu một key cũ hết hạn và một `SETBIT` mới tạo lại nó, key mới **không tự nhận TTL cũ**. Với bitmap theo tháng/ngày hoặc pool hữu hạn, cần thiết kế vòng đời/initialization rõ ràng, không dựa vào việc Redis “nhớ” cấu hình TTL của key đã xóa.

### 11.2. Mở rộng String, RAM và giới hạn offset

`SETBIT` tại một offset lớn có thể buộc Redis mở rộng String và điền các bit giữa bằng `0`. Ví dụ ghi trực tiếp vào vị trí hàng trăm triệu có thể tạo vùng bộ nhớ lớn dù chỉ có một bit `1`. Chi phí thực tế còn phụ thuộc allocator, persistence và replica.

Không dùng khóa hoặc offset nhận trực tiếp từ người dùng chưa được kiểm tra làm tham số `SETBIT`. Đặt giới hạn capacity ở service, áp dụng quota theo tenant và quan sát `STRLEN`, `MEMORY USAGE`, `INFO memory`.

### 11.3. Bitmap dày đặc và dữ liệu thưa

Một bitmap có dung lượng dữ liệu thô xấp xỉ:

```text
bytes ≈ ceil((highestValidOffset + 1) / 8)
```

Nếu có một triệu user được đánh số liên tục từ 0 đến 999.999, bitmap một triệu bit cần khoảng 125 KB trước overhead. Nhưng nếu chỉ có 100 user và ID lớn nhất là 800 triệu, bitmap theo trực tiếp ID có thể tốn khoảng 100 MB. Với trường hợp thưa, một Redis Set chứa 100 ID hoặc một mapping dense-index có thể phù hợp hơn.

## 12. Java Jedis: lấy vị trí bit bằng API Redis client

Jedis cung cấp API `bitpos(String key, boolean value)`, cùng các biến thể dùng tham số vùng tìm theo phiên bản thư viện. Ví dụ sau chỉ dùng API cơ bản để giảm phụ thuộc phiên bản; vùng `BIT` chính xác có thể gọi qua tham số `BitPosParams` của bản Jedis hỗ trợ Redis 7.0+.

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class BitPositionReader {
    private final JedisPool pool;

    public BitPositionReader(JedisPool pool) {
        this.pool = pool;
    }

    public long firstEnabledBit(String key) {
        try (Jedis jedis = pool.getResource()) {
            // true nghĩa là tìm bit bằng 1.
            return jedis.bitpos(key, true);
        }
    }

    public long firstZeroWithinCapacity(String key, long capacity) {
        if (capacity <= 0 || capacity > 1_000_000L) {
            throw new IllegalArgumentException("Invalid capacity");
        }

        try (Jedis jedis = pool.getResource()) {
            // Cú pháp này tìm 0 không giới hạn vùng, nên có thể trả
            // offset NGAY SAU chuỗi toàn 1. Chỉ dùng như thao tác đọc.
            long candidate = jedis.bitpos(key, false);

            // Không coi một key chưa được khởi tạo là pool hợp lệ.
            boolean initialized = jedis.exists(key);
            if (!initialized || jedis.strlen(key) * 8L < capacity) {
                throw new IllegalStateException("Bitmap not initialized");
            }

            return candidate >= 0 && candidate < capacity ? candidate : -1L;
        }
    }
}
```

**Không dùng hàm `firstZeroWithinCapacity` trên để cấp slot độc quyền.** Nó minh họa cách *đọc* và lọc theo capacity; kết quả của ba lệnh Redis riêng biệt có thể bị thay đổi bởi client khác. Muốn đặt bit độc quyền phải dùng một script/Function giống mục 9.3, đồng thời quản lý idempotency/lease nếu nghiệp vụ cần.

Các chú ý khi triển khai Java:

- Đóng borrowed Jedis bằng try-with-resources để trả connection về pool; pool có vòng đời theo ứng dụng.
- `bitpos(key, true)` trả `long`/`Long`; `-1` phải được xử lý như không tìm thấy, không phải index hợp lệ.
- `bitpos(key, false)` có thể trả offset vượt capacity và không nên được chuyển thành ID ngay.
- Đặt timeout kết nối, timeout lệnh, ACL/TLS và metrics phù hợp môi trường.
- Khi cần `BITPOS key bit start end BIT`, kiểm tra bản Redis từ 7.0 và chữ ký `BitPosParams` đúng bản Jedis đang sử dụng; không tự suy luận số `start/end` trong API Java là bit nếu không chỉ định đơn vị.

### 12.1. Khi nào nên trả OptionalLong?

Nếu service muốn tránh magic number `-1`, có thể chuyển ở tầng ứng dụng:

```java
import java.util.OptionalLong;

public final class BitPositions {
    public static OptionalLong asOptional(long redisPosition) {
        return redisPosition < 0
                ? OptionalLong.empty()
                : OptionalLong.of(redisPosition);
    }
}
```

Nhưng với `BITPOS key 0`, một vị trí **không âm** chưa chắc là slot hợp lệ: cần kiểm tra capacity và key initialization trước khi xây dựng `OptionalLong` có nghĩa nghiệp vụ.

## 13. Đồng thời, lỗi mạng, retry và tính đúng đắn

Một lần `BITPOS` là lệnh đọc được thực hiện trên Redis node đang giữ key. Tuy nhiên, các thao tác:

```text
BITPOS -> quyết định -> SETBIT -> ghi database -> trả response HTTP
```

không tự trở thành một giao dịch nguyên tử. Một số rủi ro:

| Tình huống | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Hai client tìm cùng bit 0 rồi cùng `SETBIT` | Cấp một slot cho hai người | Gộp tìm–đánh dấu vào script/Function |
| Redis đã chạy script cấp slot nhưng phản hồi mất | Retry có thể cấp **thêm** slot cho cùng một request | Idempotency key và mapping request → slot trong cùng logic |
| Slot được đánh dấu 1 nhưng database ngoài Redis thất bại | Trạng thái slot và dữ liệu nghiệp vụ lệch | Transaction/outbox, reconciliation, lease |
| Client release slot sai chủ sở hữu | Người khác có thể nhận slot đang dùng | Ownership/lease/fencing và thao tác release có điều kiện |
| Key bitmap hết hạn hoặc bị evict | Mất lịch sử bit 1 và trạng thái phân bổ | TTL phù hợp hoặc giữ trạng thái bền ở nguồn dữ liệu |
| Failover giữa các lần ghi | Tùy persistence/replication có thể mất thay đổi | Thiết kế durability và kiểm tra yêu cầu khôi phục |
| Một writer đổi kiểu key thành Hash | `WRONGTYPE` khi BITPOS | Namespace, quyền ghi và contract kiểu dữ liệu |

Không dùng một bitmap Redis không có metadata để đại diện tài nguyên có yêu cầu bảo đảm **độc quyền, thu hồi, audit, bền vững** ở mức cao mà thiếu những thành phần nghiệp vụ cần thiết.

## 14. Redis Cluster, giới hạn truy cập và triển khai

`BITPOS` chỉ truy cập **một Redis key**, nên bản thân nó không có vấn đề `CROSSSLOT` như các lệnh multi-key. Trong Redis Cluster, client cluster-aware phải gửi lệnh đến node sở hữu hash slot của bitmap đó. Nếu ứng dụng có nhiều bitmap theo tenant/user/cohort, chúng có thể được phân phối qua nhiều slot.

```text
activity:{tenant42}:user17:2026-11
activity:{tenant43}:user17:2026-11
allocator:{pool17}:occupied
```

Hash tag giúp điều phối các thao tác **nhiều key** khi cần; không nhất thiết dùng chung hash tag toàn hệ thống cho mọi bitmap. Một bitmap khổng lồ với tần suất `BITPOS` cao vẫn tập trung tải vào một node và có thể thành hot key.

### 14.1. Khi cần phép giao trên nhiều bitmap

`BITOP AND destination source1 source2` có thể tạo một bitmap kết quả; sau đó `BITPOS destination 1` tìm vị trí đầu tiên có bit 1 ở cả hai nguồn. Nhưng:

- `BITOP` là lệnh nhiều key; trên Redis Cluster thông thường, các key phải tương thích hash slot.
- Nó ghi kết quả vào key đích và có chi phí theo chiều dài String.
- Một lệnh `BITOP` rồi một lệnh `BITPOS` riêng có thể gặp thay đổi chen vào nếu writer khác sửa key kết quả.
- Phải đặt vòng đời key kết quả và không nhầm key đó với source-of-truth.

Nếu cần kiểm tra một ID cụ thể có hai thuộc tính, hai `GETBIT` theo key có thể đơn giản hơn; nếu cần tìm đầu tiên thỏa nhiều điều kiện, cân nhắc trade-off của phép bitwise và chỉ mục khác.

## 15. Giám sát BITPOS trong production

Do `BITPOS` là lệnh quét với `O(N)`, theo dõi không chỉ số lượng lệnh mà cả **kích thước vùng tìm** và tần suất gọi.

| Metric / công cụ | Điều quan sát | Giới hạn |
| --- | --- | --- |
| `STRLEN key` | Số byte String đang chiếm ở mức dữ liệu | Không gồm mọi overhead allocator |
| `MEMORY USAGE key` | Bộ nhớ ước tính của key | Phụ thuộc biểu diễn/allocator |
| `BITCOUNT key` | Số bit 1 | Có thể cần quét vùng; không thay cho vị trí |
| `INFO commandstats` | Số lần gọi, thời gian xử lý theo lệnh | Không có latency mạng của Java |
| `SLOWLOG GET 10` | Lệnh xử lý chậm trên server | Không gồm network I/O |
| `LATENCY DOCTOR` | Sự kiện latency được theo dõi | Tùy cấu hình latency monitor |
| Java metrics | p50/p95/p99, pool wait, timeouts, RTT | Phân biệt Redis và client |
| Business metrics | Capacity, số slot đã dùng, lỗi cấp phát, retry/duplicate | Phải xây ở tầng ứng dụng |

Ví dụ lệnh chỉ đọc trên Redis test:

```redis
STRLEN lab:bitpos:003:flags
BITCOUNT lab:bitpos:003:flags
MEMORY USAGE lab:bitpos:003:flags
INFO commandstats
SLOWLOG GET 10
```

Nếu `SLOWLOG` có `BITPOS` trên String rất dài, cần xem xét giảm vùng tìm, đổi cấu trúc dữ liệu, chia shard, cache kết quả hoặc tính toán từ dữ liệu đã đánh dấu khác. Tăng số Redis connection không biến một lệnh quét trên cùng key thành phép tính song song vô hạn.

### 15.1. Trường hợp kết quả “khó hiểu”

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `BITPOS key 0` trả đúng độ dài bit String | Chuỗi toàn bit 1, Redis xét bit 0 ngầm định ở phía phải | `STRLEN`, dùng khoảng `BIT` có giới hạn |
| `BITPOS key 1` trả `-1` | Không có bit 1 trong vùng | `GETBIT` lấy mẫu hoặc `BITCOUNT` |
| `BITPOS key 0` trả `0` nhưng key chưa có | Ngữ nghĩa key không tồn tại với bit 0 | `EXISTS`, quy trình initialization |
| Kết quả ở vị trí 16 dù `start=2` | `start` là byte 2, kết quả là chỉ số bit tuyệt đối | Tính lại byte × 8 |
| `BITPOS key 1 2 5 BIT` không có trên Redis cũ | Redis trước 7.0 chưa hỗ trợ `BIT` | Kiểm tra phiên bản, đổi cách tính |
| Bit đã set nhưng BITPOS không tìm thấy | Phạm vi sai, dùng byte thay bit, dữ liệu bị ghi lại | `GETBIT` offset, `STRLEN`, tên key |
| `WRONGTYPE` | Key bị dùng cho kiểu khác | `TYPE key` và quy ước namespace |
| Pool cấp cùng slot cho hai client | Đọc rồi ghi bằng hai lệnh | Script tìm–đánh dấu nguyên tử |
| Bộ nhớ tăng do một SETBIT | Offset lớn làm String mở rộng | Giới hạn offset và kiểm tra `MEMORY USAGE` |
| Dữ liệu hoạt động biến mất | TTL/eviction hoặc failover | `TTL`, cấu hình bộ nhớ và persistence |

## 16. Thực hành có đối chiếu kết quả

**Điều kiện:** Redis test dành riêng cho bài học; trên Redis 7.0+ nếu sử dụng cú pháp `BIT`. Mọi key thực hành có prefix `lab:bitpos:003:`. Không cần chạy script bên ngoài hay dùng key production.

### 16.1. Tạo bitmap có các bit 1 ở offset 1, 3, 8

```redis
DEL lab:bitpos:003:lab
SETBIT lab:bitpos:003:lab 15 0
SETBIT lab:bitpos:003:lab 1 1
SETBIT lab:bitpos:003:lab 3 1
SETBIT lab:bitpos:003:lab 8 1
STRLEN lab:bitpos:003:lab
BITCOUNT lab:bitpos:003:lab
BITPOS lab:bitpos:003:lab 1
BITPOS lab:bitpos:003:lab 0
```

Kỳ vọng lần lượt:
- `STRLEN = 2` byte.
- `BITCOUNT = 3`.
- `BITPOS ... 1 = 1`.
- `BITPOS ... 0 = 0`.

### 16.2. Chọn vùng BYTE và BIT

```redis
BITPOS lab:bitpos:003:lab 1 1 1 BYTE
BITPOS lab:bitpos:003:lab 1 7 10 BIT
BITPOS lab:bitpos:003:lab 1 4 7 BIT
BITPOS lab:bitpos:003:lab 0 8 8 BIT
```

Kỳ vọng: `8`, `8`, `-1`, `-1`. Giải thích vì sao kết quả thứ nhất là `8` dù `start = 1`.

### 16.3. Trường hợp key toàn bit 1 và giới hạn vùng

```redis
SET lab:bitpos:003:lab-full "\xff"
STRLEN lab:bitpos:003:lab-full
BITPOS lab:bitpos:003:lab-full 0
BITPOS lab:bitpos:003:lab-full 0 0 0 BYTE
BITPOS lab:bitpos:003:lab-full 0 0 7 BIT
```

Kỳ vọng: `1` byte, `8`, `-1`, `-1`. Đây là ví dụ quan trọng về việc **bit 0 ngầm định ngoài vùng** chỉ được tính trong một số cách gọi `BITPOS`.

### 16.4. Key không tồn tại so với String rỗng

```redis
DEL lab:bitpos:003:lab-missing
BITPOS lab:bitpos:003:lab-missing 0
BITPOS lab:bitpos:003:lab-missing 1
SET lab:bitpos:003:lab-empty ""
BITPOS lab:bitpos:003:lab-empty 0
BITPOS lab:bitpos:003:lab-empty 1
```

Theo tài liệu Redis hiện hành, kết quả lần lượt là `0`, `-1`, `-1` và `-1`. Hãy kiểm tra trên đúng phiên bản Redis dùng trong dự án, đặc biệt nếu hệ thống sử dụng driver/cache-layer có logic chuẩn hóa riêng.

### 16.5. Kiểm tra TTL và trạng thái dữ liệu

```redis
SETBIT lab:bitpos:003:lab-ttl 7 1
EXPIRE lab:bitpos:003:lab-ttl 120
TTL lab:bitpos:003:lab-ttl
BITPOS lab:bitpos:003:lab-ttl 1
TTL lab:bitpos:003:lab-ttl
```

Lệnh đọc `BITPOS` không được coi là gia hạn TTL; sau vài giây TTL còn lại giảm theo đồng hồ.

### 16.6. Dọn đúng key học tập

```redis
UNLINK lab:bitpos:003:ascii lab:bitpos:003:flags lab:bitpos:003:full
UNLINK lab:bitpos:003:all-zero lab:bitpos:003:absent lab:bitpos:003:empty
UNLINK lab:bitpos:003:wrongtype lab:bitpos:003:devices lab:bitpos:003:pool
UNLINK lab:bitpos:003:attendance lab:bitpos:003:ttl lab:bitpos:003:lab
UNLINK lab:bitpos:003:lab-full lab:bitpos:003:lab-missing
UNLINK lab:bitpos:003:lab-empty lab:bitpos:003:lab-ttl
```

Chỉ xóa key do bài học tạo ra trên instance được phép. Không chạy `FLUSHDB`, `FLUSHALL` hay xóa wildcard ngoài phạm vi thử nghiệm.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Nghĩ `start=2` trong `BITPOS key 1 2` nghĩa là bit 2 | Tìm từ byte thứ ba, kết quả sai nhu cầu | Dùng `BIT` với `start/end` khi Redis 7.0+ |
| Nghĩ kết quả `BITPOS` là chỉ số tương đối trong vùng | Ánh xạ ID/ngày sai | Luôn hiểu kết quả là offset bit tuyệt đối |
| Dùng `BITPOS key 0` để tìm slot trống không giới hạn | Có thể trả offset ngoài capacity | Dùng vùng `BIT` và kiểm tra capacity |
| Coi `BITPOS missing 0 = 0` là key đã khởi tạo | Dùng bitmap không hợp lệ | Kiểm tra key length và quy trình init |
| Coi `-1` là lỗi mạng | Xử lý ngoại lệ sai | Đây thường là không tìm thấy; lỗi Redis/client là kênh khác |
| Lặp `BITPOS` toàn String rất dài trên hot path | Tăng CPU/p99 | Giới hạn vùng, đổi index hoặc chia dữ liệu |
| Dùng `BITPOS` rồi `SETBIT` như một bước cấp slot nguyên tử | Race giữa các client | Dùng script/Function tìm–đánh dấu nguyên tử |
| Dùng ID lớn, thưa làm offset | String mở rộng và tốn RAM | Mapping dense-index hoặc Set |
| Quên TTL của bitmap theo ngày/tháng | Key tích tụ | Định nghĩa retention và chính sách tạo key |
| Dùng `BITPOS` để tìm thời gian của sự kiện | Bitmap chỉ lưu bit, không có timestamp | Dùng dữ liệu thời gian ngoài bitmap |
| Dùng modifier `BIT` trên Redis 6.x | Lỗi cú pháp | Kiểm tra phiên bản hoặc dùng byte + lọc offset |
| Coi một bit 1 là giao dịch nghiệp vụ thành công | Sai khi crash/failover/retry | Dùng idempotency và nguồn sự thật phù hợp |

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Redis bitmap có phải một kiểu key độc lập với String không? `BITPOS` đánh số bit từ MSB hay LSB của byte đầu tiên?

**Câu 2.** Một byte có giá trị nhị phân `00100000`. `BITPOS key 1` trả vị trí nào? `BITPOS key 0` trả vị trí nào?

**Câu 3.** Với bitmap hai byte có bit 1 tại offset `1` và `8`, `BITPOS key 1 1 1` trả gì? Nếu đổi thành `BITPOS key 1 1 1 BIT` thì sao?

**Câu 4.** Vì sao `BITPOS key 0` có thể trả `8` khi String chỉ có một byte toàn bit `1`? `BITPOS key 0 0 0 BYTE` trả gì?

**Câu 5.** Phân biệt key không tồn tại và key String rỗng khi tìm bit `0`. Khi nào phải kiểm tra `EXISTS` hoặc `STRLEN`?

**Câu 6.** `BITPOS key 1 8 15 BIT` dùng các vị trí từ 8 tới 15. Nếu tìm thấy bit 1 ở offset 12, lệnh trả 12 hay 4? Vì sao?

**Câu 7.** `BITPOS` và `BITCOUNT` khác nhau thế nào? Khi chỉ cần biết bit của user ID cụ thể, nên dùng lệnh nào?

**Câu 8.** Hai worker cùng gọi `BITPOS pool 0` rồi `SETBIT pool pos 1`. Có được bảo đảm chúng không cùng nhận một slot không? Mô tả cách sửa.

**Câu 9.** Tại sao `BITPOS` có độ phức tạp `O(N)` và có thể tạo spike latency trên bitmap lớn? Có biện pháp nào để giới hạn công việc?

**Câu 10.** Một bitmap đánh dấu hoạt động theo ngày. `BITPOS key 1` trả `9` thì đó là ngày mấy nếu offset 0 tương ứng ngày 1? Có biết giờ hoạt động hay không?

**Câu 11.** Một Redis key bitmap có TTL còn 60 giây. Gọi `BITPOS` có gia hạn TTL không? Nếu key đã hết hạn rồi `SETBIT` tạo mới, TTL cũ có tự trở lại không?

**Câu 12.** Trong Redis Cluster, `BITPOS` có yêu cầu nhiều key cùng hash slot không? Nếu dùng `BITOP AND` với nhiều nguồn để tạo bitmap kết quả thì sao?

**Gợi ý đáp án:** (1) Bitmap lưu bằng String, bit MSB của byte đầu tiên là offset 0. (2) Bit 1 đầu tiên ở 2, bit 0 đầu ở 0. (3) Byte 1 chứa bit 8 nên trả 8; phạm vi một bit offset 1 trả 1. (4) Bit 0 ngầm ở vị trí ngay sau chuỗi; giới hạn byte 0 trả -1. (5) Key thiếu tìm 0 có thể trả 0; String tồn tại độ dài 0 trả -1, cần xác minh initialization. (6) Trả vị trí tuyệt đối 12. (7) BITPOS tìm vị trí đầu tiên, BITCOUNT đếm số bit 1; dùng GETBIT cho một offset đã biết. (8) Không, phải gộp tìm–đánh dấu trong script/Function. (9) Cần quét vùng, giới hạn BYTE/BIT hoặc thiết kế index khác. (10) Ngày 10, không có timestamp. (11) Không, key mới cần đặt TTL lại. (12) BITPOS một key, còn BITOP nhiều key có ràng buộc slot trong Redis Cluster chuẩn.

## Tài liệu tham khảo

- [Redis BITPOS — cú pháp, độ phức tạp, BIT/BYTE, zero padding và ví dụ](https://redis.io/docs/latest/commands/bitpos/)
- [Redis GETBIT — đọc một bit](https://redis.io/docs/latest/commands/getbit/)
- [Redis SETBIT — ghi một bit và mở rộng String](https://redis.io/docs/latest/commands/setbit/)
- [Redis BITCOUNT — đếm số bit 1](https://redis.io/docs/latest/commands/bitcount/)
- [Redis BITFIELD — thao tác các trường nhiều bit](https://redis.io/docs/latest/commands/bitfield/)
- [Redis BITOP — kết hợp nhiều bitmap](https://redis.io/docs/latest/commands/bitop/)
- [Redis Bitmap data type — tổng quan cách lưu và truy cập](https://redis.io/docs/latest/develop/data-types/bitmaps/)
- [Redis EXPIRE — TTL trên toàn key](https://redis.io/docs/latest/commands/expire/)
- [Redis scripting — gộp nhiều thao tác một cách nguyên tử](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Redis Cluster specification — hash slot và multi-key](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis Jedis — Java client](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis INFO — giám sát hiệu năng và bộ nhớ](https://redis.io/docs/latest/commands/info/)

**Ghi nhớ:** `BITPOS` trả **vị trí bit đầu tiên có giá trị 0 hoặc 1**, không phải danh sách mọi vị trí và không phải số lượng bit. Phải hiểu rõ **thứ tự MSB, phạm vi BYTE/BIT, chỉ số tuyệt đối, các bit 0 ngầm định và capacity**. Khi kết quả được dùng để cấp phát tài nguyên, **đọc vị trí rồi ghi bit** cần được thiết kế **nguyên tử**; khi bitmap lớn hoặc ID thưa, cần cân nhắc chi phí quét và mô hình dữ liệu thay thế.
