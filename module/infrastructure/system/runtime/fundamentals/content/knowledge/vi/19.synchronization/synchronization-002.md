# Mutex, khóa tái nhập và khóa đọc ghi

Khi nhiều đơn vị thực thi cùng truy cập một dữ liệu có thể thay đổi, các thao tác của chúng có thể xen kẽ và tạo ra trạng thái không nhất quán. Một cơ chế đồng bộ cần giới hạn cách các đơn vị đi vào vùng thao tác chung. **Mutex** cung cấp quyền truy cập độc quyền cho một chủ sở hữu tại một thời điểm. **Recursive mutex** (khóa tái nhập) cho phép chính chủ sở hữu hiện tại lấy lại cùng khóa theo quy tắc đếm lồng nhau. **Reader-writer lock** (khóa đọc ghi) cho phép nhiều reader cùng truy cập, trong khi writer cần quyền độc quyền.

Ba cơ chế đều dùng để phối hợp truy cập tài nguyên dùng chung, nhưng có hợp đồng và đánh đổi khác nhau. Chọn sai loại khóa có thể làm chương trình deadlock, starvation, giảm song song hoặc tạo lỗi lifetime và visibility. Chọn đúng cần bắt đầu từ invariant của dữ liệu, kiểu truy cập và cách các đơn vị thực thi phối hợp.

Trong module **RUNTIME_FUNDAMENTALS**, nội dung này giải thích runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Mutex, recursive mutex và reader-writer lock là các khái niệm đồng bộ phổ biến ở cấp runtime, hệ điều hành và thư viện; tên API, chính sách công bằng và chi tiết hành vi phụ thuộc nền tảng.

## 1. Vì sao cần khóa?

### 1.1. Truy cập đồng thời có thể phá vỡ trạng thái chung

Giả sử nhiều thread cùng cập nhật một bộ đếm:

~~~text
Thread A                         Thread B
--------                         --------
đọc count = 10
                                 đọc count = 10
tính 10 + 1
                                 tính 10 + 1
ghi count = 11
                                 ghi count = 11
~~~

Hai lần tăng đã xảy ra nhưng kết quả cuối chỉ là 11 thay vì 12. Đây là lost update: thao tác đọc-cộng-ghi không được thực hiện như một đơn vị nguyên tử.

Vấn đề không chỉ xuất hiện với bộ đếm. Nhiều cấu trúc dữ liệu có invariant gồm nhiều trường. Nếu một thread cập nhật một nửa trạng thái trong khi thread khác đọc hoặc cập nhật phần còn lại, cấu trúc có thể tạm thời hoặc lâu dài rơi vào trạng thái không hợp lệ.

### 1.2. Critical section

**Vùng tới hạn** (*critical section*) là đoạn thao tác truy cập trạng thái dùng chung mà chương trình cần bảo vệ khỏi những truy cập xung đột.

~~~text
Thread A:
  lock(M)
  ┌──────────────────────────┐
  │ đọc và cập nhật trạng thái│
  │ dùng chung               │
  └──────────────────────────┘
  unlock(M)

Thread B phải chờ M trước khi vào
vùng tới hạn được bảo vệ bởi cùng M.
~~~

Khóa không tự làm thuật toán đúng. Nó chỉ cung cấp một quy tắc phối hợp. Người viết chương trình vẫn phải xác định đoạn nào cần bảo vệ, dữ liệu nào thuộc phạm vi khóa và các đường thoát nào phải nhả khóa.

### 1.3. Mutual exclusion

**Mutual exclusion** là tính loại trừ tương hỗ: tại một thời điểm, tối đa một đơn vị thực thi được vào vùng được bảo vệ bằng cùng mutex. Nếu Thread A đang giữ mutex, Thread B muốn lấy mutex đó phải chờ hoặc nhận kết quả thất bại tùy thao tác được dùng.

Tính loại trừ chỉ áp dụng giữa các bên tuân thủ cùng giao thức khóa. Nếu một đường mã truy cập dữ liệu mà không lấy mutex, mutex không thể tự ngăn đường mã đó.

## 2. Mutex là gì?

### 2.1. Định nghĩa

**Mutex** (mutual exclusion lock) là primitive đồng bộ dùng để bảo vệ tài nguyên hoặc vùng tới hạn bằng quyền sở hữu độc quyền. Thông thường, một thread lấy khóa thành công trở thành owner; các thread khác không thể lấy cùng mutex cho đến khi owner nhả khóa.

Các thao tác khái niệm:

- **lock/acquire:** yêu cầu lấy mutex; có thể chờ đến khi lấy được.
- **try-lock:** thử lấy mutex và trả kết quả ngay nếu đang bận.
- **unlock/release:** owner nhả mutex để một đơn vị khác có thể lấy.

Tên hàm và kết quả lỗi khác nhau giữa API, nhưng hợp đồng ownership cần được hiểu rõ.

### 2.2. Vòng đời khóa

~~~text
Mutex đang rảnh
      │
      │ Thread A lock thành công
      ▼
Mutex do A sở hữu
      │
      ├── Thread B lock: phải chờ hoặc try-lock thất bại
      │
      │ Thread A unlock
      ▼
Mutex trở lại trạng thái có thể được lấy
      │
      ▼
Thread B hoặc đơn vị khác lấy khóa
~~~

Một mutex thường có vòng đời riêng: khởi tạo, sử dụng, rồi hủy khi chắc chắn không còn thread nào đang giữ hoặc chờ trên nó. Hủy mutex đang được sử dụng có thể là lỗi theo hợp đồng của API.

### 2.3. Ownership của mutex

Nhiều mutex thông thường có quy tắc chỉ thread đã lấy khóa mới được phép nhả khóa. Việc một thread khác gọi unlock có thể là hành vi không hợp lệ, trả lỗi hoặc có hành vi phụ thuộc API.

Ownership giúp xác định:

- Ai chịu trách nhiệm nhả khóa?
- Đường mã nào đang giữ khóa?
- Khóa có được chuyển giao qua thread khác không?
- Khi thread kết thúc bất thường, mutex được xử lý thế nào?

Không nên giả định mọi mutex đều cho phép unlock từ thread khác. Nếu cần cơ chế đánh thức hoặc báo hiệu không gắn với owner, hãy chọn primitive có ngữ nghĩa phù hợp như semaphore hoặc event thay vì dùng mutex sai mục đích.

### 2.4. Blocking và try-lock

Một thao tác lock có thể block thread cho đến khi mutex sẵn sàng. Cơ chế này giảm việc quay vòng tiêu tốn CPU nhưng có thể làm thread chờ lâu.

Try-lock trả kết quả ngay:

~~~text
nếu try_lock(M) thành công:
    thực hiện vùng tới hạn
    unlock(M)
ngược lại:
    thực hiện công việc khác hoặc thử lại sau
~~~

Try-lock có thể hữu ích khi có phương án thay thế trong lúc khóa bận. Nhưng vòng lặp thử liên tục không có backoff vẫn có thể tạo busy waiting và tranh chấp cao.

### 2.5. Mutex và visibility

Mutex không chỉ ngăn hai thread cùng vào vùng tới hạn. Các thao tác lock/unlock theo memory model thường còn tạo quan hệ đồng bộ: thao tác ghi trước khi owner nhả khóa có thể được thread tiếp theo quan sát sau khi lấy cùng mutex.

Đây là lý do khóa có thể bảo vệ cả tính toàn vẹn dữ liệu lẫn khả năng quan sát cập nhật. Tuy nhiên, bảo đảm này chỉ áp dụng khi các bên dùng đúng cùng mutex và tuân thủ hợp đồng đồng bộ.

## 3. Dùng mutex đúng cách

### 3.1. Bảo vệ toàn bộ invariant

Giả sử một tài khoản có hai trường:

~~~text
balance
transaction_count
~~~

Một giao dịch cần cập nhật cả hai trường theo cùng một quy tắc. Nếu chỉ khóa khi cập nhật balance nhưng không bảo vệ transaction_count, thread khác có thể quan sát hai trường không khớp nhau.

Vùng khóa cần bao phủ toàn bộ thao tác cần giữ invariant, nhưng cũng không nên kéo dài sang công việc không cần truy cập trạng thái chung.

### 3.2. Nhả khóa trên mọi đường thoát

Nếu hàm có nhiều nhánh return hoặc có thể phát sinh lỗi, mỗi đường rời vùng tới hạn đều phải bảo đảm mutex được nhả đúng một lần.

~~~text
lock(M)

thử:
    kiểm_tra_điều_kiện()
    nếu không_hợp_lệ:
        trả_về_lỗi
    cập_nhật_trạng_thái()
cuối_cùng:
    unlock(M)
~~~

Đây là mã giả mô tả ý định. Trong một runtime cụ thể, nên dùng cơ chế scope guard, finally, defer hoặc quản lý khóa theo phạm vi để giảm nguy cơ quên unlock khi có return, exception hoặc cancellation.

### 3.3. Không giữ khóa khi làm việc lâu hoặc chờ bên ngoài

Giữ mutex trong lúc gọi mạng, đọc đĩa, chờ người dùng hoặc thực hiện một thao tác chậm có thể làm các thread khác bị chặn lâu. Nếu có thể, hãy:

1. Lấy khóa để đọc hoặc sao chép trạng thái cần thiết.
2. Nhả khóa.
3. Thực hiện I/O hoặc tính toán dài trên bản sao/cấu trúc riêng.
4. Lấy khóa lại để xác minh điều kiện và công bố kết quả.

Khi nhả khóa giữa các bước, trạng thái dùng chung có thể đã thay đổi. Vì vậy, cần kiểm tra phiên bản, predicate hoặc điều kiện hợp lệ trước khi ghi kết quả trở lại.

### 3.4. Giữ vùng tới hạn nhỏ nhưng đủ

Vùng tới hạn quá rộng làm giảm song song và tăng thời gian chờ. Vùng quá hẹp có thể không bảo vệ được invariant hoặc khiến các bước phụ thuộc bị xen kẽ.

Hãy xác định invariant trước, sau đó khóa đúng phạm vi thao tác cần thiết để duy trì invariant đó. Không nên chỉ tối ưu bằng cách rút ngắn số dòng nằm trong lock.

## 4. Recursive mutex và khóa tái nhập

### 4.1. Vấn đề gọi lồng nhau

Một số chương trình có hàm cấp cao gọi hàm cấp thấp; cả hai đều cần bảo vệ cùng một trạng thái. Nếu hàm cấp cao lấy mutex rồi gọi hàm cấp thấp, hàm cấp thấp lại lock chính mutex đó, một mutex không tái nhập thông thường có thể khiến thread tự chờ chính nó.

~~~text
hàm cấp_cao():
    lock(M)
    gọi hàm cấp_thấp()
    unlock(M)

hàm cấp_thấp():
    lock(M)       // cùng thread, cùng mutex
    ...
    unlock(M)
~~~

Với mutex không tái nhập, lần lock thứ hai có thể deadlock vì thread đang giữ khóa lại chờ khóa do chính nó sở hữu.

### 4.2. Recursive mutex là gì?

**Recursive mutex** (còn gọi là reentrant mutex trong một số tài liệu) cho phép owner hiện tại lấy lại cùng mutex nhiều lần. Runtime ghi nhận owner và số lần lock lồng nhau (*recursion count*).

- Lần lock đầu tiên: thread trở thành owner, count tăng lên 1.
- Cùng owner lock lần tiếp theo: count tăng thêm.
- Mỗi lần unlock: count giảm một.
- Chỉ khi count về 0, mutex mới thực sự được nhả cho owner khác.

~~~text
Thread A:
  lock(M)       count = 1
    hàm con:
      lock(M)   count = 2
      unlock(M) count = 1
  unlock(M)     count = 0, mutex được nhả
~~~

Thread khác vẫn phải chờ cho đến khi owner hiện tại cân bằng đủ số lần unlock.

### 4.3. Recursive mutex giải quyết điều gì?

Nó tránh self-deadlock trong một số đường gọi lồng nhau cùng cần mutex. Có thể hữu ích khi:

- Một API công khai khóa trạng thái rồi gọi một helper cũng có hợp đồng tự khóa.
- Callback được gọi đồng bộ trong khi caller đang giữ cùng mutex.
- Cấu trúc đối tượng có nhiều phương thức lồng nhau dùng cùng một khóa và không dễ tách hợp đồng khóa.

Tuy nhiên, recursive mutex chỉ giải quyết việc cùng owner lấy lại khóa. Nó không tự sửa thiết kế callback, dependency hoặc việc gọi mã bên ngoài trong khi giữ khóa.

### 4.4. Recursive mutex không phải khóa đệ quy dữ liệu

Tên recursive nói về việc owner có thể lấy khóa lặp lại, không nói rằng dữ liệu được xử lý theo thuật toán đệ quy hay nhiều thread được vào cùng lúc.

Tại mọi thời điểm, mutex vẫn chỉ có một owner. Các thread khác vẫn bị loại trừ cho đến khi recursion count trở về zero.

### 4.5. Rủi ro khi dùng recursive mutex

- **Che giấu cấu trúc gọi:** khó nhận biết hàm nào đang yêu cầu khóa và ở tầng nào.
- **Khó cân bằng lock/unlock:** mỗi lần lock lồng phải có đúng một lần unlock tương ứng.
- **Vùng khóa kéo dài:** hàm ngoài có thể giữ khóa lâu hơn dự kiến vì hàm trong chỉ giảm recursion count.
- **Reentrancy ngoài dự kiến:** callback hoặc hook có thể gọi ngược vào đối tượng trong lúc trạng thái đang cập nhật dở.
- **Không giải quyết deadlock giữa nhiều mutex:** hai thread vẫn có thể lấy các khóa theo thứ tự đối nghịch.

Recursive mutex có thể làm chương trình dễ chạy qua một số đường gọi lồng, nhưng cũng che khuất việc API đang phụ thuộc vào một khóa được giữ từ tầng gọi bên ngoài.

### 4.6. Khi nào nên cân nhắc thiết kế không tái nhập?

Nếu có thể kiểm soát API, một thiết kế rõ ràng thường là:

- Hàm public lấy khóa một lần.
- Helper nội bộ không tự lấy cùng khóa và ghi rõ yêu cầu caller đã giữ khóa.
- Tách phiên bản hàm locked/unlocked theo quy ước dễ kiểm tra.
- Không gọi callback tùy ý trong lúc trạng thái đang ở giữa một cập nhật.

Cách này làm ownership và phạm vi khóa dễ đọc hơn. Recursive mutex vẫn có chỗ dùng, nhưng nên là lựa chọn có chủ đích khi hợp đồng lồng nhau thực sự cần nó.

## 5. Reader-writer lock (khóa đọc ghi)

### 5.1. Ý tưởng

**Reader-writer lock** (RW lock) phân biệt hai kiểu truy cập:

- **Read/shared lock:** nhiều reader có thể cùng giữ khóa để đọc dữ liệu.
- **Write/exclusive lock:** chỉ một writer được giữ khóa và không có reader hoặc writer khác cùng giữ khóa theo chế độ xung đột.

Mục tiêu là tăng song song khi workload có nhiều lần đọc và ít lần ghi.

~~~text
Nhiều reader:
Reader A ──┐
Reader B ──┼──► [ Shared read lock ] ───► Dữ liệu
Reader C ──┘

Writer:
Writer D ─────► [ Exclusive write lock ] ───► Dữ liệu
               Chờ các reader/writer xung đột
~~~

### 5.2. Quy tắc tương thích

Một RW lock thường có bảng tương thích:

| Người đang giữ | Yêu cầu read mới | Yêu cầu write mới |
|---|---|---|
| Không ai giữ | Có thể được chấp nhận | Có thể được chấp nhận |
| Một hoặc nhiều reader | Có thể được chấp nhận tùy chính sách | Phải chờ |
| Một writer | Phải chờ | Phải chờ |

Chính sách có cho reader mới vào khi writer đang chờ hay không phụ thuộc implementation. Đây là điểm quan trọng vì nó ảnh hưởng fairness và starvation.

### 5.3. Reader lock không có nghĩa dữ liệu bất biến vĩnh viễn

Trong thời gian giữ read lock, reader được bảo đảm theo hợp đồng rằng writer không thể đồng thời thay đổi vùng dữ liệu được bảo vệ. Nhưng sau khi nhả read lock, dữ liệu có thể thay đổi. Nếu reader giữ con trỏ hoặc tham chiếu ra ngoài vùng khóa, lifetime và consistency cần được bảo đảm riêng.

### 5.4. Writer lock có quyền độc quyền

Writer cần quyền độc quyền vì nó có thể thay đổi cấu trúc hoặc dữ liệu. Trong lúc writer giữ khóa, reader mới và writer khác thường phải chờ.

Nếu thao tác ghi rất ngắn nhưng số reader lớn, RW lock có thể giảm tranh chấp giữa các reader. Nếu writer thường xuyên hoặc thời gian ghi dài, reader có thể phải chờ nhiều và lợi ích giảm.

## 6. Chính sách reader preference, writer preference và fairness

### 6.1. Reader preference

Một số RW lock ưu tiên reader: nếu đang có reader giữ khóa, reader mới có thể tiếp tục vào ngay cả khi writer đang chờ.

Ưu điểm là thông lượng đọc cao khi reader liên tục đến. Rủi ro là writer có thể **starvation** nếu không bao giờ có khoảng trống đủ để writer được cấp khóa.

### 6.2. Writer preference

Một số RW lock ưu tiên writer: khi writer đã chờ, reader mới bị chặn để các reader hiện tại kết thúc, sau đó writer có cơ hội lấy khóa.

Cách này giảm nguy cơ writer đói nhưng có thể làm reader mới chờ lâu nếu writer liên tục đến. Chính sách chính xác có thể là writer-preference, phase-fair hoặc biến thể khác.

### 6.3. Fair hoặc FIFO policy

Một RW lock có thể cố gắng phục vụ waiter theo thứ tự đến hoặc theo từng pha để cân bằng reader và writer. Tuy nhiên, từ “fair” không có một định nghĩa triển khai duy nhất; cần đọc hợp đồng của API.

| Chính sách | Ưu tiên | Rủi ro chính |
|---|---|---|
| Reader preference | Tăng cơ hội đọc liên tục | Writer starvation |
| Writer preference | Cho writer chờ cơ hội tiến triển | Reader starvation hoặc độ trễ đọc tăng |
| FIFO/fair | Cân bằng theo thứ tự hoặc pha | Có thể giảm throughput do không gom reader linh hoạt |
| Không cam kết fairness | Tối ưu cho một số workload | Thời gian chờ dài khó dự đoán |

### 6.4. Chọn theo workload

RW lock có thể hữu ích khi:

- Số lần đọc nhiều hơn số lần ghi đáng kể.
- Read section đủ dài để lợi ích chạy đồng thời vượt overhead quản lý reader.
- Reader không giữ khóa quá lâu.
- Writer vẫn có cơ hội được phục vụ theo yêu cầu hệ thống.

Nếu thao tác đọc rất ngắn, mutex đơn giản có thể nhanh hơn vì RW lock phải theo dõi số reader, trạng thái writer và hàng đợi chờ. Cần đo trên workload thực tế thay vì chọn RW lock chỉ vì tỷ lệ đọc cao.

## 7. Nâng cấp và hạ cấp khóa đọc ghi

### 7.1. Upgrade từ read sang write

Một reader có thể phát hiện cần cập nhật dữ liệu. Nó muốn chuyển từ read lock sang write lock. Việc này không đơn giản vì nhiều reader có thể cùng muốn nâng cấp.

Nếu mọi reader đều giữ read lock rồi cùng chờ chuyển sang write lock, không ai nhả read lock để writer có thể lấy quyền độc quyền. Tùy API, thao tác upgrade có thể không được hỗ trợ, có thể phải nhả read lock trước, hoặc dùng một chế độ upgradeable-read riêng.

~~~text
Reader A giữ read lock ── muốn upgrade
Reader B giữ read lock ── muốn upgrade

Mỗi bên chờ bên kia nhả read
        │
        ▼
Có thể deadlock nếu API không có giao thức upgrade an toàn
~~~

### 7.2. Upgradeable read lock

Một số hệ thống cung cấp chế độ đọc có thể nâng cấp (*upgradeable read*), giới hạn số đơn vị giữ chế độ này. Nó cho phép một bên đọc trong khi giữ quyền được nâng cấp theo giao thức của API.

Chế độ này vẫn có thể gây chờ lâu và không nên tự giả định mọi RW lock đều hỗ trợ.

### 7.3. Downgrade từ write sang read

Một writer có thể muốn hoàn tất cập nhật nhưng tiếp tục đọc trạng thái mới. Một số API cho phép hạ từ write lock xuống read lock theo thao tác nguyên tử hoặc giao thức được định nghĩa.

Nếu phải unlock write rồi mới lock read, một writer khác có thể chen vào giữa và thay đổi dữ liệu. Khi đó reader đầu tiên không còn bảo đảm đang đọc đúng phiên bản nó vừa ghi.

### 7.4. Quy tắc an toàn

- Kiểm tra API có hỗ trợ upgrade/downgrade hay không.
- Không tự xây dựng upgrade bằng cách giữ read lock rồi chờ write lock nếu hợp đồng không cho phép.
- Nếu phải nhả read trước khi lấy write, hãy kiểm tra lại predicate sau khi lấy write.
- Dùng một mutex riêng hoặc atomic protocol nếu thao tác kiểm tra-cập nhật cần tính nguyên tử logic.
- Ghi rõ trạng thái và quyền khóa hiện tại để tránh unlock sai chế độ.

## 8. Deadlock và thứ tự lấy khóa

### 8.1. Deadlock là gì?

**Deadlock** xảy ra khi các đơn vị thực thi chờ lẫn nhau theo một chu trình mà không đơn vị nào có thể tiếp tục để giải phóng tài nguyên.

Ví dụ hai mutex:

~~~text
Thread A                         Thread B
--------                         --------
lock(M1)                         lock(M2)
lock(M2)                         lock(M1)
chờ M2                           chờ M1
~~~

A giữ M1 và chờ M2; B giữ M2 và chờ M1. Không bên nào có thể tiếp tục.

### 8.2. Lock ordering

Một cách phòng ngừa là quy định thứ tự toàn cục khi lấy nhiều khóa. Ví dụ, luôn lấy M1 trước M2:

~~~text
Thread A: lock(M1) -> lock(M2)
Thread B: lock(M1) -> lock(M2)
~~~

Khi mọi đường mã tuân thủ cùng thứ tự, chu trình chờ kiểu đảo ngược này được loại bỏ. Với hệ thống lớn, có thể định danh thứ tự theo cấp hoặc theo ID tài nguyên.

### 8.3. Các nguyên nhân deadlock khác

- Giữ khóa rồi chờ I/O hoặc callback có thể cần chính khóa đó.
- Gọi hàm bên ngoài khi đang giữ khóa và hàm đó gọi ngược vào đối tượng.
- Chờ join một thread đang cần mutex mà thread hiện tại giữ.
- Giữ read lock rồi cố upgrade không được hỗ trợ.
- Lock lồng nhau theo thứ tự không nhất quán.

### 8.4. Các điều kiện thường dùng để phân tích deadlock

Deadlock có thể hình thành khi cùng tồn tại:

1. **Mutual exclusion:** tài nguyên không thể được nhiều đơn vị sử dụng độc quyền cùng lúc.
2. **Hold and wait:** một đơn vị giữ tài nguyên trong khi chờ tài nguyên khác.
3. **No preemption:** tài nguyên không thể bị lấy lại cưỡng bức theo cách an toàn.
4. **Circular wait:** tồn tại chu trình chờ giữa các đơn vị.

Phòng ngừa deadlock thường tìm cách phá ít nhất một điều kiện cần thiết, chẳng hạn áp đặt thứ tự khóa, tránh giữ nhiều khóa hoặc dùng try-lock có rollback.

## 9. Mutex, recursive mutex và RW lock: so sánh

| Tiêu chí | Mutex thường | Recursive mutex | Reader-writer lock |
|---|---|---|---|
| Số owner cùng lúc | Một | Một | Nhiều reader hoặc một writer |
| Lấy khóa lồng bởi cùng owner | Thường không được phép | Được phép, có recursion count | Theo chế độ/API; không mặc định hỗ trợ nâng cấp |
| Phù hợp | Bảo vệ trạng thái có đọc/ghi | API lồng nhau cần cùng owner lấy lại khóa | Workload có nhiều reader, ít writer |
| Rủi ro đặc trưng | Deadlock do lock lồng hoặc quên unlock | Mất cân bằng recursion count, che giấu lock nesting | Starvation, upgrade/downgrade phức tạp |
| Chi phí quản lý | Thường đơn giản | Theo dõi owner và số lần lock | Theo dõi reader, writer và chính sách chờ |

### 9.1. Không phải mọi primitive đồng bộ đều là mutex

| Primitive | Mục đích chính |
|---|---|
| Mutex | Loại trừ tương hỗ, thường có ownership |
| Semaphore | Đếm số quyền/tài nguyên hoặc phát tín hiệu; không nhất thiết gắn với owner |
| Condition variable | Cho thread ngủ đến khi predicate có thể thay đổi; thường phối hợp với mutex |
| Spinlock | Chờ bằng cách lặp kiểm tra trong thời gian ngắn; phù hợp một số vùng cực ngắn hoặc ngữ cảnh đặc biệt |
| Reader-writer lock | Cho nhiều reader hoặc một writer theo chế độ |
| Event/latch | Biểu diễn trạng thái hoặc sự kiện để bên khác chờ/quan sát |

Chọn primitive theo ngữ nghĩa cần thiết. Không dùng mutex như một bộ đếm, và không dùng semaphore như mutex nếu hợp đồng ownership của dữ liệu đòi hỏi chủ sở hữu cụ thể.

## 10. Quản lý khóa theo phạm vi và xử lý lỗi

### 10.1. Scope-based cleanup

Một lỗi phổ biến là lấy khóa rồi rời hàm qua một nhánh return hoặc exception mà quên unlock. Khi đó các thread khác có thể chờ vô thời hạn.

Các runtime/thư viện có thể cung cấp cơ chế quản lý khóa theo phạm vi:

- RAII hoặc lock guard: lấy khóa khi tạo guard, nhả khóa khi guard rời phạm vi.
- Finally/defer: đăng ký thao tác unlock luôn chạy khi rời phạm vi được hỗ trợ.
- Scoped lock: lấy một hoặc nhiều mutex và nhả tự động theo vòng đời đối tượng guard.

Mã giả:

~~~text
lock_guard guard(M)

thực_hiện_cập_nhật()
return

Khi rời phạm vi:
  guard tự nhả M
~~~

### 10.2. Không copy ownership guard tùy tiện

Nếu một guard đại diện cho quyền sở hữu khóa, việc sao chép guard có thể khiến hai đối tượng cùng nghĩ mình chịu trách nhiệm unlock. Một số API cấm copy và chỉ cho phép move; một số dùng kiểu dữ liệu khác để quản lý ownership.

Cần tuân theo hợp đồng của guard và tránh tự tạo wrapper làm mất tính duy nhất của quyền sở hữu.

### 10.3. Cancellation và thread termination

Nếu thread bị hủy hoặc kết thúc bất thường trong khi giữ mutex, trạng thái khóa phụ thuộc primitive và chính sách runtime. Mutex thông thường có thể vẫn bị giữ; một số mutex hỗ trợ robust owner-death có thể báo cho thread tiếp theo biết owner đã chết và yêu cầu phục hồi trạng thái.

Không nên giả định runtime tự nhả mọi mutex khi owner kết thúc. Với dữ liệu quan trọng, cần quy trình phục hồi hoặc thiết kế tránh kết thúc cưỡng bức trong critical section.

## 11. Robust mutex và phục hồi sau owner failure

Một số môi trường cung cấp **robust mutex**. Nếu owner chết khi đang giữ khóa, lần lấy khóa tiếp theo có thể nhận trạng thái đặc biệt cho biết mutex nhất quán chưa được bảo đảm.

Bên nhận cần:

1. Biết owner trước đã kết thúc bất thường.
2. Kiểm tra và phục hồi invariant của dữ liệu.
3. Đánh dấu trạng thái nhất quán theo API.
4. Nếu không thể phục hồi, đưa cấu trúc vào trạng thái lỗi hoặc không thể sử dụng.

Robust mutex không tự sửa dữ liệu. Nó chỉ cung cấp tín hiệu để ứng dụng có cơ hội phục hồi. Không phải mutex nào cũng robust, và hành vi cụ thể phụ thuộc hệ điều hành/API.

## 12. Hiệu năng và contention

### 12.1. Lock contention

**Lock contention** xảy ra khi nhiều đơn vị thực thi cùng muốn lấy một khóa đang bận. Khi contention tăng:

- Thread có thể block và phải được đánh thức sau đó.
- Context switch và wake-up tạo overhead.
- CPU time bị tiêu tốn cho đồng bộ thay vì công việc hữu ích.
- Một critical section dài có thể làm nhiều thread xếp hàng.

### 12.2. Lock granularity

- **Coarse-grained locking:** một khóa bảo vệ vùng dữ liệu lớn. Dễ suy luận nhưng giảm khả năng chạy song song.
- **Fine-grained locking:** nhiều khóa bảo vệ các vùng nhỏ. Có thể tăng song song nhưng làm phức tạp thứ tự khóa, ownership và chẩn đoán deadlock.

Chia khóa quá nhỏ không tự động nhanh hơn. Nếu các thread thường xuyên cần nhiều khóa hoặc cùng cập nhật dữ liệu liên quan, chi phí đồng bộ có thể tăng.

### 12.3. Khi nào RW lock chậm hơn mutex?

RW lock phải theo dõi trạng thái reader/writer và chính sách waiter. Nếu read section rất ngắn, chi phí cập nhật bộ đếm reader và đồng bộ có thể cao hơn một mutex đơn giản.

RW lock cũng có thể làm writer chờ lâu, tạo nhiều cache-line traffic trên bộ đếm reader hoặc giảm fairness. Cần benchmark với tỷ lệ đọc/ghi, thời gian critical section và số thread gần với tải thật.

### 12.4. Lock convoy

**Lock convoy** là tình trạng nhiều thread xếp hàng chờ một khóa; khi khóa được nhả, việc đánh thức và chuyển quyền có thể tạo chuỗi chờ kéo dài, đặc biệt nếu thread được đánh thức lại bị preempt hoặc không có CPU ngay.

Giảm convoy có thể cần rút ngắn critical section, giảm số thread cạnh tranh, gom cập nhật, dùng cấu trúc dữ liệu ít khóa hoặc thay đổi cách phân chia công việc. Không nên đổi primitive mà chưa xác định contention thực sự.

## 13. Ví dụ tổng hợp: cache có nhiều lần đọc và ít cập nhật

Giả sử một dịch vụ giữ cấu hình trong cache. Nhiều thread đọc cấu hình để xử lý yêu cầu; một thread nền định kỳ cập nhật cấu hình mới.

### 13.1. Dùng mutex

~~~text
read_config():
    lock(M)
    local = copy(config)
    unlock(M)
    return local

update_config(new_value):
    lock(M)
    config = new_value
    unlock(M)
~~~

Thiết kế đơn giản và dễ suy luận. Các reader vẫn phải tuần tự hóa ở bước copy, dù phần xử lý sau khi có bản sao có thể chạy song song.

### 13.2. Dùng reader-writer lock

~~~text
read_config():
    read_lock(RW)
    local = copy(config)
    read_unlock(RW)
    return local

update_config(new_value):
    write_lock(RW)
    config = new_value
    write_unlock(RW)
~~~

Nhiều reader có thể copy cấu hình cùng lúc. Writer chờ các reader hiện tại kết thúc và cần quyền độc quyền để thay đổi dữ liệu.

### 13.3. Cần chú ý điều gì?

- Nếu cấu hình nhỏ và copy rất nhanh, mutex có thể đủ đơn giản và nhanh.
- Nếu reader rất nhiều và read section đủ dài, RW lock có thể tăng song song.
- Nếu writer cập nhật liên tục, reader có thể chờ lâu tùy chính sách.
- Nếu reader giữ tham chiếu đến cấu hình sau khi nhả read lock, phải bảo đảm lifetime của phiên bản cấu hình đó.
- Một lựa chọn khác là immutable snapshot: tạo phiên bản mới rồi công bố bằng cơ chế đồng bộ, sau đó thu hồi phiên bản cũ khi không còn reader.

Ví dụ cho thấy khóa cần được chọn theo mẫu truy cập và lifetime, không chỉ theo nhãn “nhiều đọc, ít ghi”.

## 14. Chẩn đoán vấn đề liên quan đến khóa

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Thread chờ khóa vô hạn | Deadlock, owner không nhả hoặc owner kết thúc bất thường | Xem lock graph, stack trace và owner state |
| Một thread tự treo khi lock | Tự lấy mutex không tái nhập lần thứ hai | Kiểm tra đường gọi lồng và loại mutex |
| Writer chờ lâu trong RW lock | Reader preference hoặc read section quá dài | Kiểm tra chính sách fairness và thời gian giữ read lock |
| Reader chờ lâu | Writer preference hoặc writer liên tục | Đo phân vị thời gian chờ và chính sách cấp khóa |
| Throughput giảm khi tăng thread | Lock contention hoặc critical section lớn | Đo thời gian chờ lock và tỷ lệ thời gian giữ |
| Lỗi chỉ xuất hiện khi có exception | Một đường thoát quên unlock | Dùng scope guard/finally và kiểm tra mọi đường lỗi |
| Deadlock giữa hai module | Thứ tự lấy nhiều mutex khác nhau | Xây dựng thứ tự khóa toàn cục |
| Dữ liệu vẫn sai dù đã có mutex | Một số đường truy cập không dùng cùng mutex hoặc invariant nằm ngoài vùng khóa | Kiểm tra tất cả reader/writer và phạm vi bảo vệ |
| Callback làm treo ứng dụng | Gọi mã ngoài trong khi giữ khóa, callback gọi ngược vào cùng trạng thái | Tránh callback trong critical section hoặc xác định hợp đồng reentrancy |
| RW lock không nhanh hơn mutex | Read section ngắn, overhead quản lý reader cao hoặc contention writer | Benchmark workload thực tế |

## 15. Quy trình chọn và dùng khóa

1. **Xác định invariant.** Trạng thái nào phải luôn nhất quán sau mỗi critical section?
2. **Liệt kê reader và writer.** Thành phần nào đọc, thành phần nào sửa, có cập nhật đồng thời không?
3. **Xác định ownership.** Ai lấy khóa và ai nhả? Có đường chuyển quyền không?
4. **Chọn primitive tối thiểu.** Mutex cho độc quyền; recursive mutex khi thật sự cần lock lồng cùng owner; RW lock khi nhiều reader có thể chạy đồng thời và writer vẫn được phục vụ.
5. **Xác định fairness.** Writer hay reader có thể starvation không? Có cần timeout hoặc chính sách công bằng không?
6. **Thiết lập thứ tự khóa.** Nếu cần nhiều khóa, áp dụng thứ tự nhất quán.
7. **Bảo vệ mọi đường thoát.** Dùng scope guard/finally/defer hoặc cơ chế tương đương.
8. **Không gọi việc chờ dài trong critical section.** Tách I/O và công việc chậm khỏi vùng khóa khi có thể.
9. **Bảo vệ lifetime.** Không để reader tiếp tục dùng đối tượng sau khi khóa đã nhả nếu writer có thể thu hồi nó.
10. **Đo contention.** Theo dõi thời gian chờ, thời gian giữ, throughput và độ trễ trước khi tối ưu.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Mutex dùng để làm gì?

**Trả lời:** Bảo đảm loại trừ tương hỗ đối với vùng tới hạn hoặc tài nguyên dùng chung, thường bằng cách chỉ cho một owner giữ khóa tại một thời điểm.

**Câu 2.** Vì sao mutex cần quy tắc ownership?

**Trả lời:** Để xác định ai có quyền nhả khóa và tránh một đơn vị khác giải phóng khóa mà nó không sở hữu theo hợp đồng.

**Câu 3.** Recursive mutex khác mutex thường ở đâu?

**Trả lời:** Cùng owner có thể lấy lại recursive mutex nhiều lần; runtime theo dõi recursion count và chỉ nhả thực sự khi số lần unlock cân bằng về zero.

**Câu 4.** Recursive mutex có cho nhiều thread cùng vào critical section không?

**Trả lời:** Không. Nó vẫn có một owner tại một thời điểm; khả năng tái nhập chỉ áp dụng cho chính owner hiện tại.

**Câu 5.** Reader-writer lock cho phép những trường hợp nào?

**Trả lời:** Nhiều reader có thể cùng giữ read lock; write lock thường yêu cầu quyền độc quyền, không có reader hoặc writer xung đột cùng giữ.

**Câu 6.** Reader preference có thể gây vấn đề gì?

**Trả lời:** Writer có thể starvation nếu reader mới liên tục được vào trước khi writer lấy được khóa.

**Câu 7.** Vì sao upgrade từ read sang write có thể deadlock?

**Trả lời:** Nhiều reader cùng giữ read lock và chờ write lock trong khi không bên nào nhả read lock. Cần API upgrade an toàn hoặc giao thức nhả rồi lấy lại và kiểm tra điều kiện.

**Câu 8.** Quy tắc thứ tự khóa giúp phòng ngừa deadlock thế nào?

**Trả lời:** Nếu mọi đường mã lấy nhiều khóa theo cùng thứ tự, nó loại bỏ chu trình chờ do lấy khóa theo thứ tự đối nghịch.

**Câu 9.** RW lock luôn nhanh hơn mutex khi số lần đọc nhiều hơn ghi không?

**Trả lời:** Không. Overhead quản lý reader/writer và thời gian critical section có thể khiến mutex nhanh hơn nếu thao tác đọc rất ngắn hoặc contention thấp.

**Câu 10.** Vì sao cần scope guard hoặc finally khi dùng khóa?

**Trả lời:** Để bảo đảm khóa được nhả trên mọi đường thoát như return, exception hoặc lỗi, tránh làm các thread khác chờ vô hạn.

## 17. Tóm lược tư duy

**Mutex** bảo vệ vùng tới hạn bằng quyền sở hữu độc quyền; owner lấy khóa và phải nhả đúng một lần cho mỗi lần lấy. **Recursive mutex** cho phép cùng owner lấy lại khóa lồng nhau bằng recursion count, nhưng không cho nhiều thread cùng vào và có thể che giấu cấu trúc khóa phức tạp. **Reader-writer lock** cho phép nhiều reader đồng thời hoặc một writer độc quyền, phù hợp với workload đọc nhiều nếu overhead và chính sách fairness đáp ứng yêu cầu.

Các lỗi quan trọng cần tránh gồm quên unlock, unlock sai owner, deadlock do thứ tự khóa, starvation của reader/writer, upgrade không an toàn và giữ khóa trong lúc chờ công việc bên ngoài. Khóa cũng phải phối hợp với lifetime của dữ liệu: nhả khóa không có nghĩa tham chiếu được giữ bên ngoài vẫn hợp lệ.

Hãy bắt đầu từ invariant và mẫu truy cập, chọn primitive có hợp đồng đơn giản nhất đáp ứng yêu cầu, bảo vệ mọi đường thoát và đo contention thực tế. Đó là nền tảng để sử dụng mutex, khóa tái nhập và khóa đọc ghi an toàn trong runtime của chương trình và phần mềm nói chung.
