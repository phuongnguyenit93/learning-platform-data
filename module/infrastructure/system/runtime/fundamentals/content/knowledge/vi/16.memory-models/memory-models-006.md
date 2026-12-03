# Thao tác nguyên tử đọc, ghi, cập nhật và so sánh trao đổi

## 1. Vì sao thao tác nguyên tử quan trọng?

Khi chỉ có một luồng thực thi, chương trình thường có thể đọc một giá trị, tính toán rồi ghi kết quả mà không phải lo một luồng khác thay đổi dữ liệu giữa chừng. Trong chương trình đa luồng hoặc đa lõi, nhiều luồng có thể cùng truy cập một vùng nhớ. Nếu một thao tác bị xen kẽ với thao tác khác, kết quả có thể khác với điều mà mỗi luồng tưởng rằng mình đã thực hiện.

Ví dụ, hai luồng cùng tăng một bộ đếm:

~~~text
counter = 10

Thread A: đọc counter -> 10
Thread B: đọc counter -> 10
Thread A: tính 10 + 1, ghi 11
Thread B: tính 10 + 1, ghi 11
~~~

Kết quả cuối là 11, dù hai luồng đã yêu cầu tăng hai lần. Một thao tác tăng thông thường có thể gồm nhiều bước đọc, tính và ghi; nếu không được bảo vệ, các bước đó có thể xen kẽ.

**Thao tác nguyên tử (atomic operation)** cung cấp một đơn vị thao tác mà các luồng khác quan sát như một hành động không bị chia cắt theo hợp đồng của mô hình bộ nhớ. Các thao tác nguyên tử thường được dùng để đọc, ghi, cập nhật hoặc điều kiện hóa việc thay đổi một giá trị dùng chung.

Trong module **RUNTIME_FUNDAMENTALS**, runtime là các cơ chế và dịch vụ phục vụ việc thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Bài này trình bày tính nguyên tử và các quy tắc phối hợp bộ nhớ ở mức khái niệm. Tên API, tập lệnh CPU và mức bảo đảm cụ thể phụ thuộc runtime, hệ điều hành, kiến trúc và mô hình bộ nhớ của nền tảng.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích tính nguyên tử và phân biệt nó với thao tác đọc/ghi thông thường.
2. Phân biệt atomic load, atomic store, read-modify-write và compare-and-swap.
3. Mô tả vai trò của memory ordering trong việc đồng bộ dữ liệu giữa các luồng.
4. Nhận biết data race, lost update, tearing và những lỗi phối hợp bộ nhớ thường gặp.
5. Giải thích lock-free, wait-free, contention và ABA ở mức khái niệm.
6. Chọn thao tác nguyên tử hoặc cơ chế đồng bộ phù hợp với yêu cầu của chương trình.

## 2. Tính nguyên tử là gì?

Một thao tác được gọi là **nguyên tử** khi nó được xem như một đơn vị không thể bị quan sát ở trạng thái thực hiện dở dang theo hợp đồng của hệ thống. Các luồng khác quan sát được thao tác như thể nó xảy ra tại một điểm duy nhất trong thứ tự thực thi được mô hình bộ nhớ cho phép.

Điều này không có nghĩa CPU chỉ thực hiện đúng một lệnh máy. Một API nguyên tử có thể được triển khai bằng một hoặc nhiều lệnh phần cứng, bằng cơ chế khóa nội bộ hoặc bằng một giao thức runtime. Điều quan trọng là hành vi quan sát được đáp ứng bảo đảm nguyên tử đã công bố.

### 2.1. Ví dụ: ghi một giá trị nguyên tử

Giả sử một biến dùng chung được cập nhật bằng atomic store:

~~~text
atomicStore(sharedState, READY)
~~~

Một luồng khác đọc cùng biến bằng atomic load sẽ quan sát một giá trị hợp lệ theo thứ tự nguyên tử được quy định. Nó không nhìn thấy một nửa giá trị cũ ghép với một nửa giá trị mới nếu thao tác và độ rộng đó được API bảo đảm là nguyên tử.

### 2.2. Tính nguyên tử không đồng nghĩa với giao dịch nhiều bước

Một phép cập nhật nguyên tử thường bảo vệ một thao tác hoặc một vị trí bộ nhớ trong phạm vi đã định. Nó không tự động làm cho cả nhóm thao tác trở thành một giao dịch:

~~~text
atomicStore(accountA, accountA - 100)
atomicStore(accountB, accountB + 100)
~~~

Hai thao tác trên riêng lẻ có thể là nguyên tử, nhưng một luồng khác vẫn có thể quan sát trạng thái chỉ mới trừ tiền ở A mà chưa cộng tiền ở B. Nếu cần bảo toàn bất biến trên nhiều biến, cần một cơ chế đồng bộ hoặc giao dịch phù hợp.

### 2.3. Điểm tuyến tính hóa (linearization point)

Trong nhiều thuật toán đồng thời, ta cần xác định thời điểm logic mà thao tác nguyên tử được xem như đã xảy ra. Điểm đó gọi là **linearization point**. Nó có thể nằm bên trong một lệnh phần cứng hoặc một đoạn triển khai đồng bộ.

Khái niệm này giúp lập luận rằng nhiều thao tác đồng thời có thể được sắp thành một thứ tự hợp lệ, trong đó mỗi thao tác dường như xảy ra trọn vẹn tại một thời điểm, dù các thao tác thực tế chồng lấp về thời gian.

## 3. Atomic load: đọc nguyên tử

**Atomic load** đọc giá trị từ một vị trí bộ nhớ được khai báo hoặc xử lý theo quy tắc nguyên tử. Kết quả là một giá trị hoàn chỉnh theo độ rộng và hợp đồng của thao tác.

~~~text
value = atomicLoad(sharedCounter)
~~~

Nếu nhiều luồng cùng đọc và ghi vị trí đó bằng các thao tác nguyên tử tương thích, mỗi lần load quan sát một giá trị thuộc thứ tự sửa đổi hợp lệ của vị trí. Nó không nhất thiết nhận được giá trị mới nhất theo đồng hồ thực; điều đó còn phụ thuộc memory ordering và đồng bộ giữa các luồng.

### 3.1. Đọc nguyên tử không tự bảo đảm dữ liệu liên quan đã sẵn sàng

Giả sử một luồng ghi dữ liệu vào buffer rồi cập nhật cờ ready. Luồng khác chỉ đọc cờ bằng thao tác nguyên tử nhưng dùng thứ tự bộ nhớ không đủ mạnh, nó có thể không có bảo đảm cần thiết về việc nhìn thấy nội dung buffer.

Atomic load giải quyết tính nguyên tử của chính thao tác đọc biến cờ. Để biến cờ còn đóng vai trò đồng bộ hóa dữ liệu khác, cần chọn thứ tự bộ nhớ phù hợp, thường là acquire ở phía đọc kết hợp với release ở phía ghi.

### 3.2. Đọc nhiều biến không tạo thành một ảnh chụp nguyên tử

Nếu đọc A rồi đọc B bằng hai atomic load riêng, một luồng khác có thể cập nhật giữa hai lần đọc. Kết quả có thể gồm A từ trạng thái trước và B từ trạng thái sau. Nếu cần một ảnh chụp nhất quán của nhiều giá trị, cần một giao thức đồng bộ, versioning, seqlock, khóa hoặc cấu trúc nguyên tử lớn hơn nếu nền tảng hỗ trợ.

## 4. Atomic store: ghi nguyên tử

**Atomic store** ghi một giá trị mới vào vị trí nguyên tử theo cách các thao tác nguyên tử khác quan sát được như một lần cập nhật trọn vẹn:

~~~text
atomicStore(sharedState, STOPPING)
~~~

Store nguyên tử hữu ích cho cờ trạng thái, giá trị cấu hình đơn giản hoặc việc công bố một trạng thái mới. Tuy nhiên, ghi nguyên tử không tự động bảo đảm rằng các dữ liệu khác được ghi trước đó cũng đã được công bố đúng thứ tự cho luồng đọc.

### 4.1. Store không phải phép cập nhật có điều kiện

Nếu hai luồng cùng store vào một biến, giá trị cuối phụ thuộc thứ tự các store trong thứ tự sửa đổi được hệ thống xác lập. Một store không kiểm tra giá trị trước đó. Nếu yêu cầu là “chỉ thay đổi nếu giá trị hiện tại vẫn bằng X”, cần thao tác read-modify-write như compare-and-exchange.

### 4.2. Ghi nguyên tử và giá trị bị ghi đè

Atomic store ngăn thao tác ghi bị xé theo bảo đảm của nó, nhưng không ngăn một luồng ghi đè kết quả của luồng khác. Nếu hai luồng ghi hai trạng thái khác nhau, cả hai store có thể thành công và một giá trị sẽ đứng sau giá trị kia. Cần thiết kế chính sách xung đột nếu không thể chấp nhận việc ghi đè.

## 5. Read-modify-write: đọc, tính và ghi như một thao tác

**Read-modify-write (RMW)** là nhóm thao tác nguyên tử đọc giá trị hiện tại, tính giá trị mới và ghi lại trong một đơn vị nguyên tử. Các thao tác thường gặp gồm:

- Atomic increment/decrement.
- Atomic add/subtract.
- Atomic exchange.
- Bitwise AND, OR, XOR nguyên tử.
- Compare-and-exchange.

### 5.1. Tăng bộ đếm nguyên tử

~~~text
atomicFetchAdd(counter, 1)
~~~

Thao tác này đọc giá trị hiện tại, cộng 1 và cập nhật vị trí như một thao tác nguyên tử. Nếu hai luồng cùng thực hiện, cả hai lần tăng đều được sắp thứ tự; bộ đếm tăng tổng cộng hai đơn vị.

Nếu giá trị ban đầu là 10, sau hai lần tăng nguyên tử kết quả là 12. Điều này khác với chuỗi load, cộng và store riêng rẽ không có đồng bộ.

### 5.2. Exchange nguyên tử

~~~text
oldValue = atomicExchange(state, NEW_VALUE)
~~~

Exchange thay giá trị hiện tại bằng giá trị mới và trả về giá trị cũ trong cùng một thao tác nguyên tử. Nó hữu ích khi cần thay thế một trạng thái và đồng thời biết trạng thái trước đó.

### 5.3. Cập nhật bit nguyên tử

Một số trạng thái được lưu dưới dạng bit flags. Các phép OR/AND/XOR nguyên tử cho phép bật, tắt hoặc đảo một tập bit mà không làm mất cập nhật của luồng khác trên cùng vị trí, trong phạm vi thao tác được bảo đảm.

~~~text
atomicFetchOr(flags, READY_BIT)
atomicFetchAnd(flags, NOT_READY_MASK)
~~~

Nếu nhiều luồng cùng cập nhật các bit khác nhau, RMW nguyên tử giúp kết hợp cập nhật theo thứ tự hợp lệ. Tuy nhiên, cần định nghĩa rõ bit nào thuộc thành phần nào và thao tác nào có quyền xóa một cờ.

## 6. Compare-and-swap và compare-and-exchange

**Compare-and-swap (CAS)** hoặc **compare-and-exchange (compare-exchange)** là thao tác nguyên tử có điều kiện:

1. Đọc giá trị hiện tại.
2. So sánh với giá trị kỳ vọng.
3. Nếu bằng nhau, thay bằng giá trị mới.
4. Nếu không bằng, giữ nguyên giá trị hiện tại và báo thất bại, thường kèm giá trị quan sát được.

Mã giả:

~~~text
success = compareExchange(
    location,
    expectedValue,
    desiredValue
)
~~~

CAS thường được dùng để xây dựng thuật toán cập nhật không cần khóa, ví dụ thay con trỏ đầu danh sách, cập nhật trạng thái hoặc triển khai bộ đếm phức tạp.

### 6.1. Ví dụ cập nhật có điều kiện

Giả sử trạng thái chỉ được chuyển từ IDLE sang RUNNING nếu chưa có luồng nào khác nhận công việc:

~~~text
success = compareExchange(state, IDLE, RUNNING)

if success:
    performTask()
else:
    reportAlreadyClaimed()
~~~

Chỉ một luồng có thể đổi thành công từ IDLE sang RUNNING nếu các luồng khác cũng dùng giao thức nguyên tử tương ứng. Những luồng còn lại thấy trạng thái đã thay đổi và không nhận công việc đó.

### 6.2. CAS loop

Nếu giá trị mới phụ thuộc vào giá trị hiện tại, chương trình có thể dùng vòng lặp:

~~~text
while true:
    oldValue = atomicLoad(counter)
    newValue = calculateNext(oldValue)

    if compareExchange(counter, oldValue, newValue):
        break
~~~

Nếu luồng khác thay đổi counter sau lần load, CAS thất bại. Vòng lặp đọc lại giá trị mới và tính lại. Cách này bảo đảm phép cập nhật chỉ được áp dụng khi giá trị hiện tại vẫn khớp với giá trị mà phép tính dựa vào.

Vòng lặp có thể thử lại nhiều lần khi cạnh tranh cao. Nó không tự động bảo đảm mỗi luồng hoàn tất trong một số bước hữu hạn.

### 6.3. Weak và strong compare-exchange

Một số API cung cấp hai dạng:

- **Strong compare-exchange:** chỉ thất bại khi giá trị hiện tại không khớp với expected theo quy tắc so sánh.
- **Weak compare-exchange:** có thể thất bại giả (spurious failure) ngay cả khi giá trị phù hợp, tùy nền tảng.

Weak form thường được dùng trong vòng lặp retry, nơi thất bại giả chỉ khiến thử lại. Strong form thuận tiện khi một lần thất bại phải được diễn giải trực tiếp là giá trị không còn như mong đợi. Tên gọi và bảo đảm cụ thể phụ thuộc API.

### 6.4. Expected value có thể được cập nhật khi thất bại

Một số API compare-exchange ghi giá trị thực tế quan sát được trở lại biến expected khi phép so sánh thất bại. Khi dùng API cụ thể, cần đọc rõ hợp đồng để không vô tình tiếp tục với giá trị kỳ vọng cũ.

## 7. Tính nguyên tử và thứ tự bộ nhớ là hai vấn đề khác nhau

Một thao tác nguyên tử có thể bảo đảm rằng giá trị của chính nó không bị xé hoặc cập nhật bị mất. Nhưng trong chương trình đồng thời, còn cần biết **các thao tác đọc/ghi khác được phép xuất hiện theo thứ tự nào và khi nào dữ liệu của luồng này trở nên nhìn thấy với luồng khác**.

Đó là vai trò của **memory ordering (thứ tự bộ nhớ)**.

Ví dụ, luồng A ghi dữ liệu rồi bật cờ:

~~~text
payload = prepareData()
atomicStore(ready, true)
~~~

Luồng B chờ cờ rồi đọc dữ liệu:

~~~text
if atomicLoad(ready):
    consume(payload)
~~~

Chỉ biết ready được đọc/ghi nguyên tử chưa đủ để kết luận payload luôn được công bố đúng cách. Cần một quan hệ đồng bộ phù hợp giữa store và load.

## 8. Acquire và release

Hai khái niệm thường dùng để công bố dữ liệu giữa các luồng là **release** và **acquire**.

- **Release:** thao tác ghi công bố trạng thái sau các thao tác trước đó trong luồng theo quy tắc mô hình bộ nhớ.
- **Acquire:** thao tác đọc nhận trạng thái đã được công bố; khi nó đồng bộ với release tương ứng, các thao tác trước release trở nên nhìn thấy theo quan hệ happens-before.

Ví dụ:

~~~text
Thread A:
    payload = prepareData()
    atomicStoreRelease(ready, true)

Thread B:
    if atomicLoadAcquire(ready):
        consume(payload)
~~~

Nếu load acquire đọc giá trị được công bố bởi store release tương ứng, mô hình bộ nhớ tạo quan hệ đồng bộ để Thread B có thể đọc payload đã được chuẩn bị trước khi cờ ready được công bố.

### 8.1. Acquire/release không phải khóa độc quyền

Acquire/release không tự ngăn nhiều luồng cùng vào một vùng xử lý. Chúng thiết lập thứ tự và khả năng nhìn thấy dữ liệu khi các thao tác ghép cặp đúng. Nếu cần chỉ một luồng được sửa một cấu trúc tại một thời điểm, có thể cần CAS, mutex hoặc giao thức khác.

### 8.2. Release không có nghĩa dữ liệu đã ghi xuống thiết bị lưu trữ

Memory ordering nói về thứ tự và khả năng quan sát giữa các luồng trong mô hình bộ nhớ. Nó không đồng nghĩa flush xuống ổ đĩa, gửi dữ liệu qua mạng hoặc đồng bộ với thiết bị ngoại vi. Các yêu cầu đó cần API I/O và bảo đảm lưu trữ riêng.

## 9. Các mức memory ordering thường gặp

Một số mô hình bộ nhớ cung cấp nhiều mức thứ tự. Tên và chi tiết chính xác khác nhau theo API, nhưng có thể hiểu khái quát:

| Mức | Bảo đảm khái quát | Trường hợp thường dùng |
| --- | --- | --- |
| **Relaxed** | Thao tác vẫn nguyên tử và có thứ tự sửa đổi riêng cho vị trí đó, nhưng không tạo đồng bộ công bố dữ liệu khác | Bộ đếm thống kê hoặc giá trị độc lập khi không cần đồng bộ dữ liệu liên quan |
| **Acquire** | Ngăn các thao tác sau bị sắp xếp trước điểm acquire theo quy tắc mô hình; có thể nhận dữ liệu đã công bố bởi release | Đọc cờ hoặc trạng thái dùng để nhận dữ liệu đã được công bố |
| **Release** | Đảm bảo các thao tác trước được công bố trước thao tác release theo quan hệ đồng bộ | Ghi dữ liệu rồi công bố trạng thái sẵn sàng |
| **Acquire-release** | Kết hợp acquire và release cho một thao tác RMW | Trao đổi trạng thái mà luồng vừa nhận vừa công bố cập nhật |
| **Sequentially consistent** | Bổ sung một thứ tự toàn cục nhất quán cho các thao tác seq_cst theo mô hình | Khi cần mô hình suy luận đơn giản hơn và chi phí cho phép |

Không phải mọi thao tác đều cho phép mọi mức ordering. Ví dụ, một store thuần túy không có ý nghĩa acquire; một load thuần túy không có ý nghĩa release. RMW có thể hỗ trợ cả hai phía.

### 9.1. Relaxed vẫn là nguyên tử

Relaxed không có nghĩa thao tác không nguyên tử hoặc tùy ý đọc giá trị rách. Nó vẫn giữ tính nguyên tử và thứ tự sửa đổi của vị trí được thao tác. Điều nó không cung cấp là quan hệ đồng bộ để công bố các truy cập bộ nhớ khác.

Ví dụ, bộ đếm số lần thử có thể chỉ cần atomic increment relaxed nếu mục tiêu là thống kê và không dùng bộ đếm làm tín hiệu để đọc dữ liệu khác.

### 9.2. Sequential consistency

Sequential consistency (seq_cst) giúp lập luận bằng một thứ tự tổng thể mà các thao tác seq_cst xuất hiện nhất quán đối với các luồng. Đây là lựa chọn dễ suy luận hơn trong nhiều trường hợp, nhưng có thể hạn chế một số tối ưu hóa hoặc làm tăng chi phí tùy nền tảng.

Seq_cst không biến một chuỗi nhiều thao tác thành giao dịch và không tự bảo vệ dữ liệu không nguyên tử khác nếu chương trình vẫn có data race.

### 9.3. Chọn ordering tối thiểu nhưng đúng

Ordering quá yếu có thể tạo lỗi khó tái hiện; ordering mạnh hơn mức cần thiết có thể làm giảm hiệu năng. Nên bắt đầu từ giao thức rõ ràng, xác định quan hệ dữ liệu cần công bố, rồi chọn mức bảo đảm nhỏ nhất vẫn đúng. Nếu chưa thể chứng minh ordering yếu hơn là an toàn, hãy dùng cơ chế đơn giản hơn hoặc mức ordering mạnh hơn theo khuyến nghị của nền tảng.

## 10. Data race và thao tác nguyên tử

**Data race** là tình huống nhiều luồng truy cập cùng một vị trí dữ liệu đồng thời, có ít nhất một thao tác ghi và thiếu đồng bộ theo quy tắc của mô hình bộ nhớ. Tùy nền tảng, data race có thể làm chương trình có hành vi không được bảo đảm.

Ví dụ:

~~~text
sharedValue = 0

Thread A: sharedValue = 1
Thread B: print(sharedValue)
~~~

Nếu hai thao tác không được bảo vệ và có thể xảy ra đồng thời, chương trình có data race trong các mô hình yêu cầu đồng bộ cho truy cập xung đột.

### 10.1. Dùng atomic cho cùng vị trí

~~~text
atomicStore(sharedValue, 0)

Thread A: atomicStore(sharedValue, 1)
Thread B: value = atomicLoad(sharedValue)
~~~

Các thao tác trên cùng vị trí dùng giao diện nguyên tử tương thích. Load nhận một giá trị hợp lệ theo thứ tự nguyên tử, dù có thể thấy 0 hoặc 1 tùy thứ tự.

### 10.2. Không trộn truy cập atomic và non-atomic tùy tiện

Nếu một luồng dùng atomic store trong khi luồng khác đọc cùng vị trí bằng thao tác thường không được đồng bộ, chương trình có thể vẫn vi phạm mô hình bộ nhớ. Cần tuân thủ hợp đồng nhất quán: mọi truy cập đồng thời xung đột phải được bảo vệ bằng cùng một giao thức đồng bộ phù hợp.

### 10.3. Atomic không thay thế mọi khóa

Atomic phù hợp với trạng thái nhỏ và thao tác đơn giản. Khi một cấu trúc có nhiều trường phải thay đổi cùng nhau, mutex hoặc giao dịch thường dễ chứng minh đúng hơn. Cố dùng nhiều biến atomic riêng để thay một khóa có thể tạo ra trạng thái trung gian không hợp lệ.

## 11. Tearing và độ rộng của thao tác

**Tearing** là hiện tượng một lần đọc quan sát một phần dữ liệu cũ và một phần dữ liệu mới do thao tác ghi bị chia thành nhiều phần mà người đọc có thể xen vào.

Ví dụ khái niệm với một giá trị rộng:

~~~text
Giá trị cũ: [ phần cao A ][ phần thấp A ]
Giá trị mới: [ phần cao B ][ phần thấp B ]

Nếu ghi bị chia cắt và đọc xen vào:
              [ phần cao B ][ phần thấp A ]
~~~

Một API atomic bảo đảm thao tác nguyên tử trong độ rộng và điều kiện mà nó công bố, giúp tránh tearing ở vị trí đó.

### 11.1. Không giả định mọi kích thước đều lock-free hoặc nguyên tử

Nền tảng thường có các độ rộng nguyên tử được hỗ trợ trực tiếp. Đối với độ rộng lớn hơn, căn chỉnh không phù hợp hoặc kiểu dữ liệu đặc biệt, runtime có thể dùng khóa nội bộ hoặc không hỗ trợ thao tác đó.

Vì vậy:

- Kiểm tra độ rộng được API bảo đảm.
- Tuân thủ yêu cầu alignment.
- Không giả định một kiểu dữ liệu lớn luôn được xử lý bằng một lệnh CPU.
- Phân biệt “nguyên tử theo hợp đồng” với “lock-free theo triển khai”.

### 11.2. Alignment

Một số kiến trúc yêu cầu địa chỉ được căn chỉnh theo độ rộng để hỗ trợ thao tác nguyên tử hiệu quả hoặc đúng quy tắc. Truy cập nguyên tử không căn chỉnh có thể chậm, cần cơ chế đặc biệt hoặc không được hỗ trợ.

Hãy tuân thủ yêu cầu căn chỉnh của API và nền tảng thay vì tự suy luận từ cách một biến được bố trí trong bộ nhớ.

## 12. Lock-free, wait-free và progress guarantee

Thao tác nguyên tử thường được dùng để xây dựng cấu trúc dữ liệu không cần khóa, nhưng không phải mọi thao tác atomic đều có cùng bảo đảm tiến triển.

- **Blocking:** một luồng có thể phải chờ luồng khác nhả khóa hoặc hoàn thành một thao tác.
- **Lock-free:** hệ thống bảo đảm rằng trong một số bước hữu hạn, ít nhất một luồng trong nhóm tiếp tục hoàn thành thao tác; một luồng riêng lẻ vẫn có thể phải thử lại nhiều lần.
- **Wait-free:** mỗi thao tác của từng luồng hoàn tất trong một số bước bị chặn trên, không phụ thuộc việc các luồng khác có tiếp tục hay không.
- **Obstruction-free:** một luồng có thể hoàn tất nếu được chạy một mình đủ lâu, không bị cạnh tranh cản trở.

Đây là các bảo đảm về tiến triển, không phải thước đo đơn giản về tốc độ. Một thuật toán lock-free có thể chậm hơn mutex trong tải thực tế, đặc biệt khi cạnh tranh cao.

### 12.1. Atomic không đồng nghĩa lock-free

Một API có thể bảo đảm tính nguyên tử bằng khóa nội bộ nếu phần cứng không hỗ trợ trực tiếp độ rộng hoặc thao tác đó. Khi ấy thao tác vẫn nguyên tử theo hợp đồng, nhưng không lock-free.

Nếu yêu cầu hệ thống bắt buộc lock-free hoặc wait-free, cần kiểm tra bảo đảm của kiểu và API trên nền tảng mục tiêu. Không thể kết luận chỉ từ việc tên hàm có chữ atomic.

### 12.2. Vì sao lock-free có thể phải retry?

Trong CAS loop, nếu nhiều luồng cùng cập nhật một vị trí, một luồng có thể thành công trước và làm expected của các luồng còn lại lỗi thời. Những luồng đó phải đọc lại, tính lại và thử tiếp.

Hệ thống vẫn có thể lock-free vì một luồng nào đó đang tiến triển, nhưng không có bảo đảm mỗi luồng hoàn tất sau số lần thử cố định.

## 13. ABA problem

**ABA problem** có thể xảy ra trong thuật toán CAS khi một luồng đọc giá trị A, bị tạm dừng, rồi một luồng khác thay đổi giá trị từ A sang B và quay lại A. Khi luồng đầu tiếp tục, phép so sánh chỉ thấy giá trị hiện tại lại là A và tưởng rằng không có thay đổi.

~~~text
Thread A: đọc pointer = A
Thread A: tạm dừng

Thread B: A -> B
Thread B: B -> A

Thread A: CAS(expected = A, desired = C)
          so sánh thấy A và có thể thành công
~~~

Giá trị bằng nhau nhưng lịch sử và trạng thái liên quan có thể đã thay đổi. Với con trỏ tới node, vùng nhớ cũ có thể đã được giải phóng rồi tái sử dụng cho đối tượng khác ở cùng địa chỉ.

### 13.1. Cách giảm nguy cơ ABA

- Gắn version counter hoặc tag vào giá trị được so sánh.
- Dùng tagged pointer nếu độ rộng và nền tảng hỗ trợ.
- Trì hoãn tái sử dụng vùng nhớ bằng hazard pointer, epoch-based reclamation hoặc cơ chế tương đương.
- Dùng khóa nếu giao thức không cần thuật toán lock-free.

Version/tag giúp phát hiện giá trị đã thay đổi rồi quay lại, nhưng cũng cần xem xét tràn bộ đếm phiên bản và cách biểu diễn nguyên tử. Cơ chế thu hồi bộ nhớ an toàn phải phù hợp với cấu trúc dữ liệu.

## 14. Contention, cache coherence và false sharing

Khi nhiều lõi liên tục cập nhật cùng một biến atomic, các lõi phải phối hợp quyền sở hữu cache line. Điều này có thể tạo **contention**, làm giảm thông lượng dù mỗi thao tác riêng lẻ rất ngắn.

### 14.1. Contention trên một biến

Một bộ đếm toàn cục được nhiều luồng tăng liên tục có thể trở thành điểm nóng. Mọi lõi phải tranh quyền cập nhật cùng vị trí. Nếu chỉ cần tổng cuối cùng, có thể dùng bộ đếm cục bộ theo luồng rồi tổng hợp định kỳ, hoặc phân vùng dữ liệu.

### 14.2. False sharing

**False sharing** xảy ra khi các luồng cập nhật những biến logic khác nhau nhưng các biến nằm trên cùng cache line. Phần cứng quản lý tính nhất quán ở mức cache line nên các cập nhật vẫn có thể làm cache line di chuyển qua lại giữa các lõi.

Giải pháp có thể gồm căn chỉnh hoặc padding cấu trúc dữ liệu, tách biến nóng ra các cache line khác nhau hoặc thay đổi cách tổng hợp. Kích thước cache line phụ thuộc kiến trúc; không nên hard-code giả định nếu nền tảng có thể thay đổi.

### 14.3. Atomic mạnh hơn mức cần thiết có thể tăng chi phí

Một thao tác atomic có ordering mạnh có thể cần thêm ràng buộc cho CPU hoặc compiler. Trong đường xử lý nóng, ordering và vị trí dữ liệu ảnh hưởng hiệu năng. Nhưng tối ưu chỉ nên thực hiện sau khi giao thức đúng và có phép đo đại diện.

## 15. Khi nào dùng atomic, khi nào dùng mutex?

Atomic và mutex giải quyết những vấn đề liên quan nhưng khác phạm vi:

| Nhu cầu | Atomic thường phù hợp | Mutex/khóa thường phù hợp |
| --- | --- | --- |
| Đọc/ghi một trạng thái đơn giản | Có | Có thể dùng nhưng có thêm chi phí khóa |
| Tăng bộ đếm hoặc cập nhật bit flags | Có, qua RMW | Có thể dùng nếu gắn với nhiều trạng thái khác |
| Chuyển trạng thái nếu giá trị vẫn như mong đợi | Có, qua CAS | Có thể dùng trong vùng tới hạn |
| Cập nhật nhiều trường phải nhất quán cùng lúc | Khó nếu chỉ dùng atomic riêng lẻ | Thường dễ chứng minh đúng |
| Thực hiện chuỗi thao tác dài có thể chờ I/O | Không phù hợp để giữ một giao thức atomic kéo dài | Khóa có thể bảo vệ trạng thái, nhưng tránh giữ khóa trong I/O dài nếu có thể |
| Chờ điều kiện hoặc hàng đợi phức tạp | Cần cấu trúc chuyên biệt | Mutex kết hợp condition variable thường dễ hiểu |

### 15.1. Bắt đầu từ bất biến dữ liệu

Trước khi chọn primitive, hãy xác định điều gì phải luôn đúng. Ví dụ, hai trường balance và version phải thay đổi cùng nhau; hoặc chỉ một worker được nhận một job. Nếu bất biến trải qua nhiều trường, một khóa quanh vùng cập nhật có thể đơn giản hơn nhiều thao tác atomic.

### 15.2. Atomic cho trạng thái nhỏ, giao thức cho cấu trúc lớn

Atomic phù hợp khi có thể mô tả rõ một điểm cập nhật nguyên tử và thứ tự bộ nhớ cần thiết. Một hàng đợi lock-free hoặc danh sách liên kết không chỉ là vài lệnh CAS; nó cần quy tắc về node, quyền sở hữu, tái sử dụng bộ nhớ, ABA và tiến triển.

Nếu không có nhu cầu hiệu năng được đo lường, cấu trúc dùng mutex thường dễ bảo trì và kiểm thử hơn.

## 16. Những điều atomic không bảo đảm

Một thao tác atomic không tự động cung cấp tất cả tính chất đồng thời mà ứng dụng có thể cần.

| Atomic bảo đảm theo hợp đồng | Không tự động bảo đảm |
| --- | --- |
| Thao tác trên vị trí được xử lý nguyên tử | Một nhóm nhiều vị trí được cập nhật như giao dịch |
| Tránh lost update khi dùng đúng RMW | Trạng thái nghiệp vụ nhiều trường luôn nhất quán |
| Thứ tự sửa đổi cho vị trí nguyên tử | Mọi dữ liệu khác tự động nhìn thấy đúng lúc |
| Không bị tearing trong độ rộng được hỗ trợ | Độ rộng tùy ý hoặc mọi kiểu dữ liệu đều lock-free |
| CAS có điều kiện trên giá trị được so sánh | Không có ABA hoặc vùng nhớ được tái sử dụng an toàn |
| Có thể hỗ trợ thuật toán không khóa | Mỗi luồng luôn hoàn tất nhanh hoặc không phải retry |
| Đồng bộ giữa các luồng theo memory ordering | Đồng bộ với đĩa, mạng hoặc thiết bị ngoại vi |

### 16.1. Volatile không thay thế atomic

Một thuộc tính hoặc từ khóa volatile trong một số môi trường có thể ảnh hưởng tới tối ưu hóa truy cập hoặc khả năng quan sát của một biến. Nhưng nó không mặc nhiên biến phép tăng thành một thao tác nguyên tử và không thay thế đầy đủ giao thức đồng bộ giữa các luồng.

Ý nghĩa của volatile khác nhau giữa ngôn ngữ, compiler và API. Với đồng bộ đa luồng, hãy dùng primitive atomic hoặc khóa có hợp đồng rõ ràng.

### 16.2. Atomic không phải memory fence tổng quát

Một số nền tảng cung cấp fence/barrier để ràng buộc thứ tự các truy cập bộ nhớ. Fence không tự biến một truy cập thường thành atomic; nó phải được dùng trong giao thức đồng bộ được mô hình bộ nhớ quy định.

### 16.3. Atomic không đồng bộ thiết bị theo cách thông thường

Vùng nhớ dùng cho memory-mapped I/O hoặc thiết bị có thể có quy tắc riêng về thứ tự, cacheability và độ rộng truy cập. Không nên áp dụng nguyên xi atomic dành cho RAM thông thường lên thanh ghi thiết bị. Cần dùng API và barrier do nền tảng/driver quy định.

## 17. Ví dụ tổng hợp: công bố dữ liệu và nhận quyền xử lý

### 17.1. Công bố một cấu trúc đã khởi tạo

Thread A tạo dữ liệu rồi công bố con trỏ:

~~~text
Thread A:
    object = allocateObject()
    initializeAllFields(object)
    atomicStoreRelease(sharedPointer, object)

Thread B:
    object = atomicLoadAcquire(sharedPointer)
    if object != null:
        useFields(object)
~~~

Release/acquire tạo quan hệ công bố nếu load đọc giá trị được store release tương ứng. Thread B có thể thấy các trường được khởi tạo trước khi con trỏ được công bố, theo hợp đồng mô hình bộ nhớ.

Ví dụ giả định vòng đời object được bảo đảm trong lúc Thread B sử dụng. Nếu Thread A hoặc một luồng khác có thể giải phóng object đồng thời, vẫn cần ownership, reference counting, hazard pointer, epoch hoặc khóa để bảo đảm object còn sống.

### 17.2. Nhận một công việc đúng một lần

~~~text
if compareExchange(jobState, PENDING, CLAIMED):
    processJob()
else:
    anotherWorkerHasClaimedOrFinished()
~~~

CAS cho phép một worker chuyển trạng thái từ PENDING sang CLAIMED. Nhưng nếu việc xử lý công việc cần cập nhật nhiều trường, ghi kết quả bền vững hoặc xử lý lỗi giữa chừng, ứng dụng vẫn cần một giao thức trạng thái đầy đủ, có thể gồm khóa, transaction hoặc trạng thái trung gian.

### 17.3. Bộ đếm thống kê

~~~text
onRequestCompleted():
    atomicFetchAdd(completedRequests, 1, RELAXED)
~~~

Nếu bộ đếm chỉ phục vụ thống kê và không dùng làm tín hiệu công bố dữ liệu khác, relaxed ordering có thể đủ theo mô hình hỗ trợ. Nếu một luồng đọc bộ đếm rồi dựa vào đó để truy cập cấu trúc khác, cần xem xét lại quan hệ đồng bộ.

## 18. Kiểm thử và gỡ lỗi thao tác nguyên tử

Lỗi đồng thời thường khó tái hiện vì phụ thuộc lịch lập lịch, số lõi và thời điểm. Một chương trình chạy đúng nhiều lần không chứng minh giao thức đã đúng.

Các cách kiểm tra:

1. Xác định tất cả vị trí bộ nhớ được chia sẻ giữa các luồng.
2. Liệt kê thao tác đọc, ghi và cập nhật trên từng vị trí.
3. Xác nhận mọi truy cập xung đột dùng atomic hoặc cơ chế đồng bộ phù hợp.
4. Viết rõ quan hệ release/acquire hoặc thứ tự cần có giữa các sự kiện.
5. Kiểm tra thuật toán CAS khi thất bại và retry.
6. Kiểm tra ABA và thời điểm tái sử dụng vùng nhớ.
7. Chạy dưới tải nhiều luồng và nhiều lõi.
8. Dùng race detector, sanitizer hoặc công cụ phân tích phù hợp nếu nền tảng hỗ trợ.
9. Đo contention, cache-line bouncing và false sharing.
10. Kiểm tra bảo đảm lock-free thực tế của kiểu và API trên kiến trúc mục tiêu nếu đây là yêu cầu.

### 18.1. Đừng chỉ kiểm tra kết quả cuối

Một bài kiểm thử bộ đếm có thể xác nhận tổng cuối đúng, nhưng không phát hiện lỗi về thứ tự công bố dữ liệu ở một cấu trúc khác. Cần kiểm tra cả bất biến, trạng thái trung gian được phép quan sát và hành vi khi một luồng bị dừng giữa các bước.

### 18.2. Dùng mô hình nhỏ để suy luận

Với giao thức quan trọng, hãy viết ra các thao tác của từng luồng và thử liệt kê những thứ tự xen kẽ có thể xảy ra. Công cụ kiểm tra mô hình (model checker) hoặc stress test có thể giúp tìm lỗi, nhưng không thay thế việc hiểu memory model và hợp đồng API.

## 19. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Atomic nghĩa là cả hàm chỉ chạy bằng một lệnh CPU.”**  
Atomic mô tả bảo đảm quan sát được. Triển khai có thể gồm nhiều lệnh hoặc dùng khóa nội bộ.

**Nhầm lẫn 2 — “Đọc và ghi nguyên tử tự động đồng bộ mọi dữ liệu khác.”**  
Tính nguyên tử và memory ordering là hai vấn đề khác nhau. Muốn công bố dữ liệu cần quan hệ đồng bộ phù hợp.

**Nhầm lẫn 3 — “Atomic increment tương đương load, cộng rồi store.”**  
Ba thao tác riêng có thể bị xen kẽ và làm mất cập nhật; RMW gộp chúng thành một đơn vị nguyên tử.

**Nhầm lẫn 4 — “Relaxed nghĩa là không nguyên tử.”**  
Relaxed vẫn giữ tính nguyên tử của vị trí được thao tác, nhưng không cung cấp quan hệ đồng bộ cho dữ liệu khác.

**Nhầm lẫn 5 — “CAS không bao giờ thất bại giả.”**  
Một số API có weak compare-exchange cho phép spurious failure; vòng lặp cần xử lý retry.

**Nhầm lẫn 6 — “Atomic luôn lock-free.”**  
Runtime có thể dùng khóa nội bộ để cung cấp bảo đảm nguyên tử cho kiểu hoặc độ rộng không được phần cứng hỗ trợ trực tiếp.

**Nhầm lẫn 7 — “Một biến atomic bảo vệ được cấu trúc nhiều trường.”**  
Atomic chỉ bảo vệ thao tác trong phạm vi của nó. Bất biến nhiều trường cần giao thức rộng hơn.

**Nhầm lẫn 8 — “Volatile là đủ cho đa luồng.”**  
Volatile không mặc nhiên cung cấp tính nguyên tử và quan hệ đồng bộ như atomic hoặc mutex.

**Nhầm lẫn 9 — “CAS loại bỏ mọi race và ABA.”**  
CAS chỉ so sánh giá trị theo quy tắc của nó. ABA và vòng đời vùng nhớ vẫn cần xử lý.

**Nhầm lẫn 10 — “Lock-free luôn nhanh hơn mutex.”**  
Contestion, retry, cache coherence và độ phức tạp có thể làm thuật toán lock-free chậm hơn trong tải thực tế.

## 20. Tự kiểm tra kiến thức

### Tình huống A: lost update

Hai luồng cùng tăng một bộ đếm bằng chuỗi load, cộng 1 và store. Vì sao kết quả có thể chỉ tăng một đơn vị?

**Gợi ý:** cả hai có thể đọc cùng giá trị cũ rồi ghi cùng một giá trị mới. Dùng atomic RMW để gộp đọc-cập nhật thành một thao tác.

### Tình huống B: công bố dữ liệu

Luồng A khởi tạo một cấu trúc rồi bật cờ ready. Luồng B thấy cờ bằng true nhưng dữ liệu chưa được bảo đảm nhìn thấy. Cần xem xét điều gì?

**Gợi ý:** dùng store release khi công bố và load acquire khi nhận trạng thái; xác nhận load đọc giá trị được công bố tương ứng.

### Tình huống C: CAS loop

Một CAS thất bại vì luồng khác vừa cập nhật biến. Có nên tiếp tục dùng giá trị tính từ lần đọc cũ không?

**Gợi ý:** không. Đọc lại giá trị hiện tại, tính lại giá trị mới rồi thử CAS tiếp theo.

### Tình huống D: ABA

Con trỏ đổi A sang B rồi quay lại A trước khi luồng khác thực hiện CAS. Vì sao CAS có thể không phát hiện thay đổi?

**Gợi ý:** phép so sánh chỉ thấy giá trị hiện tại bằng expected A; cần version/tag hoặc cơ chế quản lý tái sử dụng vùng nhớ.

### Tình huống E: atomic hay mutex?

Một thao tác phải cập nhật đồng thời ba trường và bảo đảm chúng luôn nhất quán. Nên bắt đầu từ lựa chọn nào?

**Gợi ý:** xác định bất biến; mutex quanh vùng cập nhật thường dễ chứng minh đúng hơn ba atomic riêng lẻ.

### Tình huống F: lock-free

Một thuật toán CAS loop không dùng mutex nhưng một luồng có thể retry mãi khi cạnh tranh. Nó có thể lock-free mà không wait-free không?

**Gợi ý:** có. Lock-free bảo đảm tiến triển của ít nhất một luồng trong nhóm; wait-free bảo đảm giới hạn số bước cho từng luồng.

## 21. Ghi nhớ cốt lõi

**Thao tác nguyên tử cung cấp đơn vị đọc, ghi hoặc cập nhật không bị chia cắt theo hợp đồng của mô hình bộ nhớ.** Chúng là công cụ nền tảng để phối hợp truy cập dữ liệu dùng chung giữa các luồng.

- Atomic load và store đọc/ghi một vị trí theo bảo đảm nguyên tử.
- Read-modify-write gộp đọc, tính và ghi; CAS cập nhật có điều kiện dựa trên giá trị kỳ vọng.
- Memory ordering quy định thứ tự và khả năng nhìn thấy dữ liệu; acquire/release thường dùng để công bố dữ liệu giữa các luồng.
- Relaxed vẫn nguyên tử nhưng không tự tạo quan hệ đồng bộ cho dữ liệu khác.
- Atomic không tự bảo vệ giao dịch nhiều biến, không loại bỏ ABA và không bảo đảm lock-free.
- Contention, cache coherence và false sharing có thể ảnh hưởng hiệu năng.
- Mutex thường phù hợp khi cần bảo vệ bất biến phức tạp; atomic phù hợp với trạng thái và cập nhật nhỏ có giao thức rõ.
- Volatile, memory fence và thao tác I/O thiết bị có hợp đồng riêng, không thể thay thế tùy tiện cho atomic.

Hãy bắt đầu từ bất biến dữ liệu và quan hệ đồng bộ cần bảo đảm, sau đó chọn primitive có hợp đồng phù hợp. Đây là kiến thức nền tảng về **mô hình bộ nhớ của runtime chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình.
