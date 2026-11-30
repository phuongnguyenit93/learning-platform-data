# Chi phí cố định, chi phí mỗi đơn vị và lợi ích của xử lý theo lô

Mỗi lần một hệ thống thực hiện công việc thường phải trả một phần chi phí khởi động hoặc điều phối, dù khối lượng dữ liệu rất nhỏ. Ví dụ, gửi một request qua mạng cần tạo request, đi qua stack giao thức và chờ phản hồi; ghi một bản ghi vào cơ sở dữ liệu có thể cần kiểm tra, tạo transaction và commit; đọc một block có thể cần lập lịch I/O và truy cập thiết bị. Khi thực hiện từng đơn vị riêng lẻ, phần chi phí chung này lặp lại nhiều lần.

**Xử lý theo lô** (*batch processing*) gom nhiều đơn vị công việc vào một lần xử lý để chia sẻ chi phí chung. Bài học này phân tích mối quan hệ giữa **chi phí cố định**, **chi phí biến đổi trên mỗi đơn vị** và **kích thước lô**, từ đó giải thích khi nào batching cải thiện hiệu năng và khi nào nó làm tăng độ trễ hoặc tiêu thụ tài nguyên.

Bài học thuộc chương **Hiệu năng** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Nội dung kết nối chi phí system call, truyền dữ liệu mạng, cache, I/O, transaction và thông lượng để giúp người học đánh giá hiệu năng của một hệ thống thay vì chỉ nhìn thời gian của một thao tác đơn lẻ.

Sau bài này, bạn có thể:

- Phân biệt chi phí cố định, chi phí biến đổi và chi phí trung bình trên mỗi đơn vị.
- Dùng mô hình chi phí để giải thích hiệu quả của việc gom nhiều đơn vị vào một lô.
- Tính chi phí trung bình và điểm hòa vốn của batching.
- Phân biệt throughput, latency và thời gian chờ để hình thành lô.
- Nhận diện lợi ích và giới hạn của batching trong mạng, lưu trữ và cơ sở dữ liệu.
- Chọn kích thước lô dựa trên cả số lượng, dung lượng và thời gian chờ.
- Thiết kế cơ chế flush, backpressure, retry và xử lý lỗi cho hệ thống batch.
- Đo lường để xác định batching có thực sự cải thiện hiệu năng hay không.

## 1. Hai thành phần chính của chi phí xử lý

Khi hệ thống xử lý một công việc, tổng chi phí thường gồm phần phải trả cho mỗi lần bắt đầu xử lý và phần tăng theo số đơn vị dữ liệu.

### 1.1. Chi phí cố định

**Chi phí cố định** (*fixed cost* hoặc per-batch overhead) là chi phí phát sinh một lần cho một lần gọi, một transaction, một lần truyền hoặc một lô, tương đối ít phụ thuộc vào số đơn vị bên trong lô trong một phạm vi hoạt động nhất định.

Ví dụ:

- Thiết lập hoặc lấy một kết nối.
- Chi phí gọi system call và chuyển giữa user mode/kernel mode.
- Đóng gói header giao thức, gửi request và chờ một lượt round trip.
- Khởi tạo transaction, lấy lock hoặc commit.
- Lập lịch một thao tác I/O.
- Tạo metadata hoặc mở một file.

Chi phí cố định không có nghĩa luôn bất biến trong mọi điều kiện. Một request lớn hơn có thể cần nhiều lần cấp phát hoặc nhiều packet; transaction lớn có thể giữ lock lâu hơn. Mô hình gọi là “cố định” vì ta xem phần này gần như không đổi khi thay đổi số đơn vị trong một lô ở vùng đang phân tích.

Trong bài này, “chi phí cố định” được hiểu là overhead cho mỗi lần gọi hoặc mỗi batch trong mô hình hiệu năng. Nó khác với cách dùng thuật ngữ fixed cost trong kế toán, nơi chi phí cố định có thể là tiền thuê máy chủ hoặc thiết bị trong một khoảng thời gian, không phụ thuộc trực tiếp vào số record được xử lý.

### 1.2. Chi phí biến đổi trên mỗi đơn vị

**Chi phí biến đổi** (*variable cost*) là phần tăng theo số lượng đơn vị được xử lý. Nếu mỗi bản ghi cần kiểm tra, chuyển đổi và ghi một lượng dữ liệu tương tự nhau, chi phí này thường có thể xấp xỉ bằng một mức chi phí trên mỗi bản ghi.

Ví dụ:

- CPU cycles để kiểm tra và biến đổi một record.
- Số byte phải sao chép hoặc truyền.
- Công việc mã hóa, giải mã hoặc nén dữ liệu.
- Cập nhật một mục index hoặc một phần dữ liệu.
- Tính toán kết quả cho từng phần tử.

Chi phí biến đổi trên mỗi đơn vị có thể khác nhau giữa các loại dữ liệu. Một record nhỏ và một record lớn không nhất thiết có cùng chi phí; vì vậy, trong nhiều hệ thống cần đo theo byte, theo loại thao tác hoặc theo độ phức tạp chứ không chỉ theo số record.

### 1.3. Mô hình tổng chi phí

Giả sử:

- F là chi phí cố định cho một lần xử lý hoặc một batch.
- v là chi phí biến đổi trung bình cho mỗi đơn vị.
- n là số đơn vị được xử lý.

Mô hình tuyến tính đơn giản:

$$
C(n) = F + n v
$$

Chi phí trung bình trên mỗi đơn vị:

$$
\bar{C}(n) = \frac{C(n)}{n} = \frac{F}{n} + v
$$

Khi n tăng, phần F/n được chia cho nhiều đơn vị hơn. Chi phí biến đổi v vẫn còn; batching không loại bỏ công việc thực sự cần làm cho từng đơn vị.

### 1.4. Ví dụ trực quan

Giả sử mỗi lần gọi một dịch vụ có overhead 10 ms, còn xử lý mỗi record tốn 1 ms:

| Số record trong lô | Chi phí cố định | Chi phí xử lý record | Tổng chi phí | Trung bình mỗi record |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 10 ms | 1 ms | 11 ms | 11 ms |
| 2 | 10 ms | 2 ms | 12 ms | 6 ms |
| 5 | 10 ms | 5 ms | 15 ms | 3 ms |
| 10 | 10 ms | 10 ms | 20 ms | 2 ms |
| 100 | 10 ms | 100 ms | 110 ms | 1,1 ms |

Chi phí trung bình giảm dần về gần 1 ms, tức phần chi phí biến đổi mỗi record. Tổng chi phí vẫn tăng theo số record; điều được cải thiện là chi phí phải trả cho từng record.

## 2. Vì sao xử lý từng đơn vị có thể tốn kém?

Nhiều hệ thống có các ranh giới thực thi hoặc giao tiếp. Mỗi lần vượt qua ranh giới có thể kéo theo chi phí thiết lập, xác thực, chuyển ngữ cảnh, lập lịch, đóng gói hoặc đồng bộ.

### 2.1. Chi phí gọi hệ điều hành

Ứng dụng thường gọi system call để đọc/ghi file, gửi dữ liệu socket hoặc tương tác với thiết bị. Mỗi lần gọi có thể cần chuyển từ user mode vào kernel mode, kiểm tra tham số, cập nhật trạng thái và quay lại user mode.

Nếu chương trình ghi từng byte hoặc từng record nhỏ bằng nhiều lần gọi, overhead của mỗi lần gọi có thể chiếm phần đáng kể. Gom nhiều byte vào một buffer rồi ghi một lần có thể giảm số lần system call.

### 2.2. Chi phí giao tiếp qua mạng

Một request qua mạng có thể phải chịu:

- Tạo request và serialize dữ liệu.
- Xử lý socket và giao thức.
- Chi phí round trip và chờ phản hồi.
- Xác thực, định tuyến, logging và xử lý ở server.

Nếu gửi 100 request nhỏ riêng biệt, hệ thống có thể lặp lại phần điều phối 100 lần. Một API bulk gửi 100 mục trong một request có thể chia sẻ phần chi phí chung này.

Batching không xóa độ trễ truyền mạng hay công việc xử lý payload. Nó giảm số lần phải thực hiện các bước chung và có thể tăng hiệu quả sử dụng kết nối.

### 2.3. Chi phí transaction và lưu trữ

Trong cơ sở dữ liệu, một transaction có thể cần bắt đầu, kiểm tra ràng buộc, lấy lock, ghi log và commit. Nếu mỗi record là một transaction riêng, phần chi phí commit và đồng bộ log lặp lại nhiều lần.

Gom nhiều record vào một transaction có thể giảm số lần commit và tận dụng group commit. Tuy nhiên, transaction lớn hơn có thể giữ lock lâu hơn, tăng lượng log chưa checkpoint và làm rollback tốn kém hơn.

### 2.4. Chi phí điều phối có thể lớn hơn chi phí công việc

Với tác vụ rất nhỏ, phần tính toán thực tế có thể chỉ mất vài microsecond trong khi phần gọi API, đồng bộ hoặc round trip lớn hơn nhiều. Đây là tình huống batching thường có lợi nhất.

Nếu mỗi đơn vị vốn đã cần một phép tính rất nặng, phần chi phí cố định có thể nhỏ so với phần biến đổi. Khi đó, batching vẫn có thể cải thiện thông lượng nhờ locality hoặc vectorization, nhưng mức giảm chi phí trung bình do amortization sẽ ít hơn.

## 3. Amortization: chia sẻ chi phí cố định

**Amortization** là phân bổ một khoản chi phí chung cho nhiều đơn vị sử dụng nó. Khi gom n đơn vị vào một batch, mỗi đơn vị chịu trung bình F/n chi phí cố định.

### 3.1. So sánh một lần xử lý với nhiều lần xử lý

Nếu xử lý từng đơn vị riêng, tổng chi phí cho n đơn vị theo mô hình là:

$$
C_{single}(n) = n(F_s + v_s)
$$

Nếu xử lý chung một batch:

$$
C_{batch}(n) = F_b + n v_b
$$

Trong đó F_s và v_s là chi phí của cách xử lý từng đơn vị; F_b và v_b là chi phí cố định và chi phí biến đổi khi xử lý batch. Hai mức v có thể khác nhau nếu batching giúp tối ưu vòng lặp, truy cập bộ nhớ hoặc xử lý vector.

Chi phí trung bình:

$$
\bar{C}_{single} = F_s + v_s
$$

$$
\bar{C}_{batch}(n) = \frac{F_b}{n} + v_b
$$

Batching có lợi theo mô hình chi phí khi:

$$
\frac{F_b}{n} + v_b < F_s + v_s
$$

Nếu F_b dương và phần chi phí biến đổi của batch thấp hơn cách làm riêng, có thể tính ngưỡng n để batch bắt đầu rẻ hơn. Nhưng mô hình này chỉ so sánh chi phí trong điều kiện giả định; còn phải tính độ trễ chờ gom batch và giới hạn tài nguyên.

Khi mẫu số dương, điều kiện có thể viết thành:

$$
n > \frac{F_b}{F_s + v_s - v_b}
$$

Nếu F_s + v_s - v_b không dương, batch không có chi phí trung bình thấp hơn cách xử lý riêng theo mô hình này, dù tăng n bao nhiêu. Trong trường hợp đó, cần giảm v_b, giảm F_b hoặc thay đổi cách triển khai trước khi chỉ tăng batch size.

### 3.2. Ví dụ tính điểm hòa vốn

Giả sử:

- Mỗi request riêng chịu 2 ms overhead và 0,2 ms xử lý một record.
- Một batch chịu 3 ms overhead và 0,2 ms xử lý cho mỗi record.

Với cách gửi riêng:

$$
\bar{C}_{single} = 2 + 0,2 = 2,2\text{ ms/record}
$$

Với batch n record:

$$
\bar{C}_{batch}(n) = \frac{3}{n} + 0,2
$$

Batch có chi phí trung bình thấp hơn khi:

$$
\frac{3}{n} + 0,2 < 2,2
$$

$$
n > 1,5
$$

Vì n là số nguyên, batch từ 2 record trở lên đã có lợi theo mô hình đơn giản này. Với n = 100:

$$
\bar{C}_{batch}(100) = 0,03 + 0,2 = 0,23\text{ ms/record}
$$

Tổng chi phí batch là 23 ms cho 100 record. Nếu xử lý 100 request riêng tuần tự, tổng theo cùng giả định là 220 ms. Đây là so sánh chi phí tuần tự lý tưởng hóa; nếu hệ thống gửi các request riêng song song, thời gian hoàn tất theo đồng hồ có thể khác, nhưng vẫn có thể phát sinh nhiều overhead, kết nối và áp lực điều phối hơn.

### 3.3. Khi batching không có lợi

Batching có thể không cải thiện chi phí nếu:

- F vốn rất nhỏ so với v.
- Batch làm v tăng do xử lý phức tạp, copy thêm hoặc truy cập bộ nhớ kém locality.
- Phải cấp phát buffer lớn hoặc serialize/deserialize thêm một lớp.
- Batch làm tăng lock contention, retry hoặc chi phí rollback.
- Dịch vụ có thể xử lý request riêng song song rất hiệu quả.
- Batch lớn vượt giới hạn payload, transaction hoặc thiết bị.

Do đó, công thức là công cụ ước lượng và đặt giả thuyết. Phải đo hệ thống thật để xác nhận.

## 4. Lợi ích hiệu năng của batching

Batching có thể đem lại nhiều lợi ích cùng lúc. Không phải hệ thống nào cũng nhận đủ mọi lợi ích; mức cải thiện phụ thuộc workload, giao thức và phần cứng.

### 4.1. Giảm số lần thực hiện chi phí cố định

Một lần gửi bulk, một transaction cho nhiều record hoặc một lần ghi buffer lớn có thể chia sẻ chi phí gọi API, thiết lập, xác thực, logging và commit.

### 4.2. Tăng throughput

**Throughput** là lượng công việc hoàn tất trong một đơn vị thời gian, ví dụ record/giây, request/giây hoặc MB/giây. Khi giảm overhead trên mỗi record, hệ thống có thể dùng cùng tài nguyên để hoàn tất nhiều record hơn.

Batching đặc biệt hữu ích khi overhead của từng request nhỏ khiến CPU dành nhiều thời gian cho điều phối thay vì xử lý payload.

### 4.3. Tăng locality và giảm công việc lặp

Khi xử lý các phần tử liên tiếp trong một buffer:

- Dữ liệu có thể được đọc tuần tự và tận dụng cache CPU tốt hơn.
- Metadata hoặc trạng thái chung có thể được tính một lần.
- Có thể giảm số lần cấp phát và copy buffer.
- Compiler có thể vectorize vòng lặp xử lý các phần tử cùng loại.
- Thiết bị lưu trữ có thể xử lý I/O lớn hoặc tuần tự hiệu quả hơn nhiều I/O nhỏ ngẫu nhiên.

Locality phụ thuộc bố trí dữ liệu. Gom các con trỏ rời rạc vào một batch không tự động làm dữ liệu trở nên liên tục trong bộ nhớ.

### 4.4. Tận dụng giao diện bulk của hệ thống

Nhiều hệ thống cung cấp API bulk để nhận nhiều đơn vị trong một lần:

| Lĩnh vực | Xử lý riêng lẻ | Xử lý theo lô |
| --- | --- | --- |
| Database | INSERT một row mỗi transaction | INSERT nhiều row trong một transaction |
| Network | Một request cho từng record | Bulk API mang nhiều record |
| File I/O | Ghi nhiều buffer nhỏ | Ghi một buffer lớn hoặc dùng vectored I/O |
| Logging | Flush mỗi log entry | Gom nhiều entry rồi flush |
| GPU | Copy hoặc launch cho từng phần tử | Copy buffer và kernel xử lý nhiều phần tử |
| Message broker | Publish từng message với round trip riêng | Batch publish/consume nhiều message |

Bulk API có thể tối ưu nội bộ hơn vòng lặp gọi API nhiều lần, nhưng cần đọc rõ hợp đồng về thứ tự, giới hạn kích thước và ngữ nghĩa lỗi.

## 5. Batching trong CPU và bộ nhớ

Ở cấp CPU, xử lý theo lô có thể giúp giảm overhead vòng lặp, tăng locality và tạo cơ hội vectorization.

### 5.1. Xử lý từng phần tử

```c
for (size_t i = 0; i < n; ++i) {
    out[i] = input[i] * 2 + offset;
}
```

Vòng lặp thực hiện một phép tính cho mỗi phần tử. Compiler có thể tối ưu và vectorize ngay cả khi mã nguồn viết theo kiểu scalar, nhưng điều đó phụ thuộc kiểu dữ liệu, aliasing, alignment và kiến trúc đích.

### 5.2. Xử lý theo block

Một cách tổ chức là chia mảng thành các block có kích thước B:

```c
for (size_t base = 0; base < n; base += B) {
    size_t end = (base + B < n) ? base + B : n;
    for (size_t i = base; i < end; ++i) {
        out[i] = input[i] * 2 + offset;
    }
}
```

Block có thể giúp quản lý working set, tăng locality và phối hợp với cache hoặc vector unit. Tuy nhiên, nếu compiler đã tạo mã tối ưu cho vòng lặp đơn giản, thêm một vòng lặp block có thể không làm nhanh hơn. B cần được chọn theo kích thước dữ liệu, cache, vector width và phép toán.

### 5.3. SIMD là xử lý nhiều phần tử trong một lệnh

SIMD (*Single Instruction, Multiple Data*) cho phép một lệnh áp dụng cùng phép toán lên nhiều lane dữ liệu. Batching và SIMD thường bổ trợ nhau: batch tạo một tập phần tử đủ lớn, còn vector instruction xử lý nhiều phần tử trong mỗi thao tác.

SIMD không đồng nghĩa batching. Một batch có thể được xử lý bằng lệnh scalar; một lệnh SIMD cũng có thể xử lý một vector nhỏ mà không có queue hay batch API ở tầng ứng dụng.

## 6. Batching trong mạng và hệ thống phân tán

Round trip mạng thường đắt hơn thao tác xử lý một record nhỏ. Vì vậy, gom nhiều record vào một request có thể giảm số lần đi qua mạng và chi phí protocol.

### 6.1. Ví dụ bulk request

Giả sử client cần tra cứu 100 mã sản phẩm:

```text
Cách riêng:
  request(code_1)
  request(code_2)
  ...
  request(code_100)

Cách batch:
  request_many([code_1, ..., code_100])
```

Bulk endpoint có thể xử lý nhiều mã trong một lần nhận request, chia sẻ xác thực, parsing header và round trip. Server vẫn phải tra cứu 100 mục; batching giảm overhead chung chứ không biến 100 phép tra cứu thành một phép tra cứu.

### 6.2. Giới hạn payload và MTU

Một batch lớn ở tầng ứng dụng thường được chia thành nhiều TCP segment và IP packet theo MSS/MTU. Không nên giả định một request bulk tương ứng một packet mạng. Nếu payload quá lớn, hệ thống có thể tốn nhiều bộ nhớ, tăng thời gian serialize, chạm giới hạn reverse proxy hoặc bị từ chối bởi API.

Batch nên có giới hạn cả số record lẫn tổng số byte. Một trăm record nhỏ và một trăm record chứa blob lớn có chi phí rất khác nhau.

### 6.3. Batching và pipelining

Batching gửi nhiều đơn vị như một nhóm logic. Pipelining cho phép gửi nhiều request trước khi nhận đủ response của các request trước. Hai kỹ thuật có thể kết hợp nhưng khác nhau:

| Kỹ thuật | Cách hoạt động | Lợi ích chính |
| --- | --- | --- |
| Batching | Gom nhiều mục vào một đơn vị xử lý | Chia sẻ overhead cho mỗi lần gọi |
| Pipelining | Có nhiều request đang chờ xử lý/phản hồi | Giảm thời gian rỗi do chờ round trip |
| Concurrency | Nhiều công việc được xử lý chồng lấp | Tận dụng nhiều core hoặc tài nguyên độc lập |

Batching có thể làm tăng kích thước một request; pipelining tăng số request đang bay; concurrency tăng số công việc thực sự chạy chồng lấp. Cần chọn theo giới hạn server và giao thức.

## 7. Batching trong cơ sở dữ liệu và lưu trữ

### 7.1. Nhiều insert trong một transaction

Giả sử một ứng dụng ghi 1.000 event vào database:

```sql
BEGIN;
INSERT INTO events(id, payload) VALUES
  (1, '...'),
  (2, '...'),
  (3, '...');
COMMIT;
```

Ví dụ rút gọn chỉ minh họa một statement chứa nhiều row. So với 1.000 transaction riêng, một transaction batch có thể giảm số lần commit và đồng bộ log. Database cũng có thể tối ưu kế hoạch và I/O cho nhiều row.

Nhưng batch transaction quá lớn có thể:

- Giữ lock lâu và làm transaction khác chờ.
- Tạo WAL/undo log lớn.
- Tăng thời gian rollback khi lỗi.
- Tăng áp lực memory và buffer pool.
- Làm replication hoặc checkpoint bị dồn tải.

### 7.2. Group commit

Một số database cho phép nhiều transaction cùng chia sẻ một lần flush log. Đây là **group commit**: transaction vẫn có ranh giới commit logic riêng, nhưng chi phí đồng bộ WAL có thể được amortize qua nhiều transaction.

Group commit khác việc gộp tất cả record thành một transaction. Nó có thể giữ semantics transaction riêng trong khi giảm số lần flush vật lý.

### 7.3. Ghi file và gom I/O

Gom các lần ghi nhỏ thành buffer lớn có thể giảm số system call và tăng hiệu quả I/O tuần tự. Một số API như vectored I/O cho phép gửi nhiều buffer trong một lần gọi mà không nhất thiết phải copy chúng thành một buffer liên tục.

Không nên dùng batch lớn tới mức vượt giới hạn thiết bị, gây thời gian chờ dài hoặc làm một workload khác bị đói tài nguyên. Kích thước block và hàng đợi I/O nên được đo trên thiết bị và workload thực tế.

## 8. Batch size: lớn bao nhiêu là hợp lý?

Batch size là số đơn vị hoặc dung lượng dữ liệu trong một lô. Batch lớn thường chia sẻ overhead tốt hơn, nhưng đồng thời tăng thời gian chờ gom, bộ nhớ, độ dài transaction và phạm vi ảnh hưởng khi lỗi.

### 8.1. Lợi ích giảm dần

Theo mô hình:

$$
\bar{C}(n) = \frac{F}{n} + v
$$

Khi n tăng, F/n giảm nhanh ở giai đoạn đầu rồi giảm chậm dần. Nếu v không đổi, chi phí trung bình tiến gần v và không thể giảm thấp hơn v chỉ bằng cách tăng batch size.

Vì vậy, tăng batch từ 1 lên 10 có thể cải thiện nhiều hơn tăng từ 1.000 lên 1.010. Sau một ngưỡng, batch lớn hơn chỉ đem lại lợi ích nhỏ trong khi độ trễ và bộ nhớ tiếp tục tăng.

### 8.2. Thời gian chờ để gom đủ batch

Nếu hệ thống chỉ flush khi đủ B phần tử, phần tử đến đầu tiên phải chờ lâu hơn phần tử đến cuối cùng. Với giả định đơn giản các phần tử đến theo quá trình Poisson có tốc độ trung bình λ phần tử/giây, thời gian gom trung bình của một phần tử trong batch đầy đủ xấp xỉ:

$$
W_{avg} \approx \frac{B-1}{2\lambda}
$$

Phần tử đầu tiên có thể chờ khoảng (B-1)/λ trước khi batch đủ. Đây là mô hình xấp xỉ cho thời gian gom, chưa tính thời gian xử lý và các giới hạn khác. Khi lưu lượng thấp hoặc đến không đều, thời gian chờ thực tế có thể lớn hơn nhiều.

### 8.3. Flush theo số lượng hoặc timeout

Một bộ gom batch thực tế thường flush khi xảy ra một trong các điều kiện:

- Đạt tối đa B record.
- Tổng payload đạt giới hạn byte.
- Đã chờ tới timeout T.
- Có yêu cầu flush/close từ hệ thống.
- Một mức áp lực hàng đợi yêu cầu giảm backlog.

Ví dụ:

```text
flush khi:
  record_count >= 500
  OR payload_bytes >= 1 MiB
  OR oldest_item_age >= 20 ms
```

Giới hạn theo tuổi phần tử giúp tránh để một record chờ quá lâu khi lưu lượng thấp. Giới hạn theo byte bảo vệ bộ nhớ khi kích thước record thay đổi.

### 8.4. Batch động

Batch size có thể được điều chỉnh theo tải:

- Tăng batch khi throughput thấp do overhead mỗi request chiếm ưu thế.
- Giảm batch khi latency p95/p99 tăng hoặc queue backlog lớn.
- Giảm batch khi server báo quá tải, timeout hoặc payload gần giới hạn.
- Giữ giới hạn trên cho số record, số byte và thời gian chờ.

Điều chỉnh động cần có hysteresis hoặc bước thay đổi hợp lý để tránh dao động liên tục giữa batch quá nhỏ và quá lớn.

## 9. Đánh đổi giữa throughput và latency

Batching thường tối ưu throughput, nhưng có thể làm tăng latency của từng đơn vị vì phần tử phải chờ các phần tử khác tới.

### 9.1. Throughput và latency là hai chỉ số khác nhau

- **Throughput:** số đơn vị hoàn tất mỗi giây.
- **Latency:** thời gian từ khi một đơn vị được gửi/nhận vào hệ thống tới khi nó hoàn tất.
- **Queueing delay:** thời gian đơn vị nằm chờ trong hàng đợi trước khi được xử lý.
- **Service time:** thời gian hệ thống thực sự dùng để xử lý đơn vị hoặc batch.

Một hệ thống có thể tăng throughput nhưng làm latency p95 tăng vì các request chờ đủ batch hoặc vì batch chiếm tài nguyên lâu hơn.

### 9.2. Ví dụ hai cấu hình

| Cấu hình | Batch size | Throughput | Latency trung vị | Latency p99 |
| --- | ---: | ---: | ---: | ---: |
| A | 1 | 8.000 record/s | 2 ms | 8 ms |
| B | 100 | 40.000 record/s | 12 ms | 45 ms |

Các con số chỉ là ví dụ giả định. Cấu hình B xử lý nhiều record hơn mỗi giây nhưng mỗi record chờ lâu hơn. Nếu ứng dụng là xử lý log nền, trade-off có thể chấp nhận; nếu là thao tác tương tác cần phản hồi tức thì, cấu hình A có thể phù hợp hơn.

### 9.3. Batch timeout và mục tiêu latency

Nếu yêu cầu p99 dưới 50 ms, không thể chỉ tối đa hóa batch size. Cần dành ngân sách cho thời gian gom, thời gian xử lý, network delay và queueing. Timeout flush là một cách đặt trần cho thời gian chờ gom trong điều kiện hệ thống hoạt động bình thường, nhưng không bảo đảm latency end-to-end khi server quá tải hoặc có lỗi.

## 10. Rủi ro khi batch quá lớn

### 10.1. Bộ nhớ và áp lực hàng đợi

Batch cần giữ payload và metadata cho tới khi được xử lý. Nếu batch size tăng gấp 10, bộ nhớ có thể tăng tương ứng hoặc hơn nếu serialize tạo thêm bản sao. Nhiều producer cùng tạo batch có thể gây memory pressure và garbage collection.

Hàng đợi phải có giới hạn. Nếu producer tiếp tục gửi nhanh hơn tốc độ consumer xử lý, backlog tăng không giới hạn dù mỗi batch rất hiệu quả.

### 10.2. Lock và transaction kéo dài

Batch database lớn có thể giữ lock lâu, tăng thời gian chờ của transaction khác và làm giảm concurrency. Một transaction thất bại ở cuối batch có thể buộc rollback lượng công việc lớn.

### 10.3. Công bằng và head-of-line blocking

Một batch lớn của tenant hoặc client có thể chiếm worker lâu, khiến batch nhỏ của client khác chờ. Nếu hệ thống có nhiều tenant, nên giới hạn batch theo tenant, dùng scheduler công bằng hoặc chia batch lớn thành chunk.

### 10.4. Phạm vi ảnh hưởng khi lỗi

Nếu một record không hợp lệ làm cả batch thất bại, nhiều record tốt có thể bị từ chối cùng. Cần xác định semantics:

- **Atomic batch:** hoặc tất cả record commit, hoặc không record nào commit.
- **Per-item result:** mỗi record có kết quả thành công/thất bại riêng.
- **Chunked batch:** chia batch thành các nhóm nhỏ để giới hạn phạm vi rollback.

Không có cách nào đúng cho mọi API. Chọn dựa trên yêu cầu nghiệp vụ, tính nguyên tử và khả năng retry.

### 10.5. Retry và idempotency

Nếu client timeout sau khi gửi batch, client có thể không biết server đã xử lý toàn bộ, một phần hay chưa xử lý. Gửi lại có thể tạo bản ghi trùng hoặc thực hiện side effect hai lần.

Thiết kế an toàn thường dùng:

- ID duy nhất cho từng đơn vị hoặc cho thao tác batch.
- Idempotency key được lưu và kiểm tra ở phía server.
- Kết quả per-item để client biết mục nào cần retry.
- Retry có giới hạn và backoff.
- Quy tắc xử lý batch đã commit nhưng response bị mất.

Idempotency phải được kiểm tra nguyên tử ở nơi ghi nhận side effect. Chỉ thêm ID vào payload mà không lưu hoặc kiểm tra trùng không bảo đảm retry an toàn.

## 11. Xử lý lỗi và backpressure

Batching tạo ra một hàng đợi công việc. Hệ thống cần điều khiển tốc độ producer và xử lý lỗi để hàng đợi không tăng vô hạn.

### 11.1. Backpressure

**Backpressure** là cơ chế báo ngược cho producer rằng consumer không thể nhận thêm công việc ở tốc độ hiện tại. Một số cách:

- Chặn producer khi queue đầy.
- Trả lỗi hoặc trạng thái retryable.
- Giảm tốc độ publish.
- Giảm batch size hoặc số batch đồng thời.
- Tạm dừng nhận request mới.

Nếu không có backpressure, batching có thể tăng throughput trong thời gian ngắn nhưng làm backlog và memory usage tăng liên tục.

### 11.2. Xử lý record lỗi

Một batch có thể chứa record hợp lệ và không hợp lệ. Hệ thống cần định nghĩa rõ:

- Validate từng record trước khi commit.
- Dừng cả batch khi gặp lỗi hay tiếp tục xử lý phần còn lại.
- Trả danh sách lỗi gắn với record ID.
- Đưa record lỗi vào dead-letter queue nếu phù hợp.
- Bảo đảm retry không lặp side effect của record đã thành công.

### 11.3. Poison message

Một record luôn gây lỗi có thể khiến batch chứa nó thất bại lặp lại. Nếu toàn bộ batch được retry nguyên vẹn, các record tốt khác bị kẹt theo. Có thể tách record lỗi, giảm chunk, dùng retry có giới hạn và chuyển poison message sang luồng xử lý riêng.

### 11.4. Giới hạn đồng thời

Không chỉ batch size mà số batch chạy đồng thời cũng ảnh hưởng tài nguyên. Nếu mỗi batch dùng 20 MB và có 100 batch đồng thời, buffer có thể cần khoảng 2 GB chưa tính overhead. Giới hạn số batch in-flight, queue capacity và worker count giúp giữ mức sử dụng tài nguyên có thể dự đoán.

## 12. Ví dụ thiết kế batch processor

Giả sử một dịch vụ nhận event và ghi vào storage. Có thể gom event theo ba điều kiện: tối đa 500 event, tối đa 1 MiB hoặc tuổi event lâu nhất đạt 20 ms.

```python
MAX_ITEMS = 500
MAX_BYTES = 1024 * 1024
MAX_WAIT_SECONDS = 0.020

def should_flush(batch, payload_bytes, oldest_age):
    return (
        len(batch) >= MAX_ITEMS
        or payload_bytes >= MAX_BYTES
        or oldest_age >= MAX_WAIT_SECONDS
    )

def process_batch(batch):
    # Validate từng event và ghi theo semantics của storage.
    # Trả kết quả theo event ID để retry có chọn lọc.
    return storage.bulk_write(batch)
```

Đây là pseudocode mô tả chính sách, không phải một implementation hoàn chỉnh. Hệ thống thật cần xử lý đồng thời producer/consumer, clock monotonic cho timeout, shutdown flush, exception, retry, idempotency, queue limit và cancellation.

### 12.1. Trình tự xử lý

1. Producer thêm event vào bounded queue.
2. Batch builder lấy event cho tới khi đạt giới hạn số lượng, byte hoặc thời gian.
3. Worker gửi batch tới storage.
4. Storage trả kết quả tổng hoặc kết quả từng event theo API.
5. Worker xác nhận event thành công; event lỗi được retry hoặc đưa vào dead-letter queue theo chính sách.
6. Khi shutdown, builder ngừng nhận event mới và flush batch cuối trong grace period.

### 12.2. Flush cuối khi shutdown

Batch processor cần phối hợp với graceful shutdown:

- Ngừng nhận event mới.
- Đợi producer đang gửi hoàn tất hoặc bị từ chối có kiểm soát.
- Flush batch còn lại.
- Chờ các batch in-flight hoàn tất trong giới hạn thời gian.
- Ghi checkpoint hoặc xác nhận offset theo semantics của hệ thống.
- Đóng kết nối và thoát.

Nếu thời gian shutdown hết trước khi flush xong, hệ thống phải dựa vào durable queue, retry hoặc replay để không mất event. Không nên chỉ giữ batch trong RAM rồi giả định shutdown luôn đủ thời gian.

## 13. Cách đo hiệu quả của batching

Không đánh giá batching chỉ bằng một con số throughput. Cần đo cả chi phí, độ trễ, tài nguyên và lỗi.

### 13.1. Chỉ số nên theo dõi

| Chỉ số | Ý nghĩa |
| --- | --- |
| Throughput | Record/giây hoặc byte/giây hoàn tất |
| Average cost per item | Tổng chi phí đo được chia cho số đơn vị |
| Latency p50/p95/p99 | Phân bố thời gian phản hồi |
| Batch size thực tế | Số record và byte trung bình/mỗi batch |
| Batch wait time | Thời gian phần tử chờ gom |
| Queue depth/age | Backlog và tuổi phần tử cũ nhất |
| CPU utilization | Tỷ lệ thời gian CPU bận |
| Memory usage | Bộ nhớ của queue, buffer và batch in-flight |
| Error/retry rate | Tỷ lệ batch hoặc record lỗi và số lần retry |
| Lock wait / I/O wait | Thời gian chờ tài nguyên dùng chung hoặc thiết bị |

### 13.2. Thử nghiệm có kiểm soát

Một quy trình đo đơn giản:

1. Chọn workload đại diện và cố định kích thước record.
2. Đo baseline với batch size 1.
3. Thử một số batch size tăng dần, ví dụ 8, 32, 128, 512.
4. Giữ nguyên concurrency, dữ liệu, cấu hình máy và điều kiện mạng.
5. Đo throughput, p95/p99, CPU, memory, queue age và error rate.
6. Lặp lại đủ lần để tránh kết luận từ một lần chạy nhiễu.
7. Chọn cấu hình đáp ứng SLO và giới hạn tài nguyên, không chỉ cấu hình có throughput cao nhất.

Nếu tăng batch size đồng thời tăng worker count, thay đổi connection pool hoặc cache, sẽ khó xác định cải thiện đến từ yếu tố nào. Thay đổi từng yếu tố hoặc dùng thiết kế thử nghiệm có kiểm soát.

### 13.3. Ví dụ đọc kết quả

Giả sử tăng batch từ 16 lên 256 làm throughput tăng 30%, nhưng p99 tăng từ 40 ms lên 180 ms và memory tăng gấp 4. Nếu SLO yêu cầu p99 dưới 100 ms, batch 256 không phù hợp dù throughput cao hơn.

Nếu workload là xử lý báo cáo ban đêm và không có yêu cầu phản hồi tương tác, p99 cao hơn có thể chấp nhận nếu hoàn thành trước deadline. Mục tiêu hiệu năng phụ thuộc yêu cầu của hệ thống.

## 14. Những nhầm lẫn thường gặp

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “Batch càng lớn thì chi phí mỗi đơn vị luôn giảm mãi.” | Phần overhead F/n giảm dần, nhưng chi phí biến đổi, memory pressure và các chi phí phi tuyến vẫn còn. |
| “Batching làm biến mất công việc của từng record.” | Mỗi record vẫn cần được validate, xử lý và lưu; batching chủ yếu chia sẻ chi phí chung. |
| “Throughput cao hơn nghĩa là mọi request nhanh hơn.” | Throughput có thể tăng trong khi latency từng record tăng do chờ gom hoặc queueing. |
| “Một batch ứng dụng tương ứng một packet mạng.” | Batch lớn thường được chia thành nhiều TCP segment và IP packet theo MSS/MTU. |
| “Batching và pipelining giống nhau.” | Batching gom nhiều mục vào một lần xử lý; pipelining cho phép nhiều request đang chờ chồng lấp. |
| “Một transaction lớn luôn tốt hơn nhiều transaction nhỏ.” | Transaction lớn có thể giảm commit overhead nhưng tăng lock time, rollback và log pressure. |
| “Bulk API luôn trả kết quả all-or-nothing.” | Semantics có thể atomic hoặc per-item; cần đọc hợp đồng API. |
| “Timeout rồi retry cả batch là an toàn.” | Server có thể đã xử lý một phần hoặc toàn bộ; cần idempotency và kết quả theo item. |
| “Queue không giới hạn giúp producer không bị chặn.” | Queue vô hạn có thể làm memory tăng không giới hạn và chỉ trì hoãn quá tải. |
| “Batch size nên cố định cho mọi tải.” | Kích thước phù hợp phụ thuộc arrival rate, payload, SLO, tài nguyên và loại workload. |

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Một batch có chi phí cố định F = 20 ms và chi phí biến đổi v = 2 ms/record. Nếu batch có 10 record, tổng chi phí và chi phí trung bình là bao nhiêu?

**Trả lời:** Tổng chi phí là 20 + 10 × 2 = 40 ms. Chi phí trung bình là 40/10 = 4 ms/record.

**Câu 2.** Vì sao chi phí trung bình tiến gần v khi batch size tăng?

**Trả lời:** Vì phần chi phí cố định trên mỗi đơn vị F/n giảm dần về 0; phần biến đổi v vẫn phải trả cho từng đơn vị.

**Câu 3.** Khi nào batch có thể bắt đầu rẻ hơn xử lý riêng theo mô hình chi phí?

**Trả lời:** Khi F_b/n + v_b nhỏ hơn F_s + v_s. Cần giải bất đẳng thức theo n và xác nhận các giả định bằng đo đạc.

**Câu 4.** Batching khác pipelining ở đâu?

**Trả lời:** Batching gom nhiều mục vào cùng một đơn vị xử lý; pipelining cho phép gửi/ xử lý nhiều request chồng lấp trước khi nhận đủ phản hồi của request trước.

**Câu 5.** Vì sao batch size lớn có thể làm latency p99 tăng?

**Trả lời:** Phần tử phải chờ gom đủ batch, batch có thời gian xử lý dài hơn và có thể làm queue hoặc lock contention tăng.

**Câu 6.** Vì sao cần giới hạn cả số record và tổng byte trong batch?

**Trả lời:** Record có kích thước khác nhau; chỉ giới hạn số lượng không bảo vệ được memory, payload limit hoặc thời gian serialize khi record rất lớn.

**Câu 7.** Client timeout sau khi gửi batch thì vì sao không nên mặc định gửi lại toàn bộ?

**Trả lời:** Server có thể đã xử lý toàn bộ hoặc một phần trước khi response bị mất. Retry không idempotent có thể tạo bản ghi trùng hoặc lặp side effect.

**Câu 8.** Khi nào throughput cao hơn không phải lựa chọn tốt hơn?

**Trả lời:** Khi latency p95/p99 vượt SLO, memory/queue tăng quá mức, lỗi/retry nhiều hơn hoặc hệ thống không hoàn thành deadline nghiệp vụ.

## Ghi nhớ

Chi phí xử lý có thể mô hình hóa thành phần cố định F và phần biến đổi v cho mỗi đơn vị: C(n) = F + nv. Khi gom n đơn vị vào một batch, chi phí trung bình là F/n + v. Batching chia sẻ overhead như system call, round trip, transaction commit hoặc thao tác I/O, nhờ đó có thể tăng throughput và cải thiện locality.

Batch lớn không phải lúc nào cũng tốt hơn. Thời gian chờ gom, latency p99, bộ nhớ, queue backlog, lock, transaction, payload limit và phạm vi lỗi đều tăng hoặc thay đổi theo kích thước lô. Hệ thống thực tế nên flush theo số lượng, số byte hoặc timeout; giới hạn queue và batch in-flight; dùng backpressure, idempotency và kết quả per-item khi cần; cuối cùng đo throughput cùng latency và tài nguyên trên workload đại diện để chọn batch size phù hợp.
