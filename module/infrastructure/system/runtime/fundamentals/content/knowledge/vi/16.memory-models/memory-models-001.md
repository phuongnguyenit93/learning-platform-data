# Bộ nhớ dùng chung và khả năng quan sát ghi giữa các đơn vị thực thi

Trong một chương trình có nhiều luồng hoặc nhiều đơn vị thực thi, các thành phần có thể cùng truy cập một vùng nhớ. Một đơn vị ghi dữ liệu, đơn vị khác đọc dữ liệu đó. Tuy nhiên, việc một lệnh ghi đã chạy ở nơi này không có nghĩa mọi đơn vị khác sẽ quan sát được ngay lập tức, hoặc sẽ quan sát các lần ghi theo đúng thứ tự mà mã nguồn thể hiện.

**Mô hình bộ nhớ** (*memory model*) mô tả những quy tắc mà runtime, trình biên dịch, CPU và hệ điều hành phải tuân thủ khi nhiều đơn vị thực thi cùng truy cập bộ nhớ. Nó giúp trả lời các câu hỏi: thao tác nào là nguyên tử, khi nào một lần ghi trở nên nhìn thấy được ở nơi khác, thứ tự đọc/ghi nào được phép, và cơ chế đồng bộ nào tạo ra quan hệ thứ tự giữa các thao tác.

Trong module **RUNTIME_FUNDAMENTALS**, chủ đề này nói về runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Các ví dụ dùng khái niệm thread, shared memory và atomic operation ở mức tổng quát; quy tắc chính xác cần tuân theo mô hình của runtime, API đồng bộ và kiến trúc phần cứng đang sử dụng.

## 1. Nhiều đơn vị thực thi cùng truy cập bộ nhớ

### 1.1. Đơn vị thực thi là gì?

Một đơn vị thực thi (*execution unit*) là thành phần có thể tiến triển công việc độc lập với đơn vị khác. Tùy hệ thống, nó có thể là:

- Một thread do hệ điều hành quản lý.
- Một worker thread trong thread pool.
- Một task hoặc coroutine được runtime lập lịch trên các thread.
- Một tiến trình khác cùng ánh xạ một vùng nhớ chia sẻ.
- Một đơn vị xử lý hoặc thiết bị có khả năng truy cập vùng nhớ theo cơ chế của nền tảng.

Không phải mọi task đều có stack hoặc chạy đồng thời trên một lõi riêng. Nhiều task có thể luân phiên trên cùng thread; nhiều thread có thể chạy song song trên các lõi khác nhau.

### 1.2. Shared memory

**Bộ nhớ dùng chung** (*shared memory*) là vùng dữ liệu mà nhiều đơn vị thực thi có thể truy cập theo một cơ chế chia sẻ. Trong cùng tiến trình, các thread thường nhìn thấy cùng không gian địa chỉ và có thể truy cập các đối tượng chung. Giữa các tiến trình, hệ điều hành có thể ánh xạ cùng một vùng vật lý vào nhiều không gian địa chỉ.

~~~text
Thread A ─────┐
              │ đọc / ghi
Thread B ─────┼────────► [ Vùng dữ liệu dùng chung ]
              │
Thread C ─────┘
~~~

Shared memory giúp trao đổi dữ liệu trực tiếp và tránh một số chi phí sao chép thông điệp. Nhưng khi nhiều đơn vị cùng truy cập, hệ thống phải kiểm soát việc cập nhật, thứ tự thao tác và lifetime của dữ liệu.

### 1.3. Shared memory không đồng nghĩa mọi thứ đều được chia sẻ

Trong một tiến trình, mỗi thread thường có stack riêng và trạng thái thực thi riêng, trong khi heap, vùng mã và các đối tượng toàn cục có thể được chia sẻ. Một runtime có thể còn cung cấp vùng lưu trữ cục bộ theo thread (*thread-local storage*) để mỗi thread có bản riêng của một biến.

Giữa các tiến trình, không gian địa chỉ thường được cách ly. Hai tiến trình chỉ cùng truy cập dữ liệu khi hệ điều hành hoặc cơ chế IPC thiết lập vùng chia sẻ, tệp ánh xạ hoặc tài nguyên chung.

Do đó, cần xác định rõ **vùng nào được chia sẻ, ai có quyền truy cập và trong phạm vi nào** trước khi phân tích visibility.

## 2. Khả năng quan sát ghi (write visibility)

### 2.1. Một lần ghi ở A và một lần đọc ở B

Giả sử hai thread cùng truy cập biến dùng chung:

~~~text
Thread A                         Thread B
--------                         --------
shared_value = 42
                                 value = shared_value
~~~

Ta muốn biết Thread B sẽ đọc giá trị nào. Nếu hai thao tác được sắp xếp bằng một cơ chế đồng bộ thích hợp, runtime có thể bảo đảm B quan sát được lần ghi của A theo quy tắc đó. Nếu không có quan hệ đồng bộ, kết quả có thể phụ thuộc vào mô hình bộ nhớ và cách chương trình được biên dịch, thực thi.

### 2.2. Visibility không phải một nút bật/tắt tức thời

Nói một lần ghi “nhìn thấy được” nghĩa là một đơn vị thực thi khác được phép quan sát giá trị mới theo các quy tắc của mô hình bộ nhớ. Điều đó không nhất thiết có nghĩa dữ liệu đã được ghi ngay xuống RAM vật lý.

Giá trị có thể đang nằm trong cache, store buffer hoặc một tầng của hệ thống bộ nhớ. Phần cứng và giao thức cache phối hợp để các lõi quan sát dữ liệu theo những quy tắc nhất định. Mô hình bộ nhớ xác định chương trình được phép dựa vào những quan sát nào.

Vì vậy, cần phân biệt:

- **Visibility:** một lần ghi có thể được quan sát bởi đơn vị thực thi khác.
- **Ordering:** thứ tự tương đối mà các thao tác được phép quan sát.
- **Atomicity:** thao tác có được quan sát như một đơn vị không bị chia cắt hay không.
- **Consistency:** tập quy tắc tổng thể về các quan sát bộ nhớ mà hệ thống cho phép.

Một thao tác có thể nguyên tử nhưng chưa tạo đủ thứ tự để công bố các dữ liệu liên quan khác.

### 2.3. Vì sao đơn vị khác có thể chưa thấy giá trị mới?

Các nguyên nhân có thể gồm:

- Hai đơn vị không thực sự truy cập cùng vùng nhớ hoặc cùng phiên bản dữ liệu.
- Không có quan hệ đồng bộ yêu cầu việc ghi phải được quan sát trước lần đọc.
- Trình biên dịch đã tối ưu hoặc sắp xếp lại các thao tác trong giới hạn mô hình bộ nhớ.
- CPU thực hiện hoặc hoàn tất các thao tác bộ nhớ theo thứ tự khác thứ tự mã nguồn.
- Một đơn vị đang đọc bản sao cũ được giữ trong thanh ghi hoặc cache theo quy tắc phần cứng.
- Dữ liệu được chia sẻ qua tiến trình hoặc thiết bị nhưng thiếu cơ chế đồng bộ phù hợp.

Không nên suy luận visibility chỉ từ việc một thread đã đi qua dòng lệnh ghi. Cần biết thao tác ghi và đọc được kết nối bởi cơ chế đồng bộ nào.

## 3. Vì sao thứ tự mã nguồn có thể khác thứ tự quan sát?

### 3.1. Trình biên dịch có thể tối ưu hóa

Trình biên dịch có thể thay đổi thứ tự hoặc cách thực hiện các thao tác khi việc đó không làm thay đổi hành vi được bảo đảm theo mô hình bộ nhớ của chương trình.

Ví dụ, nếu hai biến chỉ được dùng trong một thread và không có ràng buộc đồng bộ liên quan, trình biên dịch có thể sắp xếp lại các phép ghi để cải thiện hiệu năng. Nếu chương trình dùng biến thường để phối hợp giữa các thread mà không có đồng bộ, nó có thể dựa vào một thứ tự mà trình biên dịch không có nghĩa vụ duy trì.

### 3.2. CPU và hệ thống bộ nhớ cũng có thể sắp xếp thao tác

CPU hiện đại có thể thực hiện nhiều thao tác song song, dùng store buffer, load queue, cache và các kỹ thuật thực thi ngoài thứ tự. Phần cứng vẫn phải tuân thủ mô hình kiến trúc, nhưng mô hình đó có thể cho phép một số lần đọc quan sát thao tác theo thứ tự khác với thứ tự mã nguồn.

~~~text
Mã nguồn trên Thread A:
  ghi X = 1
  ghi Y = 1

Một Thread B khác đọc:
  đọc Y
  đọc X

Nếu thiếu đồng bộ, không nên tự giả định
mọi đơn vị luôn quan sát X trước Y.
~~~

Ví dụ trên chỉ nêu vấn đề ordering. Kết quả thực tế được phép hay không phụ thuộc memory model của runtime và CPU.

### 3.3. Tối ưu hóa không phải hành vi tùy tiện

Trình biên dịch và CPU không được tùy ý làm sai mọi chương trình. Chúng phải tuân thủ hợp đồng của ngôn ngữ/runtime và kiến trúc. Vấn đề xuất hiện khi chương trình dùng thao tác không đồng bộ nhưng lại giả định một thứ tự hoặc visibility mà hợp đồng không bảo đảm.

Mô hình bộ nhớ là hợp đồng chung để cả người viết chương trình lẫn hệ thống thực thi biết những tối ưu hóa và quan sát nào được phép.

## 4. Cache coherence và memory consistency

### 4.1. Cache coherence giải quyết điều gì?

Trên hệ thống nhiều lõi, mỗi lõi có thể lưu bản sao của một cache line. Khi một lõi ghi dữ liệu, giao thức cache coherence phối hợp để các bản sao liên quan không tiếp tục được dùng như những bản sao độc lập mâu thuẫn theo quy tắc coherence.

Ở mức khái niệm, coherence giúp các lõi duy trì một trật tự nhất quán cho các lần ghi vào cùng một vị trí hoặc cache line theo mô hình của kiến trúc.

### 4.2. Coherence không tự giải quyết mọi vấn đề ordering

Cache coherence thường được hiểu là tính nhất quán theo từng vị trí hoặc đơn vị coherence. Nó không tự bảo đảm thứ tự mong muốn giữa nhiều biến khác nhau.

Ví dụ, nếu Thread A ghi X rồi Y, Thread B có thể cần thấy cả hai lần ghi theo một quan hệ thứ tự cụ thể. Việc cache coherence duy trì trật tự ghi của X và của Y riêng rẽ chưa chắc đủ để tạo ra thứ tự giữa X và Y.

**Memory consistency model** mô tả rộng hơn những thứ tự đọc/ghi nào được phép quan sát giữa các vị trí bộ nhớ. Các cơ chế đồng bộ như lock, atomic operation và fence giúp chương trình thiết lập thứ tự cần thiết.

### 4.3. So sánh

| Khái niệm | Câu hỏi được giải quyết |
|---|---|
| Cache coherence | Các lõi phối hợp ra sao khi cùng truy cập và ghi vào cùng vị trí/cache line? |
| Memory consistency | Một đơn vị có thể quan sát các thao tác đọc/ghi ở nhiều vị trí theo thứ tự nào? |
| Synchronization | Chương trình tạo quan hệ thứ tự và phối hợp giữa các đơn vị bằng cách nào? |

Coherence là một phần của nền tảng bộ nhớ, còn consistency là hợp đồng rộng hơn về thứ tự quan sát. Đồng bộ ở cấp chương trình dùng các quy tắc đó để bảo đảm hành vi mong muốn.

## 5. Mô hình bộ nhớ và các bảo đảm chính

### 5.1. Memory model là hợp đồng

Một memory model mô tả những gì chương trình có thể dựa vào khi có nhiều đơn vị thực thi. Các thuộc tính thường được quan tâm:

- **Atomicity:** thao tác có được thực hiện như một đơn vị không bị chia cắt đối với các quan sát được hỗ trợ.
- **Visibility:** dữ liệu được ghi có thể được đơn vị khác quan sát khi nào.
- **Ordering:** các thao tác nào phải được quan sát trước/sau thao tác khác.
- **Synchronization:** thao tác nào tạo quan hệ phối hợp giữa các đơn vị.
- **Data race rules:** hành vi của chương trình khi có truy cập xung đột không được đồng bộ.

Memory model không nhất thiết quy định mọi lần đọc phải thấy lần ghi mới nhất theo thời gian đồng hồ. Nó định nghĩa một tập quy tắc đủ chính xác để xác định những hành vi nào hợp lệ.

### 5.2. Sequential consistency

**Sequential consistency** là mô hình trong đó kết quả thực thi có thể được giải thích như thể mọi thao tác bộ nhớ nguyên tử liên quan xảy ra theo một thứ tự toàn cục duy nhất, đồng thời thứ tự thao tác của từng đơn vị được giữ trong thứ tự đó.

Mô hình này dễ suy luận vì có thể tưởng tượng một chuỗi thao tác tuần tự chung. Tuy nhiên, việc cung cấp bảo đảm mạnh như vậy có thể giới hạn một số tối ưu hóa hoặc yêu cầu chi phí đồng bộ cao hơn.

### 5.3. Relaxed hoặc weak memory ordering

Một số mô hình cho phép nhiều thứ tự quan sát hơn để CPU và compiler có thể tối ưu hiệu năng. Chúng thường cung cấp các thao tác đồng bộ cụ thể để chương trình yêu cầu thứ tự mạnh hơn tại những điểm cần thiết.

Với mô hình yếu, việc chỉ ghi biến A rồi ghi biến B trong một thread không nhất thiết đủ để thread khác quan sát A trước B. Chương trình phải dùng synchronization phù hợp nếu thứ tự đó quan trọng.

### 5.4. Không có một memory model duy nhất cho mọi nền tảng

Có thể có:

- Memory model ở cấp ngôn ngữ hoặc runtime.
- Memory model của ISA/CPU.
- Quy tắc đồng bộ của hệ điều hành.
- Quy tắc của API chia sẻ bộ nhớ hoặc thiết bị.

Mô hình ở cấp cao thường phải bảo đảm không đưa ra hành vi trái với nền tảng bên dưới. Khi sử dụng shared memory qua API đặc biệt, cần xem hợp đồng của chính API đó.

## 6. Data race và race condition

### 6.1. Data race

Một **data race** thường chỉ tình huống nhiều đơn vị thực thi truy cập cùng vị trí bộ nhớ đồng thời hoặc có thể chồng lấn, trong đó ít nhất một truy cập là ghi và các truy cập không được đồng bộ theo quy tắc của memory model.

Ví dụ:

~~~text
Thread A                         Thread B
--------                         --------
shared_count = shared_count + 1
                                 shared_count = shared_count + 1
~~~

Nếu phép tăng không nguyên tử và không có khóa, hai thread có thể cùng đọc giá trị cũ rồi ghi đè kết quả của nhau. Đây là dạng race có thể làm mất cập nhật.

Trong một số memory model, data race trên dữ liệu thường khiến hành vi chương trình không được bảo đảm hoặc rơi vào trạng thái lỗi theo định nghĩa của mô hình. Không nên suy rộng một quy tắc cụ thể của một ngôn ngữ sang mọi runtime.

### 6.2. Race condition rộng hơn data race

**Race condition** là lỗi logic mà kết quả phụ thuộc vào thứ tự hoặc thời điểm các sự kiện xảy ra. Nó có thể tồn tại ngay cả khi mọi truy cập bộ nhớ đều được đồng bộ đúng.

Ví dụ, hai worker cùng kiểm tra một tài khoản còn đủ hạn mức rồi lần lượt thực hiện hai giao dịch. Nếu mỗi bước riêng lẻ có lock nhưng toàn bộ chuỗi kiểm tra-cập nhật không được bảo vệ như một thao tác logic, cả hai giao dịch vẫn có thể cùng vượt qua kiểm tra. Đây là race condition về nghiệp vụ.

### 6.3. Phân biệt

| Khái niệm | Trọng tâm | Có thể xuất hiện khi truy cập bộ nhớ đã đồng bộ? |
|---|---|---|
| Data race | Truy cập xung đột đến cùng vị trí mà thiếu đồng bộ cần thiết | Theo định nghĩa, cần truy cập không được đồng bộ |
| Race condition | Kết quả phụ thuộc thứ tự/thời điểm sự kiện | Có |

Khắc phục data race thường cần atomic hoặc synchronization. Khắc phục race condition còn cần xem lại ranh giới thao tác logic, invariant và thứ tự nghiệp vụ.

## 7. Synchronization tạo quan hệ thứ tự

### 7.1. Mutex hoặc lock

Một mutex cho phép một đơn vị thực thi giữ quyền vào vùng tới hạn tại một thời điểm. Khi một thread cập nhật dữ liệu dưới lock rồi nhả lock, thread khác lấy cùng lock có thể dựa vào bảo đảm đồng bộ của primitive để quan sát cập nhật theo hợp đồng.

~~~text
Thread A                         Thread B
--------                         --------
lock(M)
shared_value = 42
unlock(M)
                                 lock(M)
                                 value = shared_value
                                 unlock(M)
~~~

Để bảo đảm này có hiệu lực, cả hai bên phải dùng đúng cùng cơ chế đồng bộ và truy cập dữ liệu theo quy tắc. Nếu một bên bỏ qua lock, hoặc dùng một lock khác không bảo vệ cùng trạng thái, quan hệ đồng bộ mong muốn có thể không tồn tại.

### 7.2. Happens-before

**Happens-before** là quan hệ thứ tự logic giữa các thao tác. Nếu thao tác A happens-before thao tác B, mô hình bộ nhớ bảo đảm B không được quan sát như thể nó xảy ra trước A theo những quy tắc liên quan.

Quan hệ này có thể được tạo bởi:

- Thứ tự chương trình trong cùng một đơn vị thực thi, theo quy tắc của mô hình.
- Nhả và lấy cùng mutex.
- Ghi atomic với ngữ nghĩa release và đọc atomic tương ứng với ngữ nghĩa acquire.
- Cơ chế barrier hoặc đồng bộ khác được runtime/OS định nghĩa.
- Một số thao tác gửi/nhận thông điệp có hợp đồng đồng bộ.

~~~text
Thread A:
  ghi dữ liệu
      │
      ▼
  thao tác đồng bộ release
      │
      ║ quan hệ đồng bộ
      ▼
Thread B:
  thao tác đồng bộ acquire
      │
      ▼
  đọc dữ liệu

Ghi dữ liệu có quan hệ happens-before với lần đọc
theo điều kiện của primitive đồng bộ.
~~~

Happens-before là công cụ suy luận quan trọng hơn việc đoán thời điểm dữ liệu đi qua cache. Nếu chương trình thiết lập đúng quan hệ này, runtime và CPU phải tuân thủ bảo đảm tương ứng.

### 7.3. Release và acquire

Một thao tác **release** thường công bố các thao tác bộ nhớ trước nó theo thứ tự được memory model quy định. Một thao tác **acquire** tương ứng ngăn các thao tác sau nó bị quan sát như thể xảy ra trước điểm đồng bộ đó.

Khi một acquire đọc được giá trị được công bố bởi release phù hợp, chúng có thể tạo quan hệ synchronizes-with; từ đó các thao tác trước release happens-before các thao tác sau acquire.

Điều kiện liên kết cụ thể phụ thuộc API và memory model. Chỉ dùng một thao tác có tên acquire/release mà không thỏa điều kiện ghép cặp không tự tạo quan hệ cho mọi dữ liệu.

### 7.4. Barrier

Barrier phối hợp nhiều đơn vị thực thi tại một ranh giới. Mỗi đơn vị đến barrier và chờ các đơn vị cần thiết khác đến; khi điều kiện hội tụ thỏa mãn, chúng có thể tiếp tục pha tiếp theo.

~~~text
Pha 1:
Worker A ── tính phần A ──┐
Worker B ── tính phần B ──┼──► Barrier
Worker C ── tính phần C ──┘
                              │
                              ▼
Pha 2:
Các worker đọc kết quả của pha 1
~~~

Barrier thường phù hợp với tính toán chia pha. Nó không tự giải quyết mọi truy cập không liên quan ngoài phạm vi bảo đảm của barrier; cần tuân thủ hợp đồng và cùng tham gia đúng barrier.

## 8. Atomic operation và thứ tự bộ nhớ

### 8.1. Atomicity

Một thao tác nguyên tử (*atomic operation*) được quan sát như một đơn vị theo bảo đảm của primitive. Các đơn vị khác không thấy một trạng thái trung gian bị chia cắt của thao tác đó.

Ví dụ, atomic increment có thể bảo đảm mỗi lần tăng được tính đúng một lần dù nhiều thread cùng thực hiện. Nhưng **atomicity của một biến không tự động làm cho mọi biến liên quan trở nên đồng bộ**.

### 8.2. Các mức ordering thường gặp

Một API atomic có thể cung cấp các mức ordering như:

| Mức khái niệm | Bảo đảm chính | Khi nào cần |
|---|---|---|
| **Relaxed** | Bảo đảm tính nguyên tử của chính thao tác, không tạo ordering mạnh cho dữ liệu khác | Bộ đếm độc lập, thống kê không dùng để công bố dữ liệu khác |
| **Acquire** | Thiết lập ràng buộc ordering cho các thao tác sau điểm acquire | Đọc trạng thái công bố bởi bên khác |
| **Release** | Thiết lập ràng buộc ordering cho các thao tác trước điểm release | Công bố dữ liệu đã chuẩn bị |
| **Acquire-release** | Kết hợp hai hướng trên cho một thao tác read-modify-write phù hợp | Cấu trúc đồng bộ cần cả nhận và công bố |
| **Sequentially consistent** | Thêm một thứ tự toàn cục nhất quán cho các thao tác seq-cst theo mô hình | Khi cần cách suy luận đơn giản và thứ tự mạnh |

Tên và tập ordering có thể khác giữa các API. Không nên chọn ordering yếu chỉ vì nhanh hơn nếu chưa chứng minh được thuật toán vẫn đúng.

### 8.3. Atomic increment không bảo vệ invariant nhiều biến

Giả sử chương trình có hai biến:

~~~text
balance
transaction_count
~~~

Nếu chỉ cập nhật từng biến bằng atomic, một thread khác vẫn có thể quan sát trạng thái trung gian giữa hai cập nhật. Nếu invariant yêu cầu cả hai thay đổi như một giao dịch logic, cần một cơ chế bảo vệ toàn bộ thao tác hoặc một thiết kế dữ liệu phù hợp.

Atomic bảo vệ thao tác được chỉ định; nó không tự biến nhiều thao tác thành một transaction.

### 8.4. Compare-and-swap

**Compare-and-swap (CAS)** là thao tác nguyên tử so sánh giá trị hiện tại với giá trị kỳ vọng; nếu trùng, nó thay bằng giá trị mới, nếu không thì báo thất bại và có thể trả giá trị quan sát được.

~~~text
CAS(location, expected, desired):
  nếu location == expected:
      location = desired
      trả về thành công
  ngược lại:
      trả về thất bại và giá trị hiện tại
~~~

CAS là nền tảng cho nhiều cấu trúc dữ liệu lock-free. Tuy nhiên, thuật toán vẫn phải xử lý retry, ABA problem, lifetime của node và ordering của dữ liệu được công bố.

## 9. Ví dụ công bố dữ liệu giữa hai thread

### 9.1. Trình tự mong muốn

Thread A khởi tạo một cấu trúc dữ liệu rồi báo cho Thread B biết dữ liệu đã sẵn sàng:

~~~text
Thread A                         Thread B
--------                         --------
shared_data.field = 123
ready = true
                                 nếu ready:
                                   đọc shared_data.field
~~~

Ý định là Thread B chỉ đọc cấu trúc sau khi A hoàn tất khởi tạo. Nếu ready và shared_data là dữ liệu thường không được đồng bộ, chương trình không có bảo đảm tổng quát rằng B quan sát ready mới cùng với nội dung đã khởi tạo.

### 9.2. Dùng release/acquire

Một cách tổ chức khái niệm:

~~~text
Thread A:
  shared_data.field = 123
  atomic_store_release(ready, true)

Thread B:
  if atomic_load_acquire(ready) == true:
      value = shared_data.field
~~~

Nếu phép acquire đọc giá trị được công bố bởi release tương ứng, thao tác ghi field trước release happens-before thao tác đọc field sau acquire. Điều đó cho phép B quan sát dữ liệu đã được khởi tạo theo hợp đồng của mô hình.

Ví dụ giả định shared_data không bị thay đổi đồng thời sau khi công bố. Nếu A tiếp tục ghi hoặc nhiều thread cùng cập nhật field, cần thêm quy tắc đồng bộ.

### 9.3. Vì sao chỉ dùng atomic flag relaxed có thể chưa đủ?

Nếu flag chỉ được đọc/ghi bằng thao tác atomic relaxed, bản thân flag không bị rách hoặc mất atomicity. Nhưng relaxed không tạo quan hệ ordering cần thiết cho các thao tác trên shared_data. Thread B có thể quan sát flag mới mà không có bảo đảm acquire/release rằng nội dung được khởi tạo trước đó đã được công bố theo thứ tự cần thiết.

Đây là khác biệt giữa **atomicity của cờ** và **visibility/ordering của dữ liệu được cờ công bố**.

## 10. Ví dụ về thứ tự quan sát: store buffering

Một thí nghiệm tư duy thường dùng hai biến ban đầu bằng zero:

~~~text
Thread A                         Thread B
--------                         --------
X = 1                            Y = 1
r1 = Y                           r2 = X
~~~

Nếu hai thread dùng các phép đọc/ghi thường và không có đồng bộ, một số memory model yếu có thể cho phép cả r1 và r2 đều đọc zero. Mỗi thread đã ghi biến của mình trước khi đọc biến kia trong mã nguồn, nhưng thao tác ghi có thể chưa được quan sát ở thread còn lại trước lần đọc.

Với một mô hình hoặc cơ chế đồng bộ mạnh hơn, kết quả được phép có thể khác. Ví dụ này minh họa vì sao không thể suy ra thứ tự quan sát toàn cục chỉ bằng cách nhìn thứ tự từng đoạn mã.

Đây là litmus test khái niệm. Tính hợp lệ của kết quả cụ thể phụ thuộc memory model, loại thao tác và nền tảng.

## 11. Memory fence và memory barrier

### 11.1. Vai trò

**Memory fence/barrier** là cơ chế đặt ràng buộc thứ tự đối với các thao tác bộ nhớ xung quanh một điểm trong chương trình. Nó có thể ngăn một số thao tác đọc/ghi bị di chuyển qua ranh giới fence theo quy tắc của kiến trúc hoặc API.

~~~text
Các thao tác trước fence
        │
        ▼
   Memory fence
        │
        ▼
Các thao tác sau fence
~~~

Fence hữu ích khi xây dựng primitive đồng bộ hoặc giao tiếp với thiết bị. Tuy nhiên, một fence đứng riêng không nhất thiết tạo quan hệ đồng bộ với thread khác. Thường cần kết hợp nó với atomic operation, lock hoặc giao thức mà memory model định nghĩa.

### 11.2. Fence không đồng nghĩa flush mọi cache

Một hiểu lầm phổ biến là memory fence luôn ghi toàn bộ cache xuống RAM vật lý. Đó không phải ý nghĩa chung của fence. Fence chủ yếu áp đặt ordering theo mô hình; cache coherence và hệ thống bộ nhớ xử lý việc duy trì dữ liệu theo kiến trúc.

Một số thao tác cho thiết bị hoặc bộ nhớ không nhất quán cache có thể cần cache clean/invalidate riêng. Đó là cơ chế khác và phải dùng theo hướng dẫn của nền tảng.

### 11.3. Không tự chế fence thay cho synchronization

Đặt một fence ở một thread mà không có giao thức tương ứng ở thread khác thường không đủ để công bố dữ liệu. Cần dùng primitive có hợp đồng rõ ràng và kiểm tra cả hai phía gửi/nhận.

## 12. Volatile không thay thế đồng bộ giữa các thread

Trong một số môi trường, thuộc tính hoặc từ khóa **volatile** yêu cầu compiler không loại bỏ hoặc gộp một số lần truy cập và có thể mang ý nghĩa đặc biệt với memory-mapped I/O. Tuy nhiên, ý nghĩa cụ thể phụ thuộc ngôn ngữ, compiler và nền tảng.

Không nên mặc định volatile:

- Làm thao tác trở thành atomic.
- Tạo mutex hoặc mutual exclusion.
- Thiết lập quan hệ happens-before.
- Bảo đảm ordering giữa mọi biến thường.
- Làm cho nhiều thread cùng cập nhật dữ liệu một cách an toàn.

Với giao tiếp giữa các thread, hãy dùng atomic hoặc synchronization primitive được memory model hỗ trợ. Với thiết bị hoặc MMIO, dùng API và quy tắc I/O memory riêng của nền tảng.

## 13. Chia sẻ bộ nhớ giữa các tiến trình

### 13.1. Shared mapping

Hai tiến trình thường có không gian địa chỉ riêng. Hệ điều hành có thể ánh xạ cùng một vùng vật lý hoặc cùng một đối tượng backing vào cả hai không gian địa chỉ:

~~~text
Process A address space           Process B address space
┌──────────────────────┐          ┌──────────────────────┐
│ Virtual address A    │          │ Virtual address B    │
│        │             │          │        │             │
└────────┼─────────────┘          └────────┼─────────────┘
         │                                │
         └──────────────┬─────────────────┘
                        ▼
               Shared physical region
~~~

Hai tiến trình có thể ánh xạ vùng chung ở các địa chỉ ảo khác nhau. Vì vậy, không nên truyền trực tiếp một con trỏ ảo từ tiến trình này sang tiến trình khác nếu không có quy tắc chuyển đổi hoặc vùng được ánh xạ ở cùng địa chỉ. Thường nên dùng offset tương đối hoặc handle/ID.

### 13.2. Cần primitive đồng bộ dùng được liên tiến trình

Một mutex chỉ hoạt động trong bộ nhớ riêng của một tiến trình không tự động phối hợp với tiến trình khác. Shared memory giữa tiến trình cần primitive được thiết kế cho process-shared synchronization, semaphore, futex hoặc giao thức IPC phù hợp.

Ngoài visibility, cần xử lý:

- Tiến trình chết khi đang giữ khóa.
- Khởi tạo và hủy cấu trúc đồng bộ dùng chung.
- Khác biệt kiến trúc hoặc ABI giữa các bên.
- Phiên bản cấu trúc dữ liệu và quyền truy cập.
- Khả năng khôi phục nếu một bên dừng giữa thao tác cập nhật.

### 13.3. Shared memory và message passing

| Cách giao tiếp | Cách hoạt động | Điểm cần quản lý |
|---|---|---|
| Shared memory | Nhiều bên truy cập cùng vùng dữ liệu | Đồng bộ, ownership, visibility và lifetime |
| Message passing | Gửi bản tin qua queue/channel/IPC | Thứ tự thông điệp, sao chép/ownership payload, lỗi gửi nhận |

Message passing có thể giảm nhu cầu chia sẻ mutable state trực tiếp, nhưng vẫn cần quy tắc thứ tự và lifetime của thông điệp. Một hệ thống có thể kết hợp cả hai.

## 14. False sharing và chi phí hiệu năng

Hai thread có thể ghi vào hai biến khác nhau nhưng các biến nằm trong cùng cache line. Giao thức coherence phải chuyển quyền sở hữu cache line qua lại giữa các lõi, làm giảm hiệu năng. Hiện tượng này gọi là **false sharing**.

~~~text
Một cache line
┌─────────────────────┬─────────────────────┐
│ counter của Thread A│ counter của Thread B│
└─────────────────────┴─────────────────────┘
       ▲                       ▲
       │                       │
     Core A                  Core B

Hai biến độc lập về logic nhưng cùng cache line.
~~~

False sharing thường không phải data race nếu hai thread truy cập các vị trí riêng biệt và không có alias chồng lấn. Đây chủ yếu là vấn đề hiệu năng do coherence traffic.

Một số cách giảm:

- Đặt dữ liệu cập nhật độc lập ở cache line khác nhau khi có căn cứ đo lường.
- Gom dữ liệu được một thread sở hữu vào cùng vùng.
- Giảm tần suất cập nhật biến dùng chung.
- Dùng local counters rồi gộp theo lô.

Padding có thể giảm false sharing nhưng làm tăng footprint bộ nhớ. Chỉ nên áp dụng khi profiler hoặc benchmark xác nhận đây là nút thắt.

## 15. Quy trình thiết kế truy cập shared memory

Khi nhiều đơn vị thực thi cùng truy cập một vùng nhớ, có thể lần lượt trả lời:

1. **Ai sở hữu dữ liệu?** Xác định owner, reader và writer.
2. **Vùng nào thực sự được chia sẻ?** Phân biệt dữ liệu toàn cục, thread-local, shared mapping và dữ liệu chỉ được truyền qua message.
3. **Có truy cập xung đột không?** Tìm vị trí được nhiều bên đọc/ghi đồng thời.
4. **Invariant nào phải giữ?** Một biến hay nhiều biến phải được cập nhật như một đơn vị logic?
5. **Cơ chế đồng bộ nào phù hợp?** Mutex, atomic, barrier, message passing hoặc immutable data.
6. **Quan hệ ordering nào cần có?** Xác định điểm công bố, điểm nhận và happens-before.
7. **Lifetime được bảo vệ ra sao?** Đảm bảo dữ liệu không bị thu hồi khi còn người đọc/ghi.
8. **Đã đo hiệu năng chưa?** Kiểm tra lock contention, cache misses, false sharing và độ trễ.

### 15.1. Các lựa chọn kiến trúc

| Thiết kế | Ưu điểm | Đánh đổi |
|---|---|---|
| Một lock bảo vệ toàn bộ cấu trúc | Dễ suy luận và bảo vệ invariant | Có thể giảm song song |
| Nhiều lock theo vùng dữ liệu | Tăng khả năng chạy đồng thời | Dễ phát sinh deadlock hoặc thứ tự khóa phức tạp |
| Atomic cho biến độc lập | Chi phí thấp và rõ cho thao tác đơn giản | Khó bảo vệ invariant nhiều biến |
| Immutable data + công bố phiên bản | Reader ít cần khóa sau khi nhận phiên bản | Cần quản lý lifetime và thu hồi phiên bản cũ |
| Message passing | Giảm chia sẻ trạng thái mutable | Có chi phí queue, sao chép và xử lý thông điệp |
| Reader-writer lock | Nhiều reader có thể cùng truy cập | Writer có thể bị đói; overhead có thể lớn |

Không có một lựa chọn tốt nhất cho mọi trường hợp. Chọn cơ chế đơn giản nhất có thể bảo đảm invariant và yêu cầu hiệu năng thực tế.

## 16. Chẩn đoán lỗi visibility và ordering

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Thread đọc giá trị cũ | Thiếu đồng bộ hoặc đọc bản sao không được cập nhật theo hợp đồng | Xem atomic/lock và quan hệ happens-before |
| Cờ báo sẵn sàng đã bật nhưng dữ liệu chưa đúng | Dùng atomic flag nhưng thiếu release/acquire hoặc giao thức công bố | Kiểm tra ordering của cả bên ghi và bên đọc |
| Bộ đếm bị mất cập nhật | Read-modify-write không nguyên tử | Dùng atomic increment hoặc lock |
| Lỗi chỉ xuất hiện trên CPU khác | Memory model/ordering của kiến trúc khác nhau | Kiểm tra giả định về thứ tự và primitive đồng bộ |
| Chạy debug ổn nhưng tối ưu hóa lỗi | Compiler tối ưu dựa trên hợp đồng memory model | Kiểm tra data race và dùng đúng API đồng bộ |
| Hiệu năng giảm khi tăng thread | Lock contention, cache-line bouncing hoặc false sharing | Dùng profiler và đo từng vùng dữ liệu |
| Tiến trình chia sẻ đọc dữ liệu không nhất quán | Thiếu process-shared synchronization hoặc giao thức cập nhật | Kiểm tra shared mapping, offset, lock và crash recovery |
| Dùng fence nhưng lỗi vẫn còn | Fence không được ghép với giao thức đồng bộ phù hợp | Xem lại memory model và dùng primitive có hợp đồng rõ |

Lỗi concurrency có thể khó tái hiện vì phụ thuộc lịch chạy, lõi CPU, tối ưu hóa và tải hệ thống. Test lặp lại không đủ để chứng minh chương trình đúng; cần suy luận từ memory model và kiểm tra bằng công cụ phù hợp.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Shared memory có nghĩa mọi thread luôn thấy giá trị mới nhất ngay lập tức không?

**Trả lời:** Không. Các đơn vị cùng truy cập vùng dữ liệu, nhưng visibility và ordering phụ thuộc memory model và cơ chế đồng bộ.

**Câu 2.** Atomicity, visibility và ordering khác nhau thế nào?

**Trả lời:** Atomicity nói thao tác có bị chia cắt hay không; visibility nói đơn vị khác có thể quan sát ghi khi nào; ordering nói thứ tự tương đối được bảo đảm giữa các thao tác.

**Câu 3.** Cache coherence có thay thế memory consistency không?

**Trả lời:** Không. Coherence phối hợp bản sao dữ liệu tại cùng vị trí/cache line; consistency quy định thứ tự quan sát thao tác trên nhiều vị trí.

**Câu 4.** Data race và race condition có giống nhau không?

**Trả lời:** Không. Data race là truy cập bộ nhớ xung đột thiếu đồng bộ; race condition là lỗi logic phụ thuộc thứ tự hoặc thời điểm sự kiện và có thể tồn tại dù truy cập đã được đồng bộ.

**Câu 5.** Vì sao atomic flag relaxed chưa đủ để công bố một cấu trúc dữ liệu?

**Trả lời:** Relaxed bảo đảm atomicity của flag nhưng không tạo ordering cần thiết giữa việc khởi tạo dữ liệu và việc đọc dữ liệu ở thread khác. Có thể cần release/acquire.

**Câu 6.** Happens-before giúp suy luận điều gì?

**Trả lời:** Nó xác định quan hệ thứ tự logic giữa các thao tác; các thao tác trước trong quan hệ đó được bảo đảm theo thứ tự cần thiết so với thao tác sau.

**Câu 7.** Memory fence có luôn ghi toàn bộ cache xuống RAM không?

**Trả lời:** Không. Fence chủ yếu áp đặt ordering theo memory model. Cache maintenance cho thiết bị hoặc bộ nhớ không coherent là cơ chế riêng.

**Câu 8.** Volatile có thay thế mutex hoặc atomic không?

**Trả lời:** Không nên mặc định như vậy. Ý nghĩa volatile phụ thuộc nền tảng và thường không tự tạo atomicity hay happens-before giữa thread.

**Câu 9.** Vì sao shared memory liên tiến trình thường cần offset thay vì con trỏ trực tiếp?

**Trả lời:** Cùng vùng vật lý có thể được ánh xạ ở địa chỉ ảo khác nhau trong mỗi tiến trình, nên giá trị con trỏ của tiến trình này không nhất thiết hợp lệ trong tiến trình kia.

**Câu 10.** False sharing có nhất thiết là data race không?

**Trả lời:** Không. Hai thread có thể cập nhật các biến riêng biệt nhưng cùng cache line; coherence traffic làm giảm hiệu năng dù không có truy cập xung đột đến cùng vị trí.

## 18. Tóm lược tư duy

Shared memory cho phép nhiều đơn vị thực thi cùng truy cập dữ liệu, nhưng **cùng nhìn thấy một vùng địa chỉ không tự bảo đảm nhìn thấy cùng giá trị theo cùng thứ tự**. Trình biên dịch và CPU có thể tối ưu hóa hoặc sắp xếp thao tác trong phạm vi memory model. Cache coherence giúp phối hợp các bản sao dữ liệu, còn memory consistency quy định thứ tự quan sát rộng hơn.

Muốn công bố ghi một cách đáng tin cậy, chương trình cần dùng synchronization phù hợp: lock, atomic operation với ordering thích hợp, barrier hoặc giao thức message passing. Happens-before giúp xác định dữ liệu nào được bảo đảm nhìn thấy sau điểm đồng bộ. Atomicity của một biến không tự bảo vệ invariant nhiều biến; volatile cũng không mặc nhiên thay thế atomic hay mutex.

Khi thiết kế runtime hoặc chương trình đồng thời, hãy xác định vùng dữ liệu được chia sẻ, quyền sở hữu, các truy cập xung đột, invariant và quan hệ ordering cần có. Dùng cơ chế đơn giản nhất đáp ứng các bảo đảm đó, rồi đo hiệu năng thực tế. Đây là nền tảng để hiểu khả năng quan sát ghi giữa các đơn vị thực thi trong runtime của phần mềm nói chung.
