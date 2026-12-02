# Bloom filter: kiểm tra thành viên và xác suất dương tính giả

Khi một hệ thống có hàng triệu mã sản phẩm, ID người dùng, địa chỉ email hoặc khóa cache, ứng dụng thường phải trả lời rất nhiều lần câu hỏi: **“Giá trị này đã xuất hiện chưa?”**. Redis Set có thể lưu từng thành viên và kiểm tra tương đối nhanh bằng `SISMEMBER`, nhưng chi phí bộ nhớ tăng theo số lượng và kích thước giá trị. **Bloom filter** chọn một đánh đổi khác: lưu dấu vết băm (*hashed representation*) của phần tử để tiết kiệm bộ nhớ, chấp nhận một xác suất nhỏ **dương tính giả** (*false positive*).

Bài thuộc chương **Dữ liệu chuyên biệt** của mô-đun Redis trong chương trình học các kiểu dữ liệu String, Hash, Set, Sorted Set, Streams và cơ chế vận hành. Trọng tâm là hiểu phép kiểm tra thành viên có xác suất, cách chọn tỷ lệ lỗi và dung lượng, và cách sử dụng Redis Bloom filter **an toàn bên cạnh database hoặc cache nguồn**. Ví dụ tập trung vào Redis CLI, công thức tính dung lượng, kiến trúc ứng dụng Java và các kiểm thử có thể lặp lại.

> **Nguyên tắc quan trọng nhất:** Kết quả `BF.EXISTS = 0` nghĩa là phần tử **chắc chắn chưa được thêm vào Bloom filter hiện tại** theo mô hình hoạt động bình thường; `BF.EXISTS = 1` chỉ nghĩa là phần tử **có thể đã được thêm**. Tuyệt đối không suy ra “tài khoản chắc chắn tồn tại” từ kết quả dương tính, hoặc “tài khoản chắc chắn không tồn tại trong database” nếu filter bị thiếu, lỗi thời hay chưa được xây đầy đủ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích cấu trúc **mảng bit** và **nhiều hàm băm** của Bloom filter.
- Phân biệt **true positive**, **true negative**, **false positive** và trường hợp **false negative** do tích hợp hệ thống sai.
- Sử dụng `BF.RESERVE`, `BF.ADD`, `BF.EXISTS`, `BF.MADD`, `BF.MEXISTS`, `BF.INSERT` và `BF.INFO`.
- Đặt mục tiêu `error_rate` và `capacity`, ước lượng bộ nhớ và số hàm băm.
- Hiểu scaling, `EXPANSION`, `NONSCALING`, hành vi khi filter đầy, và vì sao không nên phụ thuộc tham số mặc định trong sản xuất.
- Thiết kế luồng kiểm tra bằng Bloom filter rồi truy vấn **nguồn dữ liệu xác thực** khi có khả năng dương tính giả.
- Phân tích các vấn đề đồng bộ filter, restart, TTL, concurrency, retry, sai chuẩn hóa ID và quyền truy cập.
- Viết kiểm thử và giám sát số lần kiểm tra, tỷ lệ dương tính, tỷ lệ xác minh sai và chi phí bộ nhớ.

## 2. Bloom filter giải quyết vấn đề nào?

Giả sử một API phải kiểm tra xem một ID có thể hiện diện trong database hay không. Đọc database cho **mọi request** có thể tốn chi phí mạng, CPU và I/O, đặc biệt khi phần lớn ID được hỏi là không tồn tại.

Có thể chèn một Bloom filter phía trước:

```mermaid
flowchart TD
    A["Ứng dụng nhận ID cần tìm"] --> B["BF.EXISTS filter ID"]
    B --> C{"Kết quả?"}
    C -->|"0: chắc chắn chưa thêm vào filter hợp lệ"| D["Bỏ truy vấn DB nếu bảo đảm filter đã đồng bộ"]
    C -->|"1: có thể đã thêm"| E["Truy vấn database / nguồn dữ liệu thật"]
    E --> F{"DB có bản ghi?"}
    F -->|"Có"| G["Bản ghi tồn tại"]
    F -->|"Không"| H["Dương tính giả hoặc dữ liệu đã bị xóa"]
```

**Lợi ích chính** là tiết kiệm các lần tra cứu đắt tiền cho phần tử *chắc chắn không nằm trong filter*. Bloom filter không phải cách thay thế vô điều kiện cho database và cũng không tự tạo cơ chế ràng buộc duy nhất (*unique constraint*) khi nhiều request ghi đồng thời.

Các tình huống thường gặp:

| Bài toán | Cách dùng Bloom filter | Nguồn sự thật vẫn cần |
| --- | --- | --- |
| Cache penetration: truy vấn nhiều khóa không tồn tại | Bỏ qua truy vấn cache/DB khi filter hợp lệ chắc chắn âm tính | Database hoặc kho bản ghi chuẩn |
| Sản phẩm/ID đã từng được nạp vào cache | Lọc sơ bộ trước thao tác truy cập tốn kém | Cache/DB |
| Email hoặc username có thể đã được đăng ký | Lọc sơ bộ, kết quả dương tính cần kiểm tra | Database có ràng buộc duy nhất |
| ID sự kiện **có thể** đã gặp | Gợi ý trùng lặp trước bước kiểm tra chính xác | Log sự kiện, bảng event ID hoặc kho idempotency |
| Lọc các mã độc/hành vi cần kiểm tra thêm | Tăng hiệu quả lọc ứng viên nghi ngờ | Bộ máy xác minh, không tự động kết luận |

**Không dùng Bloom filter một mình** để phê duyệt thanh toán, quyết định quyền truy cập, khóa tài khoản, từ chối đăng ký hoặc xác nhận một event đã xử lý. Các quyết định như vậy thường không chấp nhận việc một phần tử chưa từng tồn tại lại bị coi là đã tồn tại.

## 3. Mô hình mảng bit và nhiều hàm băm

Bloom filter cơ bản có:

1. Một mảng gồm `m` bit, ban đầu đều là `0`.
2. `k` hàm băm hoặc cách sinh ra `k` vị trí bit từ cùng phần tử.
3. Phép **thêm**: tính các vị trí của phần tử và đặt mọi bit đó thành `1`.
4. Phép **kiểm tra**: tính lại các vị trí; nếu có ít nhất một bit `0` thì chắc chắn phần tử chưa từng được thêm vào filter còn nguyên vẹn. Nếu **tất cả bit là `1`** thì phần tử có thể đã được thêm.

Ví dụ minh họa đơn giản với mảng 12 bit và ba vị trí cho mỗi phần tử:

```text
Bit index:       0  1  2  3  4  5  6  7  8  9 10 11
Ban đầu:         0  0  0  0  0  0  0  0  0  0  0  0

Thêm A:
  h(A) = {1, 5, 9}
Sau A:           0  1  0  0  0  1  0  0  0  1  0  0

Thêm B:
  h(B) = {2, 5, 10}
Sau A, B:        0  1  1  0  0  1  0  0  0  1  1  0

Kiểm tra C:
  h(C) = {1, 2, 9}
  Cả ba bit đều là 1 => "có thể có" dù chưa từng thêm C.

Kiểm tra D:
  h(D) = {3, 5, 9}
  Bit 3 = 0 => "chắc chắn chưa thêm D".
```

Các vị trí trong ví dụ được chọn để giải thích ý tưởng, **không phải** kết quả băm thực của Redis. Mảng bit lưu sự kết hợp của nhiều phần tử; một khi có va chạm, không thể suy ngược chính xác “những phần tử nào đã được thêm” chỉ từ các bit.

### 3.1. Tại sao có thể dương tính giả?

Một phần tử mới có thể có tập vị trí băm trùng với những bit **đã được bật bởi nhiều phần tử khác nhau**. Filter nhìn thấy mọi bit `1` và trả “có thể tồn tại”, dù không có phần tử mới đó trong nguồn dữ liệu.

### 3.2. Vì sao về mặt cấu trúc không có âm tính giả?

Khi thêm một phần tử thành công, tất cả bit liên quan đều được đặt thành `1`. Các phép thêm khác chỉ có thể bật thêm bit, không tắt các bit đã bật. Do đó, với **cùng filter nguyên vẹn, cùng cách băm và cùng định dạng phần tử**, kiểm tra lại phần tử đã thêm thành công sẽ không gặp một bit `0` tương ứng.

Giới hạn quan trọng: sự bảo đảm này **chỉ nói về filter**. Ứng dụng có thể tạo âm tính sai **so với database** nếu quên ghi filter, filter bị mất/expire, tải dữ liệu chưa xong, dùng giá trị đã chuẩn hóa khác nhau hoặc đọc trên bản sao chưa cập nhật. Phải phân biệt tính chất toán học của cấu trúc với tính nhất quán của hệ thống.

## 4. Bốn kết quả kiểm tra thành viên

Giả sử tập thành viên thật ở database được sử dụng làm chuẩn:

| Thực tế ở nguồn | Bloom filter trả | Loại kết quả | Ý nghĩa |
| --- | --- | --- | --- |
| Có | `1` | True positive | Có thể có, kiểm tra nguồn nếu cần chắc chắn |
| Không có | `0` | True negative | Bỏ qua tra cứu nguồn **nếu filter bao phủ dữ liệu đúng cách** |
| Không có | `1` | **False positive** | Filter báo có thể có, nhưng database xác nhận không có |
| Có | `0` | **False negative ở mức ứng dụng** | Dấu hiệu filter chưa đồng bộ/bị mất/sai serialization; không phải sai số thiết kế Bloom filter |

Đây là **bảng đối chiếu với database**. Trong mô hình lý tưởng mà filter đã chứa đủ mọi phần tử thật và không bao giờ bị mất bit, ô cuối không xuất hiện.

### 4.1. Dương tính giả không phải Redis tự thêm member vào Set

Một giá trị `BF.EXISTS = 1` không làm xuất hiện thêm dòng trong database, cũng không có nghĩa Redis đang giữ giá trị nguyên văn của member. Đó chỉ là câu trả lời xác suất dựa trên tập bit. Không thể dùng `BF.MEXISTS` để liệt kê tập ID đã thêm, vì Bloom filter không lưu danh sách có thể duyệt ngược.

### 4.2. Một dương tính giả có tồn tại mãi không?

Với một Bloom filter cố định chỉ có thao tác thêm, những bit đã bật không tự tắt. Nếu một giá trị chưa được thêm nhưng đã có đủ bit `1` để tạo false positive, kiểm tra lại cùng giá trị trên filter không đổi **vẫn trả dương tính**. Phép thử lặp đi lặp lại trên cùng một ID **không tạo ra các lần thử xác suất độc lập**.

Đừng nghĩ “tỷ lệ lỗi 1% thì gọi `BF.EXISTS` thêm 100 lần sẽ biết đúng”. Nếu muốn xác nhận chắc chắn, phải kiểm tra nguồn dữ liệu chính xác.

## 5. Điều kiện để dùng BF.* trên Redis

Các lệnh `BF.RESERVE`, `BF.ADD`, `BF.EXISTS` thuộc họ kiểu dữ liệu xác suất **Redis Bloom**:

- Với **Redis 8 Open Source** có khả năng probabilistic data types tích hợp theo bản phân phối và cấu hình tương ứng.
- Với các bản Redis 7.x hoặc Redis Stack trước đó, khả năng này thường đến từ **module RedisBloom**.
- Redis Cloud và nhà cung cấp managed Redis có thể có các mức hỗ trợ khác nhau; cần kiểm tra môi trường triển khai thực tế.

Không mặc định một Redis Server tối giản bất kỳ đều hiểu cú pháp `BF.*`. Kiểm tra trong môi trường thử nghiệm:

```redis
PING
COMMAND INFO BF.RESERVE
COMMAND INFO BF.EXISTS
```

Nếu nhận `unknown command`, kiểm tra phiên bản, khả năng Bloom được bật/cài đặt và quyền ACL. Với triển khai dùng module có thể xem `MODULE LIST`, nhưng kết quả module list rỗng trên Redis có tích hợp sẵn không phải bằng chứng chắc chắn tính năng không khả dụng.

Các ví dụ trong bài dùng prefix `demo:bf:` để tránh nhầm với dữ liệu thật. **Không chạy `DEL` trên key production** nếu không được phép xóa.

## 6. BF.RESERVE: chọn xác suất lỗi và sức chứa

Định nghĩa một filter mới:

```redis
BF.RESERVE key error_rate capacity [EXPANSION expansion] [NONSCALING]
```

Trong đó:

| Tham số | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `key` | Redis key đại diện cho filter | `demo:bf:users` |
| `error_rate` | Tỷ lệ dương tính giả mục tiêu, dạng xác suất trong (0,1) | `0.01` = 1%, `0.001` = 0,1% |
| `capacity` | Số phần tử dự kiến thêm trước khi cần mở rộng | `10000` |
| `EXPANSION` | Hệ số tăng sức chứa sub-filter mới khi auto-scaling | `2` |
| `NONSCALING` | Cố định sức chứa, không thêm sub-filter mới | Dùng khi muốn giới hạn cứng |

Ví dụ:

```redis
BF.RESERVE demo:bf:users 0.01 10000
```

Nếu key chưa tồn tại và tham số hợp lệ, Redis trả `OK`. Đây là filter dự kiến chứa 10.000 phần tử với mục tiêu dương tính giả 1%.

### 6.1. error_rate là xác suất, không phải phần trăm nguyên

```text
error_rate = 0.01    → 1%
error_rate = 0.001   → 0,1%
error_rate = 0.0001  → 0,01%
```

Không truyền `1` để biểu diễn 1%. Tham số tỷ lệ lỗi phải **lớn hơn 0, nhỏ hơn 1**, và server có thể áp các giới hạn/cách làm tròn riêng đối với những giá trị đặc biệt.

### 6.2. Capacity là số phần tử dự kiến, không phải byte

`capacity 10000` nói rằng filter được thiết kế cho khoảng **10.000 lần thêm được ghi nhận là mới** trước khi cần mở rộng; nó không có nghĩa 10.000 byte, 10.000 bit hoặc 10.000 Redis keys.

Nếu không chọn đủ sức chứa, Redis có thể thêm nhiều sub-filter (trong chế độ scaling), khiến tra cứu cần kiểm tra nhiều lớp. Nếu chọn quá lớn, bạn có thể tiêu tốn bộ nhớ cho sức chứa không bao giờ sử dụng.

### 6.3. BF.RESERVE không phải lệnh khởi tạo idempotent

Nếu filter đã tồn tại:

```redis
BF.RESERVE demo:bf:users 0.01 10000
```

có thể trả lỗi vì key đã được tạo, **không tự resize hoặc đổi error rate**. Không xử lý lỗi “key đã có” bằng cách `DEL` trên filter đang dùng và tạo mới rỗng: khoảng trống giữa mất filter và nạp lại có thể khiến ứng dụng bỏ sót các bản ghi thật.

Quá trình khởi tạo nên có migration/bootstrap kiểm soát trạng thái, hoặc tạo filter mới theo phiên bản rồi chuyển hướng đọc sau khi nạp đủ dữ liệu.

## 7. BF.ADD và BF.EXISTS: thao tác cơ bản

### 7.1. Thêm một phần tử

Sau `BF.RESERVE` trên filter trống:

```redis
BF.ADD demo:bf:users "user:101"
BF.ADD demo:bf:users "user:102"
BF.ADD demo:bf:users "user:101"
```

Với hai phần tử đầu tiên mới:

```text
BF.ADD user:101  → 1
BF.ADD user:102  → 1
BF.ADD user:101  → 0
```

Ý nghĩa:

- `1`: Redis ghi nhận phần tử được thêm thành công.
- `0`: phần tử **có thể đã được thêm trước đó**, hoặc những bit của nó đã được bật bởi phần tử khác.

**Không dùng `BF.ADD = 0` làm bằng chứng chính xác rằng user đã tồn tại.** Vì Bloom filter có false positive, một phần tử thật sự chưa từng thêm cũng có thể khiến Redis trả `0`.

### 7.2. Kiểm tra một phần tử

```redis
BF.EXISTS demo:bf:users "user:101"
BF.EXISTS demo:bf:users "user:999"
```

Nếu filter hoạt động bình thường, `user:101` đã thêm nên câu đầu trả `1`. Với `user:999` chưa được thêm, kết quả **thường** là `0` nhưng **có thể là `1`** do dương tính giả. Đó chính là điều phải chấp nhận khi chọn Bloom filter.

| `BF.EXISTS` | Diễn giải đúng |
| --- | --- |
| `0` | Chưa được thêm vào filter hiện tại (với dữ liệu và trạng thái filter đúng) |
| `1` | Có thể đã được thêm; **chưa xác nhận sự hiện diện trong database** |

### 7.3. BF.ADD có thể tự tạo filter với tham số mặc định

Nếu key chưa tồn tại, `BF.ADD` có thể tự tạo Bloom filter bằng cấu hình mặc định của server (thông thường mục tiêu false positive `0.01` và capacity khởi đầu `100`, nhưng có thể bị cấu hình khác).

Do đó:

```redis
BF.ADD demo:bf:implicit "user:101"
```

có thể chạy mà chưa gọi `BF.RESERVE`. Với production, điều này **không có nghĩa** các tham số mặc định là đúng với workload. Nên khai rõ `BF.RESERVE` hoặc dùng `BF.INSERT` có tham số ban đầu, thay vì vô tình tạo filter có capacity quá nhỏ rồi liên tục mở rộng.

### 7.4. BF.EXISTS khác EXISTS của Redis

```redis
EXISTS demo:bf:users
BF.EXISTS demo:bf:users "user:101"
```

`EXISTS key` chỉ kiểm tra **Redis key chứa filter** có tồn tại không. `BF.EXISTS key item` kiểm tra **thành viên xác suất** trong filter. Hai câu hỏi khác nhau; việc filter key tồn tại không tự bảo đảm nó đã nạp đủ phần tử từ database.

## 8. BF.MADD và BF.MEXISTS: thao tác hàng loạt

Khi cần thêm hoặc kiểm tra nhiều ID, có thể giảm round-trip bằng các lệnh nhiều phần tử:

```redis
BF.MADD demo:bf:users "user:103" "user:104" "user:103"
BF.MEXISTS demo:bf:users "user:101" "user:103" "user:999"
```

Phản hồi là **mảng có một phần tử tương ứng với mỗi item**, giữ thứ tự yêu cầu.

Ví dụ với filter ban đầu chứa `user:101`, `user:102`:

```text
BF.MADD user:103 user:104 user:103
→ [1, 1, 0]      # ví dụ khi không có collision với item mới

BF.MEXISTS user:101 user:103 user:999
→ [1, 1, 0]      # user:999 có thể ra 1 do false positive
```

`BF.MADD` không tự loại bỏ member trùng khỏi danh sách tham số; từng vị trí có kết quả riêng. `BF.MEXISTS` cũng không xác nhận chính xác tư cách thành viên.

Nếu filter non-scaling đã đầy, các thao tác thêm có thể trả lỗi; tùy command/client, lỗi có thể được thể hiện ở từng item hoặc cấp lời gọi. Không nên mặc định mọi kết quả đều là integer/boolean hợp lệ mà bỏ qua error.

## 9. BF.INSERT: tạo nếu cần và thêm nhiều item

`BF.INSERT` kết hợp khả năng **cấu hình filter khi chưa tồn tại** với thêm nhiều item:

```redis
BF.INSERT key [CAPACITY capacity] [ERROR error_rate] [EXPANSION expansion] [NOCREATE] [NONSCALING] ITEMS item [item ...]
```

Ví dụ:

```redis
BF.INSERT demo:bf:products CAPACITY 50000 ERROR 0.001 EXPANSION 2 ITEMS "sku-001" "sku-002" "sku-003"
```

Nếu key chưa tồn tại, Redis tạo filter với sức chứa 50.000, tỷ lệ lỗi mục tiêu 0,1% và hệ số mở rộng 2, rồi thêm các phần tử.

`NOCREATE` có nghĩa **không tự tạo filter** khi key không tồn tại:

```redis
BF.INSERT demo:bf:products NOCREATE ITEMS "sku-004"
```

Điều này hữu ích khi muốn ứng dụng thất bại rõ ràng thay vì âm thầm tạo filter mới rỗng sau restart/mất key. Nếu key đã tồn tại, những tham số liên quan đến tạo filter thường **không tự đổi cấu hình filter hiện có**; quản lý schema/capacity cần một kế hoạch độc lập.

## 10. Xác suất dương tính giả: công thức và trực giác

Ký hiệu:

- `m`: số bit trong mảng.
- `n`: số phần tử đã đưa vào (xấp xỉ, với giả định mô hình băm).
- `k`: số vị trí băm được dùng cho mỗi phần tử.
- `p`: xác suất dương tính giả của một truy vấn phần tử **chưa được thêm**, theo mô hình xác suất.

Sau khoảng `n` phần tử được thêm, xác suất một bit bất kỳ vẫn bằng 0 xấp xỉ:

\[
\Pr(\text{bit}=0)\approx e^{-kn/m}
\]

Xác suất một bit đã được bật xấp xỉ `1-e^{-kn/m}`. Khi một giá trị chưa được thêm được kiểm tra ở `k` vị trí, xác suất tất cả vị trí đều đã bật là:

\[
\boxed{p \approx \left(1-e^{-kn/m}\right)^k}
\]

Đây là công thức xấp xỉ với giả định các vị trí băm phân bố đủ tốt; kết quả thực tế phụ thuộc tham số, số phần tử, implementation và cách các giá trị được đưa vào.

### 10.1. Cùng bộ nhớ, thêm quá nhiều phần tử làm tăng lỗi

Nếu `m` và `k` cố định trong một Bloom filter truyền thống, khi `n` tăng:

- Nhiều bit bị bật thành `1` hơn.
- Một phần tử chưa có dễ gặp tất cả bit `1` hơn.
- Xác suất dương tính giả `p` tăng.

Nếu gần như mọi bit đều là `1`, Bloom filter gần như luôn trả dương tính và không còn giúp loại bỏ được bao nhiêu truy vấn database.

### 10.2. Chọn k tối ưu

Với `m` và `n` đã biết, số vị trí băm gần tối ưu là:

\[
k_{\mathrm{opt}}\approx\frac{m}{n}\ln 2
\]

Thêm nhiều hàm băm hơn không phải lúc nào cũng tốt: nếu `k` quá lớn, mỗi lần thêm bật quá nhiều bit, khiến filter nhanh bão hòa. Nếu `k` quá nhỏ, kết quả không sử dụng hết hiệu quả số bit đã cấp phát.

### 10.3. Chọn số bit cho một error_rate mục tiêu

Với số hàm băm gần tối ưu:

\[
\boxed{m\approx-\frac{n\ln p}{(\ln 2)^2}}
\]

Và số bit trên mỗi phần tử:

\[
\frac{m}{n}\approx-\frac{\ln p}{(\ln 2)^2}
\]

Ví dụ các mục tiêu lý thuyết:

| Mục tiêu p | Bits/phần tử (xấp xỉ) | Số lần băm tối ưu (xấp xỉ) |
| --- | ---: | ---: |
| `0.01` = 1% | 9,585 | 7 |
| `0.001` = 0,1% | 14,378 | 10 |
| `0.0001` = 0,01% | 19,170 | 14 |

Đây là dung lượng mảng bit lý tưởng, **không bao gồm** metadata, cấu trúc sub-filter, allocator, Redis key, replication hoặc chi phí phía ứng dụng.

## 11. Ví dụ sizing: một triệu ID

Giả sử cần lọc trước cho `n = 1.000.000` ID và mong đợi `p = 0.01` (1%).

Tính theo công thức:

\[
m\approx 1{,}000{,}000\times 9.585
\approx 9{,}585{,}000\ \text{bit}
\]

Quy đổi:

\[
\frac{9{,}585{,}000}{8}\approx1{,}198{,}125\ \text{byte}
\approx1.14\ \text{MiB}
\]

Giá trị khoảng **1,14 MiB** chỉ là bit-array lý thuyết; Redis thực tế tiêu thụ thêm metadata và bộ nhớ khác. Khi muốn giảm mục tiêu dương tính giả từ 1% xuống 0,1%, nhu cầu bit tăng từ khoảng 9,585 lên 14,378 bit/phần tử, nghĩa là nhiều hơn khoảng 50%.

| Số ID | Mục tiêu error_rate | Dung lượng bit lý thuyết gần đúng |
| ---: | ---: | ---: |
| 10.000 | 1% | ~11,7 KiB |
| 10.000 | 0,1% | ~17,6 KiB |
| 100.000 | 1% | ~117 KiB |
| 1.000.000 | 1% | ~1,14 MiB |
| 1.000.000 | 0,1% | ~1,71 MiB |

**Không dựa vào bảng này để khẳng định Redis sẽ dùng đúng từng đó byte**. Hãy dùng `BF.INFO` và công cụ theo dõi memory để kiểm tra bản Redis, số sub-filter và mức tải thực tế.

### 11.1. Vì sao 1% không có nghĩa “1% câu trả lời 1 là sai”?

`error_rate 0.01` nhắm đến xác suất **một phần tử không thuộc tập vẫn trả dương tính**, không phải xác suất có điều kiện “đã trả 1 thì 99% là phần tử thật”.

Giả sử có 10.000 truy vấn **khác nhau**, trong đó:

- 100 truy vấn kiểm tra phần tử thực sự đã thêm.
- 9.900 truy vấn kiểm tra phần tử chưa được thêm.
- Mục tiêu false positive khoảng 1% trên nhóm chưa có.

Khi đó, ta kỳ vọng gần:

```text
True positive  ≈ 100
False positive ≈ 99  (1% của 9.900)
Tổng kết quả dương tính ≈ 199

Tỷ lệ false positive trong số kết quả dương tính
≈ 99 / 199 ≈ 49,7%
```

Đây là ví dụ **ước lượng thống kê**, không phải số lượng được bảo đảm của một bộ test cụ thể. Nó cho thấy khi tỷ lệ phần tử thực sự có mặt thấp, nhiều kết quả dương tính có thể là sai dù `error_rate` có vẻ rất nhỏ.

### 11.2. Chọn error_rate theo chi phí hệ thống

Một mục tiêu dương tính giả thấp hơn:

- Cần nhiều bit hơn, nhiều memory hơn.
- Thường tăng số lần hash và chi phí thao tác.
- Giảm các lượt phải kiểm tra nguồn dữ liệu do false positive.

Nếu xác minh ở database rất đắt, giảm `p` có thể đáng chi phí. Nếu database tương đối rẻ hoặc filter chỉ là tối ưu phụ, mục tiêu 1% có thể hợp lý. Cần đo **QPS, tỷ lệ ID thật/không thật, chi phí tra cứu DB, memory và latency**, thay vì chọn giá trị thật nhỏ theo cảm tính.

## 12. Scaling, EXPANSION và NONSCALING

Redis Bloom cho phép **scalable Bloom filter**: khi filter hiện tại đạt capacity, Redis có thể tạo một **sub-filter** mới. Truy vấn cần xét các sub-filter liên quan, vì một item cũ có thể nằm trong sub-filter trước.

```mermaid
flowchart LR
    A["Bloom filter key"] --> B["Sub-filter 1: capacity 1000"]
    A --> C["Sub-filter 2: capacity 2000"]
    A --> D["Sub-filter 3: capacity 4000"]
    E["BF.EXISTS item"] --> A
    A --> F["Kiểm tra các lớp cần thiết"]
```

Sơ đồ minh họa `EXPANSION 2`, không biểu diễn chính xác cách Redis phân bố từng bit của engine.

### 12.1. Mặc định auto-scaling

```redis
BF.RESERVE demo:bf:scaling 0.01 1000 EXPANSION 2
```

Đây là filter có sức chứa ban đầu 1.000 phần tử; khi cần mở rộng, sub-filter mới có capacity gấp 2 lần lớp trước. Default `EXPANSION` thường là `2`, nhưng production nên khai tường minh khi đã chọn được sizing.

Số sub-filter tăng gây:

- Thêm metadata và bộ nhớ.
- Tăng công việc kiểm tra hiện diện vì phải xét nhiều lớp.
- Khó dự báo latency nếu liên tục đánh giá thấp lượng item đưa vào.

**Ưu tiên reserve capacity gần với số ID dự kiến** nếu có ước lượng tương đối đáng tin cậy.

### 12.2. NONSCALING: không mở rộng

```redis
BF.RESERVE demo:bf:fixed 0.01 1000 NONSCALING
```

Filter không tự tạo sub-filter mới khi đầy. Khi đã chạm giới hạn, lệnh thêm phần tử mới có thể trả lỗi **filter full**; không thể giả định mọi `BF.ADD` luôn thành công.

Chế độ này hợp lý khi workload có số lượng hữu hạn, mức trần được xác định, và hệ thống có cách xử lý rõ khi không còn chỗ. Không dùng `NONSCALING` rồi **bỏ qua lỗi thêm**, vì ứng dụng có thể trả âm tính cho một ID thật đã lưu ở nguồn nhưng không được đưa vào filter.

### 12.3. Có thể thay capacity/error_rate sau khi tạo không?

`BF.RESERVE` không sửa cấu hình một filter hiện có. Khi chính sách thay đổi đáng kể, có thể:

1. Tạo filter phiên bản mới với thông số mới.
2. Nạp lại các ID từ nguồn dữ liệu đáng tin cậy.
3. Giữ đồng bộ các ghi mới trong lúc backfill, hoặc tạm ngừng dùng đường kiểm tra âm tính để tối ưu.
4. Xác minh hoàn thành và chuyển key logic/cấu hình đọc sang phiên bản mới.
5. Chỉ xóa filter cũ khi đã chắc chắn không còn client phụ thuộc.

Việc tạo filter mới **không tự sao chép** các phần tử từ filter cũ, bởi Bloom filter không lưu danh sách member để liệt kê.

## 13. BF.INFO và BF.CARD: quan sát filter

### 13.1. Thông tin cấu hình

```redis
BF.INFO demo:bf:users
```

Lệnh có thể trả các trường như:

| Trường | Diễn giải |
| --- | --- |
| `Capacity` | Sức chứa được cấu hình/ghi nhận cho filter và các sub-filter |
| `Size` | Bộ nhớ byte mà cấu trúc filter được báo cáo đang chiếm |
| `Number of filters` | Số sub-filter hiện có |
| `Number of items inserted` | Số lần thêm được Redis ghi nhận là item mới |
| `Expansion rate` | Hệ số mở rộng |

Muốn xem riêng một thành phần:

```redis
BF.INFO demo:bf:users CAPACITY
BF.INFO demo:bf:users SIZE
BF.INFO demo:bf:users FILTERS
BF.INFO demo:bf:users ITEMS
BF.INFO demo:bf:users EXPANSION
```

### 13.2. Số item không phải cardinality chính xác của tập nguồn

`BF.INFO ... ITEMS` và `BF.CARD` dựa trên số phần tử được filter **nhận diện là mới khi thêm**. Do false positive, một ID thật chưa từng thêm có thể bị nhận diện là “có thể đã có” và không tăng số đếm.

Vì vậy:

- Không dùng `BF.CARD` để báo cáo số người dùng duy nhất chính xác.
- Không suy `Number of items inserted == row count` của database.
- Không dùng `BF.INFO ... ITEMS` để phát hiện tất cả trường hợp thiếu đồng bộ.

`BF.CARD` có từ RedisBloom 2.4.4; trên một phiên bản cũ, lệnh có thể không hỗ trợ. Khi chỉ cần số lượng chính xác, nguồn dữ liệu chính hoặc Redis Set được duy trì đúng cách thường phù hợp hơn.

## 14. Không được dùng một Bloom filter như Set đầy đủ

| Tiêu chí | Redis Set | Bloom filter |
| --- | --- | --- |
| Lưu phần tử có thể liệt kê lại | Có | **Không** |
| Kiểm tra member | `SISMEMBER` chính xác với Set còn nguyên | `BF.EXISTS` có false positive |
| Kết quả âm tính | Chính xác với Set tại thời điểm đọc | Chính xác về **filter hiện tại** nếu hoạt động đúng |
| Xóa một phần tử | `SREM` | Standard Bloom filter **không có xóa từng item** |
| Đếm chính xác thành viên | `SCARD` | Không có cardinality exact từ filter |
| Bộ nhớ khi rất nhiều ID | Lưu member và overhead | Chủ yếu bit-array và metadata |
| Thích hợp cho | Tập chính xác, union/intersection | Lọc sơ bộ trước thao tác đắt tiền |

**Không có lệnh `BF.DEL item`** trong Redis Bloom filter cơ bản. Nếu cần xóa từng thành viên, có thể cân nhắc **Cuckoo filter** với `CF.DEL` hoặc mô hình Set/chỉ mục khác, nhưng phải hiểu các đặc tính xác suất và rủi ro riêng của lựa chọn đó.

### 14.1. Xóa item ở database sẽ ra sao?

Giả sử `user:101` từng được thêm vào filter và database, sau đó database xóa người dùng:

- Redis Bloom vẫn có thể trả `BF.EXISTS user:101 = 1` vì các bit chưa được tắt.
- Đây là kết quả “đã từng được thêm” còn phù hợp với cấu trúc filter, nhưng **không xác nhận user còn tồn tại trong database**.
- Đường kiểm tra dương tính phải xác minh nguồn, hoặc filter phải được xây lại theo chu kỳ/phiên.

Nếu use case là “đã từng thấy ID này”, giữ dấu vết cũ có thể là đúng. Nếu use case là “ID đang active”, tính không hỗ trợ xóa phải được xử lý ngay từ kiến trúc.

## 15. Tình huống cache penetration: thiết kế luồng đọc

Một hệ thống bán hàng có:

- Database sản phẩm: **nguồn sự thật**.
- Redis cache chi tiết sản phẩm.
- Bloom filter chứa ID của các sản phẩm mà đường đọc muốn tối ưu.

Luồng đọc:

```mermaid
flowchart TD
    A["GET /products/{id}"] --> B{"Bloom filter đã sẵn sàng và đồng bộ?"}
    B -->|"Không chắc"| F["Đọc cache / DB theo luồng chuẩn"]
    B -->|"Có"| C["BF.EXISTS products:bf id"]
    C -->|"0"| D["Không có trong tập ID đã nạp: có thể bỏ DB theo hợp đồng đồng bộ"]
    C -->|"1"| F
    F --> G{"Cache hit?"}
    G -->|"Có"| H["Trả sản phẩm"]
    G -->|"Không"| I["Truy vấn database"]
    I --> J["Trả kết quả thật, có hoặc không"]
```

Luồng này chỉ đúng khi **không có ID thật nào bị bỏ sót khỏi filter** vào thời điểm ứng dụng tin cậy kết quả âm tính. Trong hệ thống ghi liên tục và không thể bảo đảm đó, hãy chọn fallback DB thay vì trả kết quả 404 sai.

### 15.1. Cần đồng bộ bằng cách nào?

Các cách thường gặp:

1. **Khởi tạo từ snapshot nhất quán:** nạp đủ ID hiện có rồi mới bật filter cho đường đọc.
2. **Dual-write có kiểm soát:** cập nhật nguồn và filter; phải xử lý các trường hợp một bước thành công, bước kia thất bại.
3. **Outbox/CDC:** phát các thay đổi đã commit từ nguồn rồi cập nhật filter; chấp nhận độ trễ và chỉ dùng kết quả âm tính khi bảo đảm không bỏ sót thay đổi trong phạm vi yêu cầu.
4. **Tạo phiên filter mới:** backfill và theo dõi ghi mới trong lúc chuyển phiên, chỉ đổi khi đã xác minh không còn khoảng trống.

Redis Bloom filter không tham gia trực tiếp giao dịch của một database SQL chỉ vì hai hệ thống cùng được gọi từ một service Java.

### 15.2. Rủi ro khi commit database trước rồi mới BF.ADD

```text
T0: DB chưa có product:999
T1: DB INSERT product:999 thành công
T2: Client đọc BF.EXISTS product:999 -> 0
T3: API coi product:999 không tồn tại và bỏ qua DB
T4: BF.ADD product:999 mới chạy
```

Ở T2, Bloom filter không “sai” về nội dung của nó, nhưng **ứng dụng sai** nếu coi âm tính là bằng chứng ID không tồn tại trong DB. Khi không có bảo đảm đồng bộ, cần fallback hoặc một giao thức chuyển trạng thái an toàn.

### 15.3. Ghi filter trước khi commit database?

Ghi `BF.ADD` trước khi database commit giảm một số cửa sổ âm tính giả ở tầng ứng dụng, nhưng nếu database sau đó rollback, filter có thể trả dương tính cho ID chưa tồn tại. Điều này thường chỉ làm tăng số lượt tra cứu nguồn nếu đường đọc luôn xác minh dương tính.

Tuy nhiên, cách này **chưa tự bảo đảm mọi ID của database đều được nạp** trong các lỗi mạng, restart, request race hoặc failover; cần một giao thức đồng bộ/đối soát hoàn chỉnh.

## 16. Java: dùng Bloom filter như một cổng tối ưu, không phải nguồn sự thật

Đoạn Java sau dùng các interface nhỏ để giữ ví dụ độc lập với chữ ký Jedis/Lettuce/Spring Data Redis. Một adapter thực tế phải ánh xạ thao tác `BF.EXISTS` sang API được thư viện và Redis server hỗ trợ.

```java
import java.util.Optional;
import java.util.Objects;

public final class ProductLookupService {

    public interface BloomGateway {
        // true: BF.EXISTS = 1; false: BF.EXISTS = 0.
        // Ném exception khi Redis timeout/unavailable.
        boolean mightContain(String filterKey, String id);
    }

    public interface ProductRepository {
        Optional<Product> findById(String id);
    }

    public record Product(String id, String title) {}

    private final BloomGateway bloom;
    private final ProductRepository products;
    private final String filterKey = "products:bf:v3";

    public ProductLookupService(BloomGateway bloom,
                                ProductRepository products) {
        this.bloom = Objects.requireNonNull(bloom);
        this.products = Objects.requireNonNull(products);
    }

    // Bên triển khai chỉ bật true khi filter đã backfill đầy đủ,
    // không bị mất key, và giao thức đồng bộ ghi mới được bảo đảm.
    public Optional<Product> lookup(String id, boolean filterTrusted) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id is required");
        }

        if (!filterTrusted) {
            return products.findById(id);
        }

        try {
            boolean maybePresent = bloom.mightContain(filterKey, id);
            if (!maybePresent) {
                // Chỉ bỏ DB khi có bảo đảm tính đầy đủ của filter.
                return Optional.empty();
            }
        } catch (RuntimeException redisFailure) {
            // Filter chỉ là tối ưu: khi lỗi, hỏi nguồn chính xác.
            return products.findById(id);
        }

        // Positive chỉ là "có thể có".
        return products.findById(id);
    }
}
```

**Đây là ví dụ về quyết định truy vấn**, không tự triển khai giao thức xác nhận filter đã đồng bộ. Biến `filterTrusted` không nên do người dùng API truyền tùy ý; nó phải bắt nguồn từ trạng thái được hệ thống quản lý và kiểm chứng.

Các điểm cần lưu ý:

- Nếu không biết filter còn nguyên vẹn, hãy **fallback về database**.
- Khi nhận `BF.EXISTS = 1`, vẫn đọc dữ liệu chuẩn nếu cần câu trả lời chính xác.
- Khi nhận `BF.EXISTS = 0`, chỉ bỏ DB khi chắc chắn filter phản ánh đầy đủ các ID có thể tồn tại.
- Lỗi Redis, timeout hoặc key không tồn tại không được tùy tiện biến thành “không có sản phẩm”.
- Không dùng Bloom filter để thay unique constraint của bảng sản phẩm/tài khoản.

### 16.1. Chuẩn hóa ID trước khi thêm và kiểm tra

Trong các ứng dụng thực tế, `"USER:001"`, `"user:001"`, `" user:001 "` có thể là ba chuỗi khác nhau. Bloom filter băm bytes của item; nếu thêm dạng này nhưng kiểm tra dạng khác, kết quả âm tính có thể xuất hiện dù ứng dụng coi chúng là một người dùng.

Hãy định nghĩa một cách canonicalization **duy nhất**:

```java
import java.util.Locale;

public final class UserIdCodec {
    public static String canonical(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("missing user id");
        }
        String id = raw.strip().toLowerCase(Locale.ROOT);
        if (id.isEmpty()) {
            throw new IllegalArgumentException("empty user id");
        }
        return "user:" + id;
    }
}
```

Đây chỉ là quy tắc minh họa, **không áp dụng tùy tiện** với ID phân biệt hoa/thường, email quốc tế hóa, Unicode hoặc thông tin nhạy cảm. Với từng loại dữ liệu, việc chuẩn hóa phải giống nhau ở đường ghi và đường đọc, và có version/migration nếu thay đổi quy tắc.

### 16.2. Thêm dữ liệu trong Java

Adapter có thể cung cấp:

```java
interface BloomWriter {
    // BF.ADD filterKey item
    boolean add(String filterKey, String item);
}
```

Giá trị boolean của `add` biểu diễn kết quả “được filter ghi nhận là mới” chứ **không xác nhận ứng dụng đã insert database thành công**. Không dùng `false` để từ chối một giao dịch vì nghĩ ID chắc chắn trùng.

## 17. Nhiều request đồng thời, retry và idempotency

### 17.1. BF.ADD là thao tác Redis nhưng không thay uniqueness

Hai client có thể cùng kiểm tra một ID mới:

```text
Client A: BF.EXISTS id = 0
Client B: BF.EXISTS id = 0
Client A: INSERT row id
Client B: INSERT row id
```

Filter không khóa ID hoặc tạo transaction giữa Redis và database. Nếu ID phải duy nhất, **database unique constraint hoặc cơ chế đồng bộ chính xác** vẫn quyết định request nào được chấp nhận.

### 17.2. Retry BF.ADD sau timeout

Nếu `BF.ADD` đã chạy nhưng response mất, client có thể retry:

- Nếu bit đã được bật trước, lần retry thường trả `0`.
- Trạng thái filter cuối thường vẫn biểu thị “có thể có” cho item đó.
- Nhưng caller **không được suy** từ `0` rằng lần gửi đầu chắc chắn đã thành công do có khả năng false positive.

Với filter dùng như tối ưu, retry có thể chấp nhận hơn so với một phép tăng số không idempotent, nhưng vẫn phải có chính sách lỗi rõ ràng cho non-scaling full, thiếu filter và cập nhật source.

### 17.3. Dedupe sự kiện cần độ chính xác mạnh

Một consumer muốn xử lý mỗi `eventId` đúng một lần:

```text
if BF.EXISTS seenEvents eventId == 1:
    skipEvent()
else:
    processEvent()
    BF.ADD seenEvents eventId
```

**Mẫu này không phù hợp để bảo đảm exactly-once**:

- False positive khiến sự kiện **chưa xử lý** bị bỏ qua.
- Consumer có thể chết sau `processEvent()` nhưng trước `BF.ADD`, dẫn đến xử lý lại.
- Hai consumer có thể cùng thấy `0` trước khi bất kỳ ai thêm.

Nên dùng bảng ID sự kiện, unique key, transaction/outbox hoặc workflow có acknowledgment/idempotency đúng yêu cầu. Bloom filter có thể **giảm tải tra cứu chính xác** nhưng không làm thay phần bảo đảm.

## 18. TTL, restart, replication và việc mất filter

Bloom filter tồn tại dưới một Redis key với vòng đời Redis:

```redis
EXPIRE demo:bf:users 3600
TTL demo:bf:users
```

Khi key hết hạn, **toàn bộ filter biến mất**, không phải mỗi item tự hết hạn một giờ kể từ khi thêm. Bloom filter cơ bản không cung cấp thao tác xóa/expire riêng từng member.

Các rủi ro:

1. **Expired/missing filter:** `BF.EXISTS` trên key không tồn tại có thể trả `0`; không được coi đó là bằng chứng database không có ID.
2. **Eviction:** nếu Redis dùng chính sách loại key khi thiếu bộ nhớ, filter có thể mất trước khi ứng dụng kịp phát hiện.
3. **Restart/restore:** nếu không có persistence hoặc snapshot mới thiếu một số cập nhật, filter được phục hồi có thể không còn phản ánh tập nguồn.
4. **Replica lag/failover:** bản sao có thể chưa thấy một `BF.ADD` mới; điều này gây ra âm tính sai ở tầng ứng dụng nếu bạn dựa hoàn toàn vào replica.
5. **Xây lại filter:** việc nạp dữ liệu kéo dài nhiều phút/giờ tạo giai đoạn filter **chưa đầy đủ**.

### 18.1. Chiến lược key theo phiên bản

```text
products:bf:v3     (đang phục vụ, đã kiểm chứng)
products:bf:v4     (đang xây từ snapshot + cập nhật mới)

Read path:
  chỉ đọc v3 trong thời gian v4 chưa hoàn chỉnh

Sau khi v4 được xác nhận:
  đổi cấu hình đọc sang v4
  theo dõi lỗi và dừng sử dụng v3 theo kế hoạch
```

Cách này giúp tránh khoảng trống mà ứng dụng đọc một filter mới **chưa nạp đủ ID**. Cần đảm bảo các ghi phát sinh trong quá trình backfill không bị bỏ sót; chỉ “copy lại một lần” mà không theo dõi delta có thể không đủ.

### 18.2. Bloom filter không chứa dữ liệu để rebuild ngược

Nếu muốn tạo filter mới với capacity lớn hơn, bạn phải lấy ID từ **database hoặc nguồn danh sách chính xác**. Không thể gọi một lệnh Bloom để liệt kê toàn bộ member ban đầu như `SMEMBERS` trên Redis Set.

Redis có `BF.SCANDUMP` và `BF.LOADCHUNK` phục vụ sao lưu/khôi phục biểu diễn filter theo chunk, nhưng đây không phải phép xuất thành viên nguyên văn; phải dùng cẩn thận và giữ tính nhất quán của toàn bộ dữ liệu chunk.

## 19. Giám sát và kiểm tra thực nghiệm dương tính giả

### 19.1. Metric nên có

| Metric | Mục đích |
| --- | --- |
| Số lần gọi `BF.EXISTS` / `BF.MEXISTS` | Biết tải kiểm tra |
| Tỷ lệ trả `0` | Ước tính phần truy vấn DB có thể được tránh |
| Tỷ lệ trả `1` nhưng DB không có | Ước lượng false positive trên các query có xác minh |
| Số sub-filter từ `BF.INFO` | Phát hiện scaling nhiều lớp |
| Kích thước `SIZE` và `ITEMS` | Theo dõi cấp phát và số item được nhận diện mới |
| Key có tồn tại/filter có sẵn sàng không | Tránh dùng trạng thái chưa backfill |
| Độ trễ Redis và DB | Chứng minh filter thực sự có lợi |
| Lỗi add/full/timeout | Phát hiện filter bị mất đồng bộ với nguồn |

Đừng coi **tỷ lệ trả 1** là false-positive rate: trong đó có cả thành viên thực sự tồn tại. Muốn ước lượng FPR thực tế, cần có bộ mẫu **được biết chắc chắn không thuộc tập**, hoặc xác minh với nguồn chính và hiểu thiên lệch lấy mẫu.

### 19.2. Kiểm thử dương tính giả bằng dữ liệu xác định

Quy trình kiểm thử:

1. Tạo một filter thử nghiệm với `BF.RESERVE` và capacity phù hợp.
2. Tạo `N` ID duy nhất thuộc tập A; thêm chúng bằng `BF.MADD` theo batch.
3. Đảm bảo các lệnh thêm không trả lỗi và filter không mất key.
4. Kiểm tra ngẫu nhiên các ID thuộc A: `BF.EXISTS` phải trả `1`.
5. Tạo một tập B các ID **chắc chắn không trùng** A.
6. Gọi `BF.MEXISTS` trên B và đếm số lần trả `1`.
7. Ước lượng `false_positive_rate = false_positive_count / |B|`.

Ví dụ giả định:

```text
N = 100000 item đã nạp
B = 100000 item chắc chắn chưa nạp
Số dương tính trên B = 923

Observed FPR = 923 / 100000 = 0.00923 = 0,923%
```

Đây là kết quả **minh họa**, không phải số đo thật của server. Đừng viết test yêu cầu đúng 1.000 false positive trên 100.000 truy vấn vì kết quả mang tính xác suất và phụ thuộc dữ liệu/hàm băm.

### 19.3. Một số bài test quan trọng

- **Không false negative ở mức filter:** mọi item đã thêm thành công đều phải được tìm thấy trên filter nguyên vẹn.
- **Đúng chuẩn hóa:** cùng ID được encode giống nhau khi add và exists.
- **Trạng thái mất filter:** app không trả 404 sai khi `EXISTS filterKey = 0`.
- **Backfill chưa xong:** cổng đọc không dùng âm tính để bỏ DB.
- **Non-scaling full:** lỗi thêm được xử lý, không bỏ qua im lặng.
- **Scaling:** `BF.INFO FILTERS` tăng khi số item vượt capacity.
- **Retry/concurrency:** không dùng kết quả dương tính làm unique constraint.
- **TTL/restart:** tái tạo/recovery không khiến app coi filter rỗng là dữ liệu nguồn rỗng.

### 19.4. Đừng “đo” xác suất bằng một ID lặp lại

Không thực hiện:

```text
repeat 10000 times:
    BF.EXISTS filter "the-same-missing-id"
```

rồi lấy tỷ lệ trả `1` để ước lượng FPR. Với một filter không đổi, cùng ID tạo cùng các vị trí hash và kết quả thường giống nhau qua tất cả lượt. Hãy dùng **nhiều giá trị không có thật, độc lập và khác nhau**.

## 20. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Coi `BF.EXISTS = 1` là có thật trong DB | Từ chối/cho phép sai do false positive | Xác minh với nguồn chính xác |
| Coi `BF.EXISTS = 0` trên key mất là DB rỗng | Âm tính giả ở mức ứng dụng | Kiểm tra filter readiness và fallback |
| Hiểu `0.01` là 0,01% | Chọn sai xác suất 100 lần | `0.01` = 1%; `0.0001` = 0,01% |
| Coi `capacity` là byte | Ước lượng bộ nhớ sai | Capacity là số item dự kiến |
| Gọi `BF.ADD` mặc định cho filter lớn | Nhiều sub-filter, tốn tài nguyên | `BF.RESERVE` sizing đúng |
| Xem `BF.ADD = 0` là ID đã tồn tại | False positive dẫn tới bỏ sót insert hợp lệ | Dùng DB unique constraint |
| Dùng Bloom filter làm dữ liệu thành viên chính | Không thể liệt kê/xóa chính xác | Dùng Redis Set/DB |
| Dùng filter cho exactly-once event processing | Bỏ sót event và race | Event ID + idempotency chính xác |
| Thêm DB thành công nhưng BF.ADD bị lỗi | Filter thiếu ID nguồn | Đồng bộ/đối soát, không tin âm tính |
| Đọc replica lag để kết luận âm tính | Bỏ sót ghi vừa xảy ra | Chính sách nhất quán hoặc fallback |
| Đổi cách chuẩn hóa ID giữa add và exists | Cùng entity thành hai chuỗi hash khác | Dùng chung codec/version |
| Tăng `error_rate` để giảm memory mà không đo | Nhiều DB lookup không cần thiết | Tuning theo workload |
| Suy `BF.CARD` là số user exact | Báo cáo thống kê sai | Dùng nguồn dữ liệu chính |
| Chạy thử trên key production bằng `DEL` | Mất filter, ảnh hưởng truy vấn | Chỉ dùng key demo/cô lập |
| Không theo dõi `BF.INFO FILTERS` | Scaling nhiều lớp, latency tăng | Cảnh báo và resize qua rebuild |

## 21. Bài tập thực hành

### Bài 1 — Phân tích kết quả BF.EXISTS

Một filter trả:

```text
BF.EXISTS userFilter user:100 -> 1
BF.EXISTS userFilter user:999 -> 0
```

**Câu hỏi:** Có thể kết luận chắc chắn `user:100` đang ở database không?

**Đáp án:** Không. `1` chỉ cho biết *có thể* đã được thêm. `0` cho biết `user:999` chưa được thêm vào filter hiện tại; để suy ra database không có user cần bảo đảm filter sẵn sàng và đồng bộ đầy đủ.

### Bài 2 — error_rate

Ứng dụng yêu cầu false-positive target 0,1% và dự kiến 500.000 ID. Viết lệnh tạo filter.

**Đáp án:**

```redis
BF.RESERVE exam:bf:users 0.001 500000
```

### Bài 3 — Tính dung lượng bit

Tính gần đúng mảng bit cần cho 100.000 ID ở mục tiêu 1%.

**Gợi ý đáp án:** `100000 × 9.585 ≈ 958500 bit`, tương đương khoảng `119812.5 byte ≈ 117 KiB`, chưa gồm overhead.

### Bài 4 — Đọc phản hồi BF.ADD

`BF.ADD key "A"` trả `0`. Có thể chắc chắn `"A"` đã từng được thêm trước đó không?

**Đáp án:** Không. Có thể đó là kết quả dương tính giả từ các bit đã được bật bởi những item khác.

### Bài 5 — Non-scaling

Filter `NONSCALING` có capacity 1.000 và đã đầy. Ứng dụng bỏ qua lỗi `BF.ADD` nhưng vẫn thêm bản ghi mới vào database. Rủi ro?

**Đáp án:** Một bản ghi thật không được thêm vào filter; `BF.EXISTS` có thể trả `0`, gây âm tính sai so với DB nếu ứng dụng tin filter. Cần xử lý lỗi và fallback/rebuild trước khi dùng âm tính.

### Bài 6 — Retention và xóa

Một người dùng bị xóa khỏi DB. Có thể gọi `BF.DEL userId` để xóa khỏi Bloom filter cơ bản không?

**Đáp án:** Không. Bloom filter chuẩn không hỗ trợ xóa từng member. Cần thiết kế lại vòng đời filter, xây lại theo phiên hoặc chọn cấu trúc hỗ trợ xóa/đếm chính xác.

### Bài 7 — Cache penetration

Nếu 90% request hỏi ID chưa tồn tại và filter đã được đồng bộ đầy đủ, lý do filter hữu ích là gì?

**Đáp án:** Phần lớn request chưa có sẽ trả âm tính, giúp tránh nhiều lượt truy vấn DB. Một số request chưa có vẫn trả dương tính giả và phải tra DB; không nên coi đó là lỗi chính xác của nguồn dữ liệu.

### Bài 8 — Dedupe

Tại sao `BF.EXISTS seenEvents event-1` không thể là điều kiện duy nhất để quyết định bỏ qua message?

**Đáp án:** False positive có thể bỏ sót message chưa xử lý, đồng thời race/timeout làm phát sinh xử lý lặp. Cần kho idempotency chính xác hoặc transaction phù hợp.

### Bài 9 — Xác suất và base rate

Trong 10.000 truy vấn có 100 item thật và 9.900 item không có, nếu filter có FPR 1% thì kỳ vọng khoảng bao nhiêu false positive?

**Đáp án:** Khoảng `99`, tức 1% của 9.900 item không có. Không phải 1% của mọi kết quả dương tính và cũng không phải số lượng luôn đúng trong một lần chạy.

### Bài 10 — Key bị expire

Filter đã được backfill nhưng có TTL và vừa hết hạn. `BF.EXISTS` trên key không tồn tại trả `0`. Có được coi đây là một kết quả âm tính hợp lệ của database không?

**Đáp án:** Không. Filter key bị mất, trạng thái readiness phải bị hủy; ứng dụng cần fallback sang DB hoặc xây lại trước khi tin kết quả âm tính.

### Bài 11 — Scaling

Một filter có capacity khởi đầu 1.000 và `EXPANSION 2`. Vì sao có thể xuất hiện nhiều sub-filter?

**Đáp án:** Khi capacity khởi đầu được dùng hết, Redis tạo lớp mới, ví dụ capacity 2.000, rồi các lớp tiếp theo khi cần. Kết quả tra cứu phải xét nhiều lớp; do đó số lớp lớn làm tăng chi phí và nên được giám sát bằng `BF.INFO`.

### Bài 12 — Kiểm thử FPR

Bạn thêm 10.000 ID khác nhau vào filter. Sau đó truy vấn 10.000 lần với **cùng một ID chưa từng thêm** và nhận `1` ở mọi lần. Có nghĩa FPR là 100% không?

**Đáp án:** Không. Đó có thể là một ID bị dương tính giả cố định. Muốn ước lượng FPR phải kiểm tra nhiều ID mới, khác nhau, chắc chắn không nằm trong tập và hiểu sai số thống kê.

## 22. Checklist trước khi dùng Bloom filter trong production

- [ ] Server hỗ trợ Redis Bloom và các lệnh `BF.*` cần dùng.
- [ ] Đã phân biệt tập dữ liệu nguồn với cấu trúc xác suất; filter không phải nguồn sự thật.
- [ ] Đã chọn `error_rate` dưới dạng xác suất (ví dụ `0.001` = 0,1%) và `capacity` theo lượng ID dự kiến.
- [ ] Đã ước lượng bit-array, overhead, số sub-filter và chi phí kiểm tra trong quá trình scaling.
- [ ] Đã quyết định khi nào dùng `EXPANSION`, `NONSCALING` và xử lý lỗi đầy.
- [ ] Không coi `BF.EXISTS = 1` hoặc `BF.ADD = 0` là chứng cứ chính xác về ID tồn tại.
- [ ] Chỉ coi âm tính là đáng tin cậy với **filter sẵn sàng, nguyên vẹn và đồng bộ đầy đủ** theo hợp đồng hệ thống.
- [ ] Có chính sách fallback DB khi Redis lỗi, filter key biến mất hoặc backfill chưa hoàn tất.
- [ ] Có cách chuẩn hóa ID/bytes giống nhau ở cả đường ghi và đọc.
- [ ] Đã thiết kế quá trình nạp ban đầu, cập nhật nguồn, retry, failover và rebuild bằng key theo phiên.
- [ ] Không dùng Bloom filter một mình cho unique constraint, thanh toán, cấp quyền hoặc exactly-once.
- [ ] Đã hiểu Bloom filter cơ bản không liệt kê hoặc xóa thành viên theo ID.
- [ ] Đã xét TTL/eviction của **toàn filter key**, không có TTL riêng cho từng item.
- [ ] Đã theo dõi `BF.INFO`, false positive thực nghiệm, tỷ lệ bỏ DB và độ trễ.
- [ ] Đã kiểm thử dữ liệu thiếu, key mất, scaling, non-scaling full, restart, replica lag và các request đồng thời.
- [ ] Nếu mục tiêu là đếm chính xác hoặc tìm kiếm theo giá trị, đã cân nhắc Redis Set/DB/cấu trúc khác.

**Kết luận:** Bloom filter là **bộ lọc thành viên theo xác suất** giúp tiết kiệm bộ nhớ và tránh nhiều lần truy vấn nguồn dữ liệu đắt tiền. Nó có câu trả lời bất đối xứng: **âm tính chắc chắn đối với những gì chưa từng thêm vào filter còn nguyên vẹn**, còn dương tính chỉ có nghĩa **có thể tồn tại**, với xác suất dương tính giả do cấu hình và số phần tử quyết định. Trong Redis, hãy chọn `BF.RESERVE` theo capacity và error rate, sử dụng `BF.ADD`/`BF.EXISTS` đúng nghĩa, và luôn thiết kế đường fallback/đối soát để filter không bao giờ thay thế sự chính xác mà nghiệp vụ cần.

## Tài liệu tham khảo

- [Redis — Bloom filter: nguyên lý, use case, lệnh thao tác](https://redis.io/docs/latest/develop/data-types/probabilistic/bloom-filter/)
- [Redis — BF.RESERVE: error rate, capacity, scaling và công thức bộ nhớ](https://redis.io/docs/latest/commands/bf.reserve/)
- [Redis — BF.ADD: kết quả thêm và khả năng dương tính giả](https://redis.io/docs/latest/commands/bf.add/)
- [Redis — BF.EXISTS: kiểm tra thành viên](https://redis.io/docs/latest/commands/bf.exists/)
- [Redis — BF.MADD và BF.MEXISTS: thao tác hàng loạt](https://redis.io/docs/latest/commands/bf.madd/)
- [Redis — BF.INSERT: tạo filter nếu cần](https://redis.io/docs/latest/commands/bf.insert/)
- [Redis — BF.INFO: thống kê capacity, memory và số filter](https://redis.io/docs/latest/commands/bf.info/)
- [Redis — BF.CARD: số item được nhận diện mới, không phải cardinality chính xác](https://redis.io/docs/latest/commands/bf.card/)
- [Redis — cấu hình probabilistic data types](https://redis.io/docs/latest/develop/data-types/probabilistic/configuration/)
