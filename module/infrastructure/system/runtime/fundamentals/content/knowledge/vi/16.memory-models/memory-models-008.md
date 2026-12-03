# Tranh chấp dữ liệu và đọc trạng thái không nhất quán

Khi nhiều luồng hoặc tiến trình cùng truy cập một vùng dữ liệu, kết quả phụ thuộc vào thứ tự các thao tác đọc và ghi. Nếu các thao tác không được phối hợp đúng cách, một cập nhật có thể bị mất, một luồng có thể nhìn thấy giá trị cũ, hoặc chương trình có thể đọc được một trạng thái chỉ đúng một phần. Những vấn đề này thường được gọi chung là **race condition**, **data race** và **đọc trạng thái không nhất quán**.

Đây không chỉ là vấn đề “hai luồng cùng ghi một biến”. Một luồng có thể ghi hai trường liên quan trong khi luồng khác đọc xen giữa; CPU hoặc compiler có thể sắp xếp lại thao tác theo các quy tắc của môi trường thực thi; và một giá trị được ghi ở một luồng chưa chắc đã được quan sát theo thứ tự mà luồng khác mong đợi nếu thiếu cơ chế đồng bộ phù hợp.

Bài học thuộc chương **Mô hình bộ nhớ** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho luồng trong cùng tiến trình, vùng nhớ chia sẻ giữa tiến trình và những runtime có nhiều đơn vị thực thi; chi tiết bảo đảm cụ thể phụ thuộc kiến trúc, hệ điều hành và mô hình bộ nhớ của nền tảng.

## 1. Vì sao tranh chấp dữ liệu xuất hiện?

Trong chương trình đồng thời, nhiều đơn vị thực thi có thể tiến triển xen kẽ hoặc chạy song song:

- Một luồng cập nhật trạng thái đơn hàng.
- Một luồng khác đọc trạng thái để trả lời truy vấn.
- Một worker cập nhật bộ đếm dùng chung.
- Một tiến trình ghi payload vào shared memory, tiến trình khác đọc payload đó.
- Một tác vụ nền thay đổi cấu hình trong khi các request đang sử dụng cấu hình.

Nếu các thao tác liên quan không có quy tắc phối hợp, kết quả có thể thay đổi theo lịch chạy. Một lần chạy có thể đúng, lần khác sai; lỗi có thể chỉ xuất hiện khi tải cao hoặc trên CPU khác.

Ví dụ đơn giản:

```text
Giá trị ban đầu: counter = 10

Luồng A: đọc counter       -> 10
Luồng B: đọc counter       -> 10
Luồng A: tính 10 + 1       -> 11
Luồng B: tính 10 + 1       -> 11
Luồng A: ghi counter = 11
Luồng B: ghi counter = 11

Kết quả cuối: 11
Kết quả mong đợi nếu có hai lần tăng: 12
```

Hai luồng đều thực hiện thao tác tăng, nhưng một cập nhật bị ghi đè. Đây là **lost update** — một dạng lỗi do phối hợp truy cập không đúng.

## 2. Phân biệt race condition và data race

Hai thuật ngữ có liên quan nhưng không hoàn toàn đồng nghĩa.

### 2.1. Race condition

**Race condition** là lỗi mà kết quả hoặc hành vi của chương trình phụ thuộc vào thứ tự hoặc thời điểm tương đối của các sự kiện đồng thời. Điều kiện chạy thay đổi có thể khiến kết quả thay đổi.

Race condition có thể xuất hiện ở nhiều mức:

- Hai luồng cập nhật cùng một biến.
- Một luồng kiểm tra điều kiện rồi thao tác trên tài nguyên, trong khi luồng khác thay đổi điều kiện ở giữa.
- Hai tiến trình gửi yêu cầu theo thứ tự khác nhau.
- Một callback đến sau khi đối tượng mà nó tham chiếu đã hết vòng đời.

### 2.2. Data race

**Data race** là trường hợp các luồng thực thi truy cập cùng một vị trí bộ nhớ theo cách xung đột — thường có ít nhất một thao tác ghi — mà không có quan hệ đồng bộ/ordering phù hợp theo mô hình bộ nhớ áp dụng.

Trong một số mô hình bộ nhớ, data race không được đồng bộ có thể khiến hành vi chương trình không còn được bảo đảm. Ví dụ, một số ngôn ngữ và runtime quy định data race là lỗi nghiêm trọng ở cấp mô hình thực thi; nền tảng khác có thể mô tả hành vi khác. Vì vậy, không nên suy ra một kết quả cụ thể chỉ từ việc “hai luồng cùng truy cập”.

### 2.3. Có race condition mà không có data race không?

Có. Hai luồng có thể dùng các thao tác atomic riêng lẻ nên không có data race ở các biến đó, nhưng thuật toán vẫn có thể sai vì thứ tự nghiệp vụ không được phối hợp.

Ví dụ, một luồng kiểm tra số lượng vé còn lại là 1, sau đó một luồng khác cũng kiểm tra thấy 1; cả hai cùng dùng thao tác atomic để giảm số lượng. Mỗi lần đọc/ghi có thể atomic, nhưng nếu không có thao tác kiểm tra-và-giảm như một giao dịch nguyên tử, cả hai có thể cùng nhận vé cuối.

Ngược lại, một race condition cũng có thể xuất hiện qua file, socket, queue hoặc trạng thái bên ngoài, không nhất thiết là data race trên một địa chỉ bộ nhớ.

| Khái niệm | Trọng tâm | Ví dụ |
| --- | --- | --- |
| Race condition | Kết quả phụ thuộc thứ tự/thời điểm sự kiện | Hai yêu cầu cùng giành tài nguyên cuối |
| Data race | Truy cập bộ nhớ xung đột thiếu đồng bộ theo mô hình | Một luồng ghi biến, luồng khác đọc không có quan hệ đồng bộ |
| Lost update | Một cập nhật bị ghi đè bởi cập nhật khác | Hai luồng cùng đọc 10 rồi cùng ghi 11 |
| Inconsistent read | Người đọc quan sát trạng thái không thỏa invariant | Đọc số dư mới nhưng phiên bản giao dịch cũ |

## 3. Atomicity, visibility và ordering

Để hiểu vì sao một luồng có thể thấy trạng thái sai, cần phân biệt ba thuộc tính.

### 3.1. Atomicity — tính nguyên tử

Một thao tác atomic được quan sát như một đơn vị không bị chia cắt theo bảo đảm của primitive hoặc nền tảng. Với một thao tác atomic trên biến, các luồng không nhìn thấy trạng thái “nửa thao tác” theo ngữ nghĩa được quy định.

Atomicity không có nghĩa toàn bộ một chuỗi nhiều thao tác trở thành một giao dịch. Ví dụ, đọc biến, kiểm tra điều kiện rồi ghi biến là ba thao tác; từng thao tác riêng lẻ atomic vẫn chưa chắc làm toàn bộ chuỗi atomic.

### 3.2. Visibility — khả năng nhìn thấy cập nhật

Visibility nói về việc một luồng khác có thể quan sát được giá trị đã được ghi hay không và vào thời điểm nào theo mô hình bộ nhớ.

CPU có cache, buffer ghi và cơ chế tối ưu; compiler cũng có thể giữ giá trị trong thanh ghi hoặc biến đổi thao tác nếu mô hình thực thi cho phép. Cache coherence của phần cứng giúp duy trì một số quy tắc nhất quán giữa cache, nhưng không tự động tạo ra mọi quan hệ đồng bộ mà chương trình cần.

Để một luồng công bố dữ liệu cho luồng khác, cần dùng cơ chế đồng bộ có bảo đảm visibility, chẳng hạn mutex, atomic với ordering phù hợp hoặc message passing theo hợp đồng của hệ thống.

### 3.3. Ordering — thứ tự quan sát

Ordering quy định các thao tác bộ nhớ nào phải được quan sát trước hoặc sau những thao tác khác.

Ví dụ, luồng A ghi payload rồi đặt cờ ready. Luồng B thấy ready thì đọc payload. Nếu mô hình bộ nhớ không bảo đảm thứ tự công bố, B có thể thấy cờ mới nhưng chưa thấy payload tương ứng.

Điều cần bảo đảm không chỉ là “có ghi dữ liệu” và “có ghi cờ”, mà là **payload được công bố trước khi bên nhận hành động dựa trên cờ đó**.

### 3.4. Bảng tóm tắt

| Thuộc tính | Câu hỏi | Cơ chế thường dùng |
| --- | --- | --- |
| Atomicity | Thao tác có bị quan sát dở dang không? | Atomic operation, lock, transaction |
| Visibility | Luồng khác có thấy cập nhật đã công bố không? | Mutex unlock/lock, release/acquire, message passing |
| Ordering | Các thao tác có được quan sát theo thứ tự cần thiết không? | Synchronization, memory barrier, ordering của atomic |

Ba thuộc tính có liên quan nhưng không thay thế nhau. Một thao tác có thể atomic nhưng không đủ để công bố một nhóm dữ liệu; một giá trị có thể cuối cùng được nhìn thấy nhưng thứ tự giữa các trường vẫn sai.

## 4. Đọc trạng thái không nhất quán

Một trạng thái nghiệp vụ thường gồm nhiều trường có quan hệ với nhau. Nếu một luồng cập nhật các trường đó trong khi luồng khác đọc, người đọc có thể thấy một tổ hợp giá trị chưa từng là trạng thái hoàn chỉnh mà ứng dụng muốn công bố.

Ví dụ, thông tin tài khoản có:

```text
balance = 100
version = 7
```

Luồng A cập nhật giao dịch mới:

```text
balance = 80
version = 8
```

Nếu luồng B đọc xen giữa hai lần ghi, nó có thể thấy:

```text
balance = 80
version = 7
```

Tổ hợp này không phản ánh một snapshot hợp lệ theo invariant của ứng dụng.

### 4.1. Invariant là gì?

**Invariant** là điều kiện phải luôn đúng ở những điểm trạng thái được công bố là hợp lệ.

Ví dụ:

- Số lượng hàng tồn kho không âm.
- Số dư và phiên bản giao dịch phải tương ứng.
- Trạng thái `COMPLETED` chỉ được công bố sau khi kết quả đã được lưu.
- Nếu cờ `ready` là true thì toàn bộ cấu hình bắt buộc phải được khởi tạo.
- Tổng các phần trong một bản ghi phải bằng giá trị tổng đã công bố.

Một thao tác cập nhật có thể tạm thời đi qua trạng thái trung gian bên trong vùng tới hạn. Điều quan trọng là luồng khác không được quan sát trạng thái đó như một snapshot hoàn chỉnh.

### 4.2. Đọc từng trường không tạo thành snapshot

Nếu người đọc lấy từng trường riêng lẻ mà không có cơ chế đồng bộ, các lần đọc có thể thuộc về những thời điểm khác nhau. Ngay cả khi mỗi lần đọc một trường là atomic, tổng thể bản ghi vẫn có thể không nhất quán.

Để đọc snapshot đúng, cần một cơ chế bảo đảm người đọc thấy toàn bộ nhóm trường thuộc cùng một phiên bản, ví dụ:

- Khóa đọc/ghi hoặc mutex bảo vệ toàn bộ nhóm trường.
- Copy snapshot dưới khóa rồi xử lý ngoài khóa.
- Immutable snapshot và công bố con trỏ/handle tới phiên bản mới theo cơ chế an toàn.
- Version counter/seqlock khi nền tảng và mô hình bộ nhớ hỗ trợ đúng các bảo đảm cần thiết.

## 5. Lost update: cập nhật bị ghi đè

Lost update thường xuất hiện khi một thao tác read-modify-write không được thực hiện như một đơn vị nguyên tử.

Giả sử counter ban đầu bằng 5:

```mermaid
sequenceDiagram
    participant A as Luồng A
    participant M as Bộ nhớ counter
    participant B as Luồng B
    A->>M: Đọc 5
    B->>M: Đọc 5
    A->>A: Tính 5 + 1 = 6
    B->>B: Tính 5 + 1 = 6
    A->>M: Ghi 6
    B->>M: Ghi 6
    Note over M: Kết quả 6, trong khi mong đợi 7
```

### 5.1. Vì sao lock hoặc atomic read-modify-write giải quyết được?

**Dùng mutex:** mỗi luồng phải lấy khóa trước khi đọc, tính và ghi. Luồng khác không thể thực hiện cùng vùng thao tác cho đến khi khóa được nhả.

**Dùng atomic read-modify-write:** một primitive như atomic fetch-add thực hiện phép tăng như một thao tác nguyên tử theo hợp đồng nền tảng. Mỗi lần tăng được áp dụng dựa trên giá trị trước đó.

Chọn cách nào tùy mục tiêu. Mutex phù hợp khi cập nhật nhiều trường hoặc cần bảo vệ invariant lớn; atomic read-modify-write phù hợp với thao tác đơn giản trên một giá trị nếu ngữ nghĩa của nó đủ đáp ứng.

### 5.2. Atomic riêng lẻ không bảo vệ invariant nhiều trường

Nếu số dư, phiên bản và trạng thái giao dịch phải thay đổi đồng bộ, biến từng trường thành atomic vẫn chưa chắc tạo ra một snapshot nhất quán. Cần một cơ chế phối hợp cho cả nhóm trường hoặc một giao thức phiên bản.

## 6. Check-then-act và TOCTOU

Một dạng race condition phổ biến là **check-then-act**: chương trình kiểm tra điều kiện rồi mới thực hiện hành động, nhưng trạng thái có thể thay đổi giữa hai bước.

Ví dụ:

```text
nếu file tồn tại:
    mở file và ghi dữ liệu
```

Một luồng có thể kiểm tra file tồn tại, nhưng trước khi mở, luồng khác xóa hoặc thay thế file. Trạng thái lúc kiểm tra không còn đúng lúc hành động xảy ra.

Hiện tượng này thường được gọi là **TOCTOU (time-of-check to time-of-use)**.

Ví dụ khác:

- Kiểm tra số ghế còn trống rồi mới đặt ghế.
- Kiểm tra quyền truy cập rồi mới thao tác trên tài nguyên có thể bị thay đổi.
- Kiểm tra queue còn chỗ rồi mới ghi, trong khi producer khác cũng làm tương tự.
- Kiểm tra object chưa bị hủy rồi mới dùng, trong khi luồng khác có thể hủy nó.

### Cách xử lý

- Gộp kiểm tra và hành động vào một thao tác nguyên tử nếu hệ thống cung cấp.
- Giữ khóa xuyên suốt vùng kiểm tra-và-thực hiện.
- Dùng API hệ điều hành thực hiện trực tiếp thao tác có điều kiện thay vì tách check và act.
- Dùng transaction hoặc compare-and-swap loop khi phù hợp.
- Dùng handle/định danh ổn định và kiểm tra version để tránh thao tác trên tài nguyên đã bị thay thế.

Không nên giữ khóa quá lâu quanh I/O hoặc thao tác chậm nếu có thể thiết kế giao thức khác; điều đó có thể làm tăng contention và deadlock risk.

## 7. Happens-before: quan hệ xác định giữa các thao tác

Để nói một thao tác ghi được công bố cho thao tác đọc, nhiều mô hình bộ nhớ dùng khái niệm **happens-before** hoặc quan hệ đồng bộ tương đương.

Nếu thao tác A happens-before thao tác B, mô hình thực thi bảo đảm B quan sát các hiệu ứng của A theo các quy tắc đã định. Đây là quan hệ về thứ tự và khả năng quan sát, không nhất thiết nói rằng A và B xảy ra sát nhau theo thời gian thực.

### 7.1. Quan hệ trong cùng một luồng

Các thao tác trong một luồng có thứ tự theo quy tắc thực thi của luồng đó. Tuy nhiên, compiler và CPU có thể tối ưu hoặc sắp xếp lại nội bộ nếu kết quả quan sát vẫn đáp ứng mô hình bộ nhớ đối với chương trình hợp lệ.

### 7.2. Quan hệ qua mutex

Một mẫu phổ biến:

1. Luồng A lấy mutex.
2. A ghi dữ liệu dùng chung.
3. A nhả mutex.
4. Luồng B lấy cùng mutex sau đó.
5. B đọc dữ liệu.

Thao tác unlock/lock theo hợp đồng của primitive tạo quan hệ đồng bộ: dữ liệu A công bố trước khi nhả khóa được B nhìn thấy sau khi lấy khóa.

### 7.3. Quan hệ release/acquire

Một số mô hình atomic cung cấp cặp **release/acquire**:

- Writer thực hiện store với ngữ nghĩa release sau khi ghi payload.
- Reader thực hiện load với ngữ nghĩa acquire và quan sát giá trị được công bố tương ứng.
- Các thao tác trước release được công bố cho các thao tác sau acquire theo quan hệ của mô hình.

Pseudocode khái niệm:

```text
Writer:
    payload = dữ_liệu_mới
    ready.store(true, RELEASE)

Reader:
    nếu ready.load(ACQUIRE) == true:
        xử_lý(payload)
```

Ví dụ này chỉ đúng khi API atomic và memory ordering thực sự tạo quan hệ release/acquire tương ứng. Một cờ thông thường hoặc thao tác volatile không tự động thay thế cơ chế đồng bộ.

### 7.4. Memory barrier/fence

Barrier hoặc fence giới hạn việc sắp xếp lại các thao tác bộ nhớ theo những quy tắc của kiến trúc/mô hình. Nó thường là thành phần trong primitive đồng bộ cấp thấp.

Không nên thêm fence tùy tiện để “chữa race”. Nếu không có giao thức rõ ràng về writer, reader, atomicity và ordering, fence đơn lẻ có thể không giải quyết được vấn đề. Ưu tiên primitive đồng bộ cấp cao đã có hợp đồng rõ ràng.

## 8. Cache coherence không thay thế synchronization

Trên hệ thống đa lõi, mỗi CPU có thể có cache riêng. **Cache coherence** giúp duy trì một số quy tắc nhất quán khi nhiều cache giữ bản sao cùng một cache line.

Nhưng coherence không tự giải quyết:

- Chuỗi read-modify-write gồm nhiều thao tác.
- Snapshot gồm nhiều trường phải thay đổi cùng nhau.
- Thứ tự công bố payload và cờ trạng thái.
- Quy tắc ownership của đối tượng.
- Race condition ở mức nghiệp vụ.

Ví dụ, cache coherence có thể giúp các lõi cuối cùng thấy cùng giá trị của một biến, nhưng không ngăn hai luồng cùng đọc 5 rồi ghi 6. Kết quả vẫn có thể là lost update.

Do đó, cần phân biệt **coherence của cache** với **synchronization của chương trình**. Coherence là một phần nền tảng phần cứng; synchronization định nghĩa cách ứng dụng phối hợp truy cập để bảo toàn invariant.

## 9. Torn read và torn write

Một giá trị được lưu bằng nhiều thao tác hoặc nhiều đơn vị phần cứng có thể bị đọc/ghi dở dang nếu nền tảng không bảo đảm atomicity cho kích thước và cách căn chỉnh đó.

Ví dụ, một giá trị 64 bit trên môi trường chỉ bảo đảm atomic cho thao tác 32 bit có thể bị ghi thành hai phần. Reader có thể thấy nửa cao mới và nửa thấp cũ — một giá trị chưa từng được writer công bố hoàn chỉnh.

Hiện tượng này thường gọi là **torn read/write**.

### 9.1. Khi nào cần quan tâm?

- Trường dữ liệu rộng hơn kích thước atomic được nền tảng bảo đảm.
- Dữ liệu không được căn chỉnh theo yêu cầu.
- Một cấu trúc nhiều trường được đọc trong lúc writer cập nhật.
- Vùng shared memory được truy cập bởi tiến trình/thiết bị có quy tắc truy cập khác nhau.
- Giao thức đọc/ghi dùng nhiều word mà không có version hoặc lock.

Không thể khẳng định mọi lần đọc 64 bit đều atomic hoặc không atomic trên mọi nền tảng. Cần dựa vào kiến trúc, alignment, API và mô hình bộ nhớ được công bố.

### 9.2. Cách tránh torn access

- Dùng atomic type/primitive có bảo đảm đúng kích thước.
- Căn chỉnh dữ liệu theo yêu cầu nền tảng.
- Bảo vệ bằng mutex hoặc lock phù hợp.
- Dùng versioned snapshot hoặc double buffering nếu cần đọc nhóm dữ liệu nhất quán.
- Với thiết bị hoặc shared memory đặc thù, tuân theo giao thức truy cập do nền tảng quy định.

## 10. Mutex và read-write lock

### 10.1. Mutex

Mutex bảo vệ vùng tới hạn. Chỉ chủ sở hữu khóa được thực hiện phần thao tác cần bảo vệ theo quy tắc của primitive; các luồng khác phải đợi hoặc xử lý theo chính sách timeout.

Pseudocode:

```text
lock(state_mutex)
    state.balance = new_balance
    state.version = state.version + 1
    state.status = new_status
unlock(state_mutex)
```

Reader dùng cùng mutex:

```text
lock(state_mutex)
    snapshot = copy(state)
unlock(state_mutex)

xử_lý(snapshot)
```

Việc copy snapshot trong khóa giúp reader nhận nhóm trường cùng một trạng thái. Xử lý nặng được thực hiện sau khi nhả khóa để giảm thời gian giữ khóa.

### 10.2. Read-write lock

Read-write lock cho phép nhiều reader cùng truy cập khi không có writer; writer cần quyền độc quyền. Nó có thể hữu ích khi đọc nhiều và ghi ít.

Đánh đổi:

- Reader có thể chạy song song nếu không có writer.
- Writer phải chờ reader hiện tại kết thúc.
- Tùy chính sách, reader liên tục có thể làm writer bị đói hoặc ngược lại.
- Chi phí quản lý lock có thể lớn hơn mutex đơn giản trong vùng tới hạn rất ngắn.

Read-write lock chỉ có ích nếu workload thực sự có nhiều đọc và ít ghi; không nên chọn chỉ vì số reader lớn.

## 11. Atomic operation và compare-and-swap

Atomic operation cho phép cập nhật một giá trị theo cách không bị xen vào giữa thao tác bởi một cập nhật cạnh tranh khác.

### 11.1. Atomic increment

Thay vì đọc, cộng một rồi ghi, một primitive atomic increment/fetch-add có thể bảo đảm mỗi lần tăng được áp dụng riêng biệt.

```text
atomic_counter.fetch_add(1)
```

### 11.2. Compare-and-swap (CAS)

CAS so sánh giá trị hiện tại với giá trị kỳ vọng; nếu bằng nhau, nó thay bằng giá trị mới như một thao tác nguyên tử. Nếu không bằng, thao tác thất bại và caller có thể đọc lại, tính lại rồi thử tiếp.

```text
repeat:
    old = atomic_value.load()
    new = calculate(old)
until atomic_value.compare_exchange(old, new)
```

CAS là nền tảng cho một số cấu trúc lock-free, nhưng vòng lặp thử lại có thể tốn CPU khi tranh chấp cao. CAS trên một trường cũng không tự bảo vệ invariant nhiều trường.

### 11.3. ABA problem

Trong một số thuật toán, CAS có thể thấy giá trị quay lại đúng giá trị cũ dù trạng thái trung gian đã thay đổi. Ví dụ con trỏ có giá trị A đổi sang B rồi trở lại A; phép so sánh chỉ thấy A và không phát hiện lịch sử thay đổi. Đây là **ABA problem**.

Một số giải pháp dùng version/tag đi kèm giá trị, hazard pointer, epoch-based reclamation hoặc cơ chế ownership khác. Các giải pháp này có chi phí và điều kiện riêng; không phải mọi CAS đều cần xử lý ABA, nhưng cấu trúc dữ liệu dựa trên CAS cần đánh giá nguy cơ này.

## 12. Safe publication: công bố dữ liệu sau khi khởi tạo

Một đối tượng hoặc cấu trúc dữ liệu nên chỉ được công bố cho luồng khác sau khi đã khởi tạo đầy đủ và theo một cơ chế đồng bộ bảo đảm reader thấy các trường cần thiết.

Ví dụ không an toàn về ý tưởng:

```text
shared_config = allocate()
shared_config.ready = true
shared_config.endpoint = endpoint_value
shared_config.timeout = timeout_value
```

Nếu reader thấy ready trước khi các trường còn lại được công bố đúng thứ tự, nó có thể sử dụng cấu hình chưa hoàn chỉnh.

Mẫu an toàn hơn:

```text
config = allocate_private()
config.endpoint = endpoint_value
config.timeout = timeout_value
config.ready = true

publish_with_release(shared_config, config)
```

Reader lấy cấu hình bằng thao tác acquire tương ứng rồi mới dùng các trường:

```text
config = load_with_acquire(shared_config)
if config != null:
    use(config.endpoint, config.timeout)
```

Pseudocode mô tả nguyên tắc. Trong hệ thống thực tế, phải dùng API công bố và đọc có đồng bộ của nền tảng; đồng thời quản lý vòng đời để đối tượng không bị hủy trong lúc reader còn sử dụng.

## 13. Immutable snapshot và copy-on-write

Một cách giảm tranh chấp là không sửa trực tiếp một cấu trúc đang được nhiều reader sử dụng. Thay vào đó:

1. Writer tạo một bản snapshot mới ở vùng riêng.
2. Writer điền đầy đủ các trường.
3. Writer công bố tham chiếu tới snapshot mới bằng cơ chế đồng bộ an toàn.
4. Reader lấy tham chiếu snapshot hiện hành và chỉ đọc.
5. Snapshot cũ chỉ được thu hồi khi không còn reader nào sử dụng.

Ưu điểm:

- Reader không cần khóa dài để đọc nhiều trường.
- Mỗi reader nhìn thấy một phiên bản bất biến.
- Writer không làm thay đổi dữ liệu dưới chân reader đang xử lý.

Đánh đổi:

- Có thể giữ nhiều phiên bản cùng lúc.
- Cần cơ chế quản lý vòng đời snapshot cũ.
- Copy cấu trúc lớn có thể tốn CPU và bộ nhớ.
- Cần giải quyết writer đồng thời nếu có nhiều bên cập nhật.

Copy-on-write và immutable snapshot hữu ích với cấu hình, routing table hoặc metadata đọc nhiều, cập nhật ít. Chúng không tự phù hợp với dữ liệu thay đổi liên tục và rất lớn.

## 14. Seqlock/version counter: phát hiện snapshot bị thay đổi

Một **sequence lock (seqlock)** hoặc giao thức version counter cho phép reader đọc không giữ khóa độc quyền lâu, rồi kiểm tra xem writer có thay đổi dữ liệu trong lúc đọc hay không.

Mô hình khái niệm:

1. Writer đánh dấu version ở trạng thái đang cập nhật (ví dụ số lẻ).
2. Writer ghi các trường dữ liệu.
3. Writer tăng version sang trạng thái hoàn tất (ví dụ số chẵn).
4. Reader đọc version trước.
5. Nếu version đang ở trạng thái cập nhật, reader thử lại.
6. Reader copy các trường.
7. Reader đọc version sau; chỉ chấp nhận snapshot nếu version trước và sau giống nhau và ở trạng thái hoàn tất.

```text
Writer:
    serialize_writers()
    version = version + 1      // đánh dấu đang ghi
    update(fields)
    version = version + 1      // công bố phiên bản hoàn tất

Reader:
    repeat:
        v1 = read_version()
        if v1 is updating:
            retry
        snapshot = copy(fields)
        v2 = read_version()
    until v1 == v2 and v2 is stable
    use(snapshot)
```

Seqlock có thể hiệu quả khi đọc rất nhiều, ghi ít và reader có thể thử lại. Tuy nhiên:

- Writer thường cần được tuần tự hóa.
- Reader có thể phải retry nhiều lần nếu writer cập nhật liên tục.
- Cần ordering và atomicity chính xác cho version và dữ liệu.
- Không phải mọi ngôn ngữ/runtime cho phép reader đọc dữ liệu thường trong lúc writer sửa mà không có data race; triển khai phải tuân thủ mô hình bộ nhớ cụ thể.
- Không phù hợp nếu reader không thể chịu việc retry hoặc dữ liệu chứa tài nguyên không thể copy an toàn.

Đây là mẫu thiết kế cấp thấp; nếu runtime có primitive snapshot hoặc lock phù hợp, nên ưu tiên API được hỗ trợ chính thức.

## 15. Message passing: giảm chia sẻ trạng thái

Thay vì nhiều luồng cùng đọc/ghi một cấu trúc, có thể giao quyền sở hữu dữ liệu cho một worker và yêu cầu các luồng khác gửi thông điệp.

Ví dụ:

```text
Request handlers --messages--> State owner / actor
                                  |
                                  +-- cập nhật state tuần tự
                                  +-- trả kết quả
```

Nếu chỉ một worker sở hữu trạng thái, các cập nhật có thể được xử lý tuần tự trong worker đó. Các thành phần khác không sửa trực tiếp dữ liệu dùng chung.

Ưu điểm:

- Giảm số vùng bộ nhớ cần khóa.
- Quyền sở hữu và thứ tự cập nhật rõ hơn.
- Dễ ghi log thông điệp và tái hiện một số lỗi.

Đánh đổi:

- Queue có thể trở thành điểm nghẽn.
- Cần xử lý backpressure, timeout, retry và thông điệp trùng.
- Payload có thể phải sao chép hoặc serialize.
- Một state owner duy nhất có thể giới hạn throughput nếu không phân vùng dữ liệu.

Message passing không loại bỏ race condition ở mọi nơi; nó thay đổi ranh giới phối hợp và có thể giảm chia sẻ bộ nhớ trực tiếp.

## 16. Chia sẻ giữa tiến trình và thiết bị

Các nguyên tắc tương tự áp dụng khi chia sẻ dữ liệu ngoài một tiến trình:

- Hai tiến trình cùng ánh xạ shared memory.
- Tiến trình gửi dữ liệu qua pipe, socket hoặc message queue.
- CPU và thiết bị DMA cùng truy cập buffer.
- Một thành phần hệ thống ghi dữ liệu vào ring buffer để thành phần khác tiêu thụ.

Với shared memory giữa tiến trình, cần primitive đồng bộ liên tiến trình và quy tắc vòng đời vùng nhớ. Mutex chỉ dùng trong bộ nhớ riêng của một tiến trình không tự bảo vệ dữ liệu cho tiến trình khác.

Với DMA hoặc thiết bị, còn có thể cần cache maintenance, memory barrier và quy tắc ownership theo kiến trúc/driver. CPU nhìn thấy dữ liệu trong cache không nhất thiết đồng nghĩa thiết bị đã thấy cùng dữ liệu nếu nền tảng yêu cầu thao tác đồng bộ riêng.

Không nên áp dụng máy móc ví dụ thread mutex cho mọi thiết bị; phải theo hợp đồng của driver, bus và kiến trúc phần cứng.

## 17. Các nguyên tắc thiết kế để tránh tranh chấp

Một số nguyên tắc thực tế:

1. **Giảm chia sẻ mutable state:** dữ liệu bất biến hoặc dữ liệu có một chủ sở hữu thường dễ phối hợp hơn.
2. **Xác định invariant:** ghi rõ trường nào phải thay đổi cùng nhau và điều kiện nào phải luôn đúng.
3. **Chọn phạm vi đồng bộ đúng:** khóa phải bảo vệ toàn bộ chuỗi thao tác cần tính nguyên tử, không chỉ một lần ghi.
4. **Giữ vùng tới hạn ngắn:** tránh I/O, sleep hoặc gọi callback không kiểm soát trong khi giữ khóa.
5. **Dùng atomic cho thao tác đơn giản:** không dùng atomic riêng lẻ thay cho transaction nhiều trường.
6. **Công bố dữ liệu sau khi khởi tạo:** dùng release/acquire, mutex hoặc primitive tương ứng.
7. **Quản lý vòng đời:** reader không được dùng object sau khi writer đã hủy hoặc tái sử dụng vùng chứa.
8. **Tránh khóa lồng nhau không có thứ tự:** quy định lock ordering để giảm deadlock.
9. **Kiểm soát retry:** vòng CAS hoặc snapshot retry cần có quan sát và cân nhắc starvation.
10. **Ưu tiên primitive được runtime hỗ trợ:** tránh tự xây memory barrier hoặc lock-free algorithm nếu chưa có yêu cầu và kiểm chứng phù hợp.

## 18. Ví dụ xuyên suốt: cập nhật trạng thái đơn hàng

Giả sử một dịch vụ quản lý đơn hàng lưu các trường:

```text
OrderState:
    status
    paid_amount
    version
    updated_at
```

Một worker thanh toán cập nhật trạng thái; một worker khác đọc để trả lời truy vấn; worker thứ ba phát sự kiện khi đơn hoàn tất.

### 18.1. Lỗi đọc không nhất quán

Writer cập nhật:

```text
paid_amount = 100
status = COMPLETED
version = 12
```

Nếu reader đọc xen giữa, nó có thể thấy `status = COMPLETED` nhưng `paid_amount = 80` và `version = 11`. Một hệ thống gửi sự kiện ngay khi thấy status mới có thể công bố dữ liệu chưa hoàn chỉnh.

### 18.2. Bảo vệ bằng mutex

Writer khóa state, cập nhật cả nhóm trường, rồi nhả khóa. Reader lấy cùng khóa để copy snapshot. Event publisher chỉ nhận snapshot sau khi writer hoàn tất.

### 18.3. Bảo vệ bằng immutable snapshot

Writer tạo OrderState version 12 hoàn chỉnh rồi công bố snapshot mới. Reader tiếp tục dùng snapshot cũ hoặc lấy snapshot mới, nhưng mỗi snapshot là bất biến và tự nhất quán. Phiên bản cũ được thu hồi sau khi không còn reader tham chiếu.

### 18.4. Bảo vệ bằng message passing

Một state owner nhận thông điệp thanh toán, kiểm tra phiên bản, cập nhật trạng thái tuần tự và phát sự kiện hoàn tất sau khi trạng thái mới đã được công bố. Các reader truy vấn qua API hoặc snapshot do owner cung cấp.

### 18.5. Chọn cách nào?

| Điều kiện | Cách cân nhắc |
| --- | --- |
| Cập nhật ít, dữ liệu nhỏ, nhiều reader | Mutex hoặc immutable snapshot |
| Một biến đếm độc lập | Atomic increment |
| Nhiều trường cần thay đổi như một trạng thái | Mutex/transaction/snapshot có version |
| Nhiều thành phần cùng gửi yêu cầu, muốn một chủ sở hữu state | Message passing/actor |
| Reader rất nhiều, writer ít, chấp nhận retry | Seqlock/versioned snapshot nếu mô hình bộ nhớ cho phép |

Điểm quan trọng không phải chọn primitive phức tạp nhất, mà là bảo đảm reader chỉ nhìn thấy trạng thái hợp lệ theo invariant của nghiệp vụ.

## 19. Chẩn đoán và kiểm thử race condition

Race condition khó tái hiện vì lịch chạy thay đổi theo tải, CPU, thời điểm I/O và trạng thái cache. Cần kết hợp nhiều cách:

| Phương pháp | Tìm được gì? | Giới hạn |
| --- | --- | --- |
| Code review luồng đọc/ghi | Vùng chia sẻ mutable state và thiếu đồng bộ | Có thể bỏ sót đường chạy hiếm |
| Stress test/concurrency test | Lỗi xuất hiện khi nhiều luồng chạy đồng thời | Không bảo đảm tái hiện mọi lịch |
| Thread/data race detector | Truy cập xung đột theo mô hình công cụ nhận biết | Có overhead và giới hạn nền tảng; không phát hiện mọi race nghiệp vụ |
| Logging có correlation/version | Thứ tự sự kiện và snapshot bất thường | Logging có thể làm thay đổi timing |
| Assertion invariant | Trạng thái không hợp lệ khi chạy | Chỉ phát hiện nếu đường lỗi được thực thi |
| Model checking/schedule exploration | Một số interleaving và trạng thái cạnh tranh | Có thể tốn công, giới hạn kích thước mô hình |
| Profiling lock/contention | Điểm tranh chấp và thời gian chờ khóa | Không tự chứng minh tính đúng đắn |

### 19.1. Checklist phân tích

1. Liệt kê vùng dữ liệu được nhiều luồng/tiến trình truy cập.
2. Với từng trường, xác định reader, writer và thao tác read-modify-write.
3. Xác định invariant giữa các trường và giữa các bước nghiệp vụ.
4. Kiểm tra primitive đồng bộ và quan hệ happens-before.
5. Xem dữ liệu có được công bố sau khi khởi tạo đầy đủ không.
6. Kiểm tra vòng đời: object có thể bị giải phóng hoặc tái sử dụng trong lúc reader đang dùng không?
7. Tạo stress test với nhiều interleaving, delay và tải biến động.
8. Kiểm tra log theo version/correlation ID để xác định snapshot và thứ tự sự kiện.
9. Đo contention, retry và tail latency sau khi thêm đồng bộ.

### 19.2. Phân biệt data race với race nghiệp vụ

Một detector có thể không báo lỗi nếu mọi biến đều atomic hoặc được khóa đúng, nhưng nghiệp vụ vẫn có thể sai do check-then-act, thứ tự message hoặc giao dịch không nguyên tử. Ngược lại, detector có thể báo data race ở một vùng mà nhóm phát triển tưởng là “chỉ đọc trạng thái tạm”. Cần xem cả mô hình bộ nhớ lẫn invariant nghiệp vụ.

## 20. Những nhầm lẫn thường gặp

**“Race condition và data race là cùng một khái niệm.”** Không hoàn toàn. Data race nói về truy cập bộ nhớ xung đột thiếu đồng bộ; race condition rộng hơn và có thể xảy ra ở cấp nghiệp vụ hoặc sự kiện.

**“Atomic là đủ để bảo vệ mọi trạng thái.”** Không đúng. Atomic cho một biến không làm chuỗi nhiều trường thành một giao dịch.

**“Cache coherence đảm bảo chương trình không có race.”** Không đúng. Coherence không thay thế đồng bộ và invariant ở cấp ứng dụng.

**“Luồng khác cuối cùng sẽ thấy dữ liệu nên không cần ordering.”** Không đúng. Reader có thể hành động trước khi dữ liệu được công bố đúng thứ tự.

**“Một lần đọc từng trường là một snapshot.”** Không đúng. Các trường có thể được đọc ở những thời điểm khác nhau và tạo ra tổ hợp không hợp lệ.

**“Thêm memory barrier ở đâu đó sẽ sửa được lỗi.”** Không chắc. Barrier phải nằm trong một giao thức đồng bộ đúng; fence đơn lẻ không tự tạo ownership hay atomic transaction.

**“Dùng mutex là luôn chậm.”** Không đúng. Mutex có chi phí, nhưng có thể đơn giản và hiệu quả hơn một thuật toán lock-free phức tạp, đặc biệt khi tranh chấp thấp.

**“Lock-free nghĩa là không thể bị starvation hoặc retry nhiều.”** Không đúng. Lock-free thường bảo đảm tiến triển hệ thống ở mức nào đó theo định nghĩa; một luồng cụ thể vẫn có thể phải thử lại nhiều lần.

## 21. Tự kiểm tra

**Câu 1.** Hai luồng cùng tăng counter bằng cách đọc, cộng một rồi ghi. Vì sao kết quả có thể thiếu một lần tăng?

**Trả lời:** Cả hai có thể đọc cùng giá trị cũ và cùng ghi một giá trị mới giống nhau. Đây là lost update do read-modify-write không nguyên tử.

**Câu 2.** Nếu mỗi trường trong một cấu trúc đều là atomic, reader có chắc nhận được snapshot nhất quán của toàn cấu trúc không?

**Trả lời:** Không. Reader có thể đọc các trường ở những phiên bản khác nhau. Cần cơ chế đồng bộ hoặc snapshot/version protocol cho toàn nhóm.

**Câu 3.** Race condition có thể xảy ra khi không có data race trên bộ nhớ không?

**Trả lời:** Có. Ví dụ hai yêu cầu cùng vượt qua bước kiểm tra tài nguyên còn trống rồi cùng thực hiện hành động; từng thao tác có thể atomic nhưng chuỗi nghiệp vụ không được phối hợp.

**Câu 4.** Writer ghi payload rồi đặt cờ ready. Reader thấy ready nhưng payload chưa đúng. Vấn đề thuộc tính nào?

**Trả lời:** Có thể là vấn đề ordering/visibility nếu thiếu cơ chế công bố release-acquire hoặc đồng bộ tương đương.

**Câu 5.** Vì sao check-then-act có thể gây TOCTOU?

**Trả lời:** Trạng thái được kiểm tra có thể bị thay đổi trước khi hành động diễn ra. Cần gộp kiểm tra và hành động vào một thao tác nguyên tử hoặc bảo vệ toàn bộ đoạn bằng giao thức đồng bộ.

**Câu 6.** Khi nào immutable snapshot hữu ích?

**Trả lời:** Khi dữ liệu được đọc nhiều, cập nhật ít và có thể tạo phiên bản mới rồi công bố an toàn; reader không phải quan sát cấu trúc đang bị sửa.

**Câu 7.** Cache coherence có thay thế mutex hoặc atomic ordering không?

**Trả lời:** Không. Coherence giúp duy trì quy tắc giữa cache phần cứng nhưng không tự bảo vệ read-modify-write, snapshot nhiều trường hoặc invariant nghiệp vụ.

**Ghi nhớ:** **Race condition** là vấn đề kết quả phụ thuộc thứ tự/thời điểm; **data race** là truy cập bộ nhớ xung đột thiếu đồng bộ theo mô hình áp dụng. Để tránh đọc trạng thái không nhất quán, cần bảo đảm **atomicity**, **visibility** và **ordering**, đồng thời bảo vệ invariant và vòng đời dữ liệu. Mutex, atomic operation, release/acquire, immutable snapshot và message passing là các công cụ khác nhau; hãy chọn cơ chế đơn giản nhất vẫn bảo đảm trạng thái mà reader quan sát luôn hợp lệ trong runtime của chương trình và phần mềm nói chung.
