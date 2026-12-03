# Khi nào runtime sử dụng GC và những mô hình không cần GC

## 1. Runtime có nhất thiết phải dùng Garbage Collection không?

Khi chương trình tạo dữ liệu trong lúc chạy, sớm hay muộn nó cũng cần một cách quản lý vòng đời của vùng nhớ đó. Một đối tượng có thể còn được sử dụng, đã hết giá trị, được nhiều thành phần cùng tham chiếu hoặc chỉ tồn tại trong một bước xử lý ngắn. Nếu không xác định được khi nào vùng nhớ được tái sử dụng, chương trình có thể rò rỉ bộ nhớ, truy cập vùng đã giải phóng hoặc giải phóng quá sớm một đối tượng vẫn còn cần thiết.

**Garbage Collection (GC, thu gom rác)** là một cách quản lý bộ nhớ trong đó runtime tự xác định những đối tượng không còn được chương trình sử dụng theo quy tắc của bộ thu gom, rồi thu hồi vùng nhớ của chúng. GC giúp giảm gánh nặng theo dõi từng lần cấp phát và giải phóng, đặc biệt khi dữ liệu tạo thành các đồ thị tham chiếu phức tạp.

Tuy nhiên, **không phải runtime nào cũng cần GC**. Một chương trình có thể quản lý bộ nhớ bằng vòng đời xác định, quyền sở hữu rõ ràng, cấp phát theo vùng, pool kích thước cố định hoặc thao tác cấp phát/giải phóng tường minh. Nhiều hệ thống kết hợp nhiều cách trong cùng một tiến trình.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là các cơ chế và dịch vụ phục vụ việc thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Bài này giải thích khi nào GC là lựa chọn phù hợp, khi nào mô hình khác có thể đáp ứng tốt hơn và vì sao GC không thay thế việc quản lý tài nguyên bên ngoài như tệp, socket hay khóa.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích GC thu hồi loại bộ nhớ nào và dựa vào khái niệm khả năng tiếp cận.
2. Nhận diện các đặc điểm của workload phù hợp với runtime có GC.
3. Phân biệt tracing GC với cấp phát/giải phóng tường minh, ownership, reference counting và region allocation.
4. Giải thích các chi phí và giới hạn của GC, bao gồm độ trễ, bộ nhớ phụ trội và thời điểm thu hồi.
5. Chọn mô hình quản lý bộ nhớ theo vòng đời dữ liệu, yêu cầu thời gian, tài nguyên và độ phức tạp của hệ thống.
6. Nhận biết mô hình lai, trong đó một runtime sử dụng GC cho một số vùng và cơ chế khác cho các vùng còn lại.

## 2. GC quản lý điều gì?

GC chủ yếu quản lý **vòng đời của các đối tượng trong vùng nhớ mà collector chịu trách nhiệm**. Runtime xác định những đối tượng nào còn có thể được chương trình truy cập theo mô hình tham chiếu của nó. Những đối tượng không còn khả năng tiếp cận có thể được thu hồi và vùng nhớ được đưa trở lại cho allocator hoặc heap.

GC không tự động có nghĩa là:

- Thu hồi mọi vùng nhớ mà tiến trình từng xin từ hệ điều hành.
- Đóng mọi tệp, socket, kết nối, thiết bị hoặc handle.
- Xóa dữ liệu đã ghi ra đĩa hoặc hoàn tác giao dịch bên ngoài.
- Thu hồi một đối tượng mà chương trình vẫn còn giữ tham chiếu tới.
- Giảm ngay lượng RAM mà hệ điều hành báo cho tiến trình.

### 2.1. Khả năng tiếp cận (reachability)

Trong một collector dạng tracing, đối tượng được xem là còn sống nếu nó có thể được lần theo từ một tập điểm bắt đầu mà chương trình vẫn có thể sử dụng. Những điểm bắt đầu đó thường được gọi là **GC roots**.

GC roots có thể gồm:

- Tham chiếu trong stack của các luồng đang chạy.
- Thanh ghi hoặc trạng thái thực thi mà runtime theo dõi.
- Biến toàn cục và dữ liệu tĩnh có chứa tham chiếu.
- Handle hoặc vùng tham chiếu được runtime đăng ký.
- Các đối tượng gốc do runtime hoặc hệ thống quản lý giữ lại.

Sơ đồ khái niệm:

~~~text
             GC ROOTS
          /      |      \
         v       v       v
      Object A Object B  Object C
         |       |          |
         v       v          v
      Object D Object E   Object F
                  |
                  v
               Object G

      Object X ----> Object Y

      A-G: tiếp cận được từ roots
      X-Y: không có đường đi từ roots
~~~

Trong ví dụ này, A-G còn tiếp cận được. X và Y không thể được chương trình truy cập qua các roots nên có thể được collector thu hồi, dù X và Y vẫn tham chiếu lẫn nhau.

### 2.2. Vì sao đối tượng không còn được dùng vẫn có thể chưa được thu hồi?

Nếu một tham chiếu không còn cần thiết nhưng vẫn được giữ trong biến, cache, danh sách hoặc closure, collector vẫn xem đối tượng là có thể tiếp cận. Đây có thể là **retention** (giữ bộ nhớ ngoài ý muốn), không nhất thiết là lỗi của collector.

Ví dụ:

~~~text
globalCache.add(largeResult)

note: Công việc đã kết thúc nhưng cache vẫn giữ tham chiếu.
note: GC vẫn phải xem largeResult là đối tượng còn sống.
~~~

Muốn vùng nhớ có thể được thu hồi, chương trình phải bỏ tham chiếu không còn cần thiết hoặc loại bỏ phần tử khỏi cấu trúc giữ nó.

### 2.3. GC và vùng nhớ vật lý

Sau khi thu hồi đối tượng, collector thường đưa vùng nhớ về heap hoặc allocator để cấp phát lại. Runtime có thể giữ heap đã nhận để tái sử dụng thay vì trả ngay các trang về hệ điều hành. Vì vậy, mức dùng heap có thể giảm nhưng RSS hoặc working set không giảm tương ứng ngay lập tức.

Đây là khác biệt giữa **đối tượng đã được thu hồi**, **vùng nhớ sẵn sàng tái sử dụng** và **trang bộ nhớ đã được trả lại cho hệ điều hành**.

## 3. Khi nào runtime thường chọn GC?

GC thường hữu ích khi vòng đời đối tượng khó dự đoán bằng phạm vi gọi hàm hoặc một quy tắc sở hữu đơn giản. Điều này thường xảy ra trong chương trình có nhiều đối tượng liên kết với nhau, dữ liệu được chia sẻ qua nhiều thành phần hoặc cấu trúc có vòng đời thay đổi theo sự kiện.

Các dấu hiệu phù hợp:

1. **Đồ thị đối tượng phức tạp:** nhiều đối tượng tham chiếu qua lại, có cấu trúc cây, đồ thị hoặc liên kết vòng.
2. **Vòng đời khó xác định trước:** đối tượng có thể được giữ bởi nhiều thành phần và chỉ hết giá trị khi không còn đường truy cập nào.
3. **Tạo và hủy đối tượng thường xuyên:** chương trình liên tục tạo dữ liệu tạm, kết quả trung gian hoặc cấu trúc động.
4. **Ưu tiên năng suất và an toàn bộ nhớ:** giảm số lỗi do giải phóng sớm, giải phóng hai lần hoặc quên giải phóng.
5. **Runtime có thể kiểm soát tham chiếu:** phần lớn dữ liệu nằm trong heap mà collector hiểu được, thay vì bị giữ qua con trỏ native không được theo dõi.
6. **Có thể chấp nhận chi phí thu gom:** hệ thống có ngân sách bộ nhớ và độ trễ phù hợp với chiến lược GC được chọn.

### 3.1. Cấu trúc dữ liệu động và tham chiếu vòng

Một giao diện người dùng, mô hình tài liệu hoặc đồ thị đối tượng có thể có các liên kết hai chiều. Ví dụ, một nút có tham chiếu tới nút cha và cha lại giữ danh sách các nút con. Khi cả nhóm không còn được sử dụng, tracing GC có thể nhận ra toàn bộ nhóm không còn tiếp cận được và thu hồi chúng.

Điều này thuận tiện hơn việc yêu cầu từng đối tượng tự biết chính xác lúc nào phải giải phóng tất cả đối tượng liên quan.

### 3.2. Nhiều thành phần cùng giữ tham chiếu

Trong ứng dụng có nhiều module, một kết quả có thể được chuyển qua bộ xử lý, cache, giao diện và tác vụ nền. Nếu quyền sở hữu không rõ, quản lý thủ công dễ dẫn tới giải phóng sớm hoặc giữ bộ nhớ quá lâu. GC có thể tự xác định đối tượng còn được tham chiếu ở đâu trong heap được quản lý.

GC không giải quyết việc giữ tham chiếu ngoài ý muốn: nếu một module vô tình giữ dữ liệu trong cache mãi mãi, đối tượng vẫn sống theo góc nhìn của collector.

### 3.3. Runtime cần đơn giản hóa quản lý bộ nhớ cho ứng dụng

Một runtime có thể chọn GC để cung cấp mô hình lập trình trong đó ứng dụng tạo và liên kết đối tượng mà không phải gọi thao tác giải phóng cho từng đối tượng. Runtime chịu trách nhiệm thu gom ở nền hoặc tại những điểm thích hợp.

Đây là một lựa chọn thiết kế. Runtime khác có thể ưu tiên vòng đời xác định, quyền sở hữu tường minh hoặc vùng cấp phát có thời hạn để tránh chi phí của collector.

## 4. Các mô hình tracing GC phổ biến

Tracing GC lần theo tham chiếu từ roots để xác định đối tượng còn sống. Có nhiều chiến lược khác nhau; một runtime có thể kết hợp chúng.

### 4.1. Mark-and-sweep

Một cách triển khai khái niệm gồm hai pha:

1. **Mark:** bắt đầu từ GC roots, lần theo tham chiếu và đánh dấu các đối tượng còn sống.
2. **Sweep:** duyệt heap, thu hồi những đối tượng không được đánh dấu.

~~~text
MARK:
Roots ---> A ---> B
   \----> C

SWEEP:
A, B, C: giữ lại
X, Y:    thu hồi
~~~

Ưu điểm là không nhất thiết phải di chuyển mọi đối tượng. Nhược điểm có thể gồm chi phí duyệt heap, phân mảnh và thời gian tạm dừng nếu các pha cần dừng ứng dụng.

### 4.2. Copying collector

Một copying collector chia heap thành các vùng. Nó sao chép đối tượng còn sống từ vùng nguồn sang vùng đích, cập nhật tham chiếu rồi tái sử dụng vùng nguồn.

Ưu điểm là có thể gom các đối tượng sống thành vùng liên tục, giảm phân mảnh và làm cấp phát tiếp theo đơn giản. Chi phí là cần không gian dự phòng và phải di chuyển/cập nhật tham chiếu theo cơ chế collector.

### 4.3. Mark-and-compact

Mark-and-compact đánh dấu đối tượng còn sống rồi di chuyển chúng để gom thành một vùng gọn hơn. Phần trống được tập trung lại thành vùng có thể cấp phát.

Việc di chuyển cần cập nhật mọi tham chiếu có liên quan. Runtime phải kiểm soát các con trỏ hoặc handle để không để ứng dụng dùng địa chỉ cũ.

### 4.4. Generational GC

Nhiều hệ thống dùng giả thuyết thực nghiệm rằng **nhiều đối tượng có vòng đời ngắn**. Collector chia đối tượng thành các thế hệ hoặc nhóm tuổi:

- Đối tượng mới tạo nằm ở vùng trẻ.
- Đối tượng còn sống qua nhiều chu kỳ có thể được chuyển sang vùng già.
- Vùng trẻ được thu gom thường xuyên hơn; vùng già có thể được thu gom ít thường xuyên hơn.

Điều này có thể giảm lượng dữ liệu cần quét trong mỗi chu kỳ. Nhưng nó đòi hỏi cơ chế theo dõi tham chiếu giữa các vùng/đời và không phù hợp như nhau với mọi workload.

### 4.5. Incremental và concurrent GC

- **Incremental GC:** chia công việc thu gom thành các phần nhỏ để tránh một lần xử lý kéo dài.
- **Concurrent GC:** thực hiện một phần công việc thu gom đồng thời với ứng dụng trên các luồng thực thi khác.

Các kỹ thuật này có thể giảm thời gian tạm dừng quan sát được, nhưng tăng độ phức tạp của collector, có thể cần bộ nhớ phụ trợ và vẫn có những pha phải đồng bộ với ứng dụng. “Concurrent” không đồng nghĩa “không bao giờ pause”.

## 5. GC không phải mô hình quản lý bộ nhớ duy nhất

Có nhiều cách quản lý vòng đời bộ nhớ mà không cần tracing collector tự lần theo toàn bộ đồ thị đối tượng. Những mô hình này có thể dùng riêng hoặc phối hợp:

- Cấp phát và giải phóng tường minh.
- Vòng đời xác định theo phạm vi (scope) hoặc đối tượng sở hữu.
- Ownership và borrowing.
- Reference counting.
- Region, arena, pool và cấp phát theo nhóm.
- Bộ nhớ tĩnh, stack và vùng kích thước cố định.

Lưu ý thuật ngữ: một số tài liệu dùng “GC” theo nghĩa rộng cho mọi kỹ thuật tự động thu hồi, trong đó có reference counting. Trong bài này, **tracing GC** chỉ collector lần theo khả năng tiếp cận từ roots; reference counting được trình bày riêng để làm rõ khác biệt về cơ chế và trade-off.

## 6. Cấp phát và giải phóng tường minh

Trong mô hình này, thành phần tạo vùng nhớ chịu trách nhiệm gọi thao tác giải phóng khi vùng không còn cần thiết. Allocator cung cấp vùng; chương trình quyết định thời điểm kết thúc vòng đời.

~~~text
buffer = allocate(size)

if buffer is unavailable:
    handleAllocationFailure()
    return

process(buffer)
release(buffer)
~~~

### 6.1. Khi nào phù hợp?

- Vòng đời vùng nhớ có thể xác định rõ.
- Chủ sở hữu duy nhất hoặc trách nhiệm giải phóng được quy định rõ.
- Cần kiểm soát chính xác thời điểm giải phóng.
- Hệ thống có ngân sách bộ nhớ và độ trễ chặt.
- Có thư viện, công cụ phân tích và quy trình kiểm thử phù hợp.

### 6.2. Rủi ro

- **Memory leak:** quên giải phóng vùng không còn dùng.
- **Use-after-free:** tiếp tục truy cập sau khi giải phóng.
- **Double-free:** giải phóng cùng vùng nhiều lần.
- **Dangling reference:** tham chiếu trỏ tới vùng đã hết vòng đời.
- **Ownership confusion:** nhiều thành phần cùng nghĩ mình có quyền giải phóng.

Mô hình tường minh có thể rất hiệu quả, nhưng đòi hỏi hợp đồng quyền sở hữu và kỷ luật sử dụng rõ ràng.

## 7. Vòng đời xác định: scope, RAII và ownership

Một mô hình khác gắn vòng đời tài nguyên với **phạm vi hoặc chủ sở hữu**. Khi phạm vi kết thúc hoặc chủ sở hữu bị hủy, runtime/ngôn ngữ có thể thực hiện cleanup theo quy tắc xác định.

### 7.1. Scope-based lifetime và RAII

Trong RAII (Resource Acquisition Is Initialization), tài nguyên được gắn với vòng đời của một đối tượng quản lý. Khi đối tượng ra khỏi phạm vi hoặc bị hủy theo quy tắc, thao tác cleanup được thực hiện.

~~~text
enter scope
    acquire resource
    use resource
leave scope
    release resource deterministically
~~~

Mô hình này rất phù hợp với tài nguyên có vòng đời gắn với một phạm vi: khóa, tệp, buffer, giao dịch hoặc đối tượng quản lý bộ nhớ.

RAII không tự động có nghĩa mọi đối tượng heap đều được thu gom. Nó là cách xác định thời điểm cleanup thông qua vòng đời của chủ sở hữu. Một đối tượng có thể vẫn được cấp phát động, nhưng việc giải phóng được điều khiển bởi đối tượng sở hữu hoặc cấu trúc phạm vi.

### 7.2. Ownership và borrowing

Trong mô hình ownership, mỗi vùng nhớ có chủ sở hữu hoặc quy tắc chia sẻ được xác định. Quyền mượn tham chiếu cho phép thành phần khác sử dụng dữ liệu trong giới hạn mà chủ sở hữu còn sống và không vi phạm quy tắc truy cập.

Điều này giúp phát hiện hoặc ngăn một số lỗi vòng đời trước khi chương trình chạy, tùy cơ chế kiểm tra của hệ thống. Khi chủ sở hữu kết thúc, vùng nhớ có thể được giải phóng theo quy tắc xác định.

### 7.3. Khi nào phù hợp?

- Dữ liệu có chủ sở hữu rõ.
- Vòng đời có thể gắn với scope, tác vụ hoặc đối tượng cha.
- Cần cleanup xác định và có thể kiểm soát độ trễ.
- Có thể thiết kế API để chuyển quyền sở hữu hoặc mượn tham chiếu rõ ràng.

Điểm khó là cấu trúc chia sẻ phức tạp hoặc đồ thị tham chiếu nhiều chiều có thể cần thiết kế lại để làm rõ ownership.

## 8. Reference counting

Reference counting gắn một bộ đếm với đối tượng. Khi có thêm một tham chiếu sở hữu, bộ đếm tăng; khi tham chiếu được bỏ, bộ đếm giảm. Khi bộ đếm về 0, đối tượng có thể được thu hồi.

~~~text
Object A
reference count = 2
     ^       ^
     |       |
   Owner 1  Owner 2

Owner 1 releases -> count = 1
Owner 2 releases -> count = 0 -> reclaim A
~~~

### 8.1. Ưu điểm

- Đối tượng có thể được thu hồi ngay khi số tham chiếu sở hữu về 0.
- Không cần quét toàn bộ heap để xác định mọi đối tượng còn sống.
- Thời điểm thu hồi thường dễ dự đoán hơn tracing GC, dù chi phí giảm bộ đếm có thể phát sinh tại nơi bỏ tham chiếu.
- Có thể phù hợp với mô hình chia sẻ đối tượng có số chủ sở hữu được theo dõi.

### 8.2. Hạn chế: chu trình tham chiếu

Nếu A tham chiếu B và B tham chiếu lại A, bộ đếm của cả hai có thể vẫn lớn hơn 0 dù không còn đường đi từ bất kỳ root nào của chương trình:

~~~text
      A ----> B
      ^       |
      |       v
      +-------+

Không còn root trỏ tới A hoặc B,
nhưng reference count của chúng vẫn khác 0.
~~~

Reference counting đơn thuần không thu hồi được chu trình như vậy. Hệ thống có thể cần weak reference, quy tắc phá chu trình, cycle detector hoặc một collector bổ sung.

### 8.3. Chi phí và đồng bộ

Tăng/giảm bộ đếm có thể phát sinh chi phí ở nhiều thao tác tham chiếu. Trong môi trường đa luồng, bộ đếm chia sẻ có thể cần thao tác nguyên tử hoặc đồng bộ. Reference counting cũng có thể làm thời điểm giải phóng trở nên khó dự đoán nếu một thao tác bỏ tham chiếu cuối cùng kéo theo việc hủy một đồ thị đối tượng lớn.

## 9. Region, arena và pool allocation

Nếu nhiều đối tượng được tạo trong một giai đoạn và cùng hết giá trị khi giai đoạn đó kết thúc, có thể cấp phát chúng trong một **region** hoặc **arena**. Thay vì giải phóng từng đối tượng, chương trình giải phóng cả vùng.

~~~text
Begin request region
    allocate object A
    allocate object B
    allocate temporary buffer C
    process request
End request region
    release the whole region
~~~

### 9.1. Ưu điểm

- Cấp phát nhanh và đơn giản trong nhiều thiết kế.
- Cleanup theo nhóm, giảm số thao tác giải phóng riêng lẻ.
- Vòng đời rõ khi mọi đối tượng cùng thuộc một tác vụ hoặc giai đoạn.
- Có thể giảm phân mảnh so với cấp phát nhiều khối kích thước khác nhau.

### 9.2. Giới hạn

- Không phù hợp nếu một số đối tượng cần sống lâu hơn region.
- Giữ lại một đối tượng nhỏ có thể buộc giữ cả vùng lớn nếu vùng chưa thể giải phóng.
- Cần tránh tham chiếu ra ngoài tới đối tượng thuộc region đã kết thúc.
- Cần quy tắc rõ cho dữ liệu chia sẻ giữa các region.

### 9.3. Pool và fixed-size allocation

Pool giữ sẵn các khối có kích thước hoặc loại xác định. Khi cần, chương trình lấy một khối; khi xong, trả khối về pool để tái sử dụng. Cách này hữu ích khi kích thước đối tượng tương đối ổn định và số lượng tối đa có thể ước lượng.

Pool có thể giảm chi phí cấp phát trong đường xử lý nóng và giúp kiểm soát ngân sách. Nhưng nếu pool cạn, chương trình vẫn cần chính sách từ chối, chờ hoặc suy giảm; pool không làm tài nguyên trở nên vô hạn.

## 10. Bộ nhớ tĩnh và stack: khi vòng đời đã được xác định

Không phải dữ liệu nào cũng cần cấp phát động. Nếu kích thước và vòng đời đã biết, có thể dùng:

- **Dữ liệu tĩnh:** tồn tại theo vòng đời module hoặc tiến trình.
- **Stack:** dữ liệu gắn với lần gọi hoặc luồng thực thi.
- **Buffer cố định:** vùng được dành trước và tái sử dụng.
- **Vùng bộ nhớ phần cứng hoặc linker-defined:** thường gặp trong hệ nhúng.

Ví dụ một bộ điều khiển có số cảm biến cố định và buffer có kích thước tối đa đã biết. Nó có thể dành vùng nhớ từ đầu, rồi tái sử dụng mà không cần collector.

Mô hình này dễ dự đoán mức sử dụng và tránh một số chi phí cấp phát động. Đổi lại, nó kém linh hoạt khi kích thước đầu vào hoặc số lượng đối tượng biến đổi mạnh.

## 11. Những runtime và workload thường không cần tracing GC

Không có danh sách cứng theo tên sản phẩm hay loại ứng dụng. Việc có cần GC hay không phụ thuộc cấu trúc dữ liệu, vòng đời, yêu cầu độ trễ và cách quản lý tài nguyên.

| Bối cảnh | Mô hình có thể phù hợp | Lý do |
| --- | --- | --- |
| **Firmware và hệ nhúng nhỏ** | Bộ nhớ tĩnh, pool, arena, cấp phát có giới hạn | Dung lượng nhỏ, cần dự đoán và có thể không có collector. |
| **Điều khiển thời gian thực nghiêm ngặt** | Vùng cố định, ownership, cấp phát trước | Cần kiểm soát thời gian ở đường xử lý quan trọng. |
| **Ứng dụng native có vòng đời rõ** | RAII, ownership, cấp phát/giải phóng tường minh | Chủ sở hữu và thời điểm cleanup có thể xác định. |
| **Xử lý gói hoặc dữ liệu theo lô** | Buffer pool, region, slab | Nhiều đối tượng cùng vòng đời và kích thước có thể dự đoán. |
| **Thành phần hệ thống cấp thấp** | Bộ cấp phát chuyên dụng, vùng tĩnh | Cần kiểm soát layout, quyền và hành vi gần phần cứng. |
| **Pipeline xử lý theo giai đoạn** | Arena theo từng giai đoạn | Có thể giải phóng cả nhóm khi giai đoạn hoàn tất. |

Một chương trình thuộc các nhóm trên vẫn có thể dùng GC cho một thành phần phụ. Ngược lại, một ứng dụng máy chủ hoặc giao diện người dùng không bắt buộc phải dùng GC nếu thiết kế vòng đời và yêu cầu của nó phù hợp với mô hình khác.

### 11.1. Thời gian thực và độ trễ

Trong hệ thống thời gian thực, điều quan trọng không chỉ là tốc độ trung bình mà còn là **thời gian xấu nhất có thể dự đoán**. Một lần GC tạm dừng kéo dài có thể làm lỡ deadline của tác vụ điều khiển.

Vì vậy, hệ thống có deadline nghiêm ngặt thường ưu tiên cấp phát trước, pool cố định, ownership hoặc collector có bảo đảm thời gian phù hợp nếu nền tảng hỗ trợ. Không nên khẳng định mọi GC đều không thể dùng trong thời gian thực: có collector chuyên biệt với mục tiêu độ trễ xác định, nhưng cần đánh giá bằng bảo đảm và cấu hình thực tế.

### 11.2. Tài nguyên hạn chế

Trong thiết bị nhỏ, phần bộ nhớ phụ trội, metadata, vùng dự phòng hoặc công việc thu gom có thể chiếm phần ngân sách đáng kể. Nếu số lượng và vòng đời dữ liệu đã biết, mô hình tĩnh hoặc pool có thể đơn giản và dễ kiểm chứng hơn.

## 12. Chi phí và giới hạn của GC

GC giảm một số loại lỗi nhưng cũng đưa vào những chi phí riêng.

| Khía cạnh | Lợi ích của GC | Chi phí hoặc giới hạn |
| --- | --- | --- |
| **Vòng đời đối tượng** | Không cần giải phóng từng đối tượng bằng tay | Thời điểm thu hồi có thể không xác định chính xác |
| **An toàn bộ nhớ** | Giảm use-after-free và double-free trong heap được quản lý | Không ngăn mọi lỗi tham chiếu, retention hoặc truy cập native sai |
| **Chu trình tham chiếu** | Tracing GC có thể thu hồi chu trình không còn reachable | Cần duyệt đồ thị và duy trì metadata |
| **Độ trễ** | Có thể tự động thu gom trong nền hoặc theo thế hệ | Có thể pause, cạnh tranh CPU hoặc gây biến động độ trễ |
| **Dung lượng** | Tái sử dụng vùng đã thu hồi | Có thể cần vùng dự phòng, metadata và giữ heap lớn |
| **Hiệu năng** | Có thể làm cấp phát nhanh nhờ bump allocation hoặc vùng trẻ | Chi phí thu gom tăng theo lượng dữ liệu cần quét/di chuyển |
| **Tài nguyên ngoài heap** | Có thể phối hợp với finalizer hoặc wrapper | Không bảo đảm đóng tài nguyên đúng thời điểm |

### 12.1. Pause và latency

Một số collector cần tạm dừng các luồng ứng dụng ở một hoặc nhiều pha. Pause có thể ngắn hoặc dài tùy kích thước heap, lượng đối tượng sống, cấu hình và chiến lược GC. Collector incremental/concurrent giảm một số khoảng dừng nhưng không loại bỏ mọi điểm đồng bộ.

Đối với dịch vụ nhạy độ trễ, cần đo percentile và thời gian dừng dài nhất trong tải đại diện, không chỉ đo thông lượng trung bình.

### 12.2. Bộ nhớ phụ trội và vùng dự phòng

Collector có thể cần metadata để đánh dấu đối tượng, bảng tham chiếu, remembered set, vùng đích cho copying hoặc không gian trống để cấp phát tiếp. Một hệ thống GC cần ngân sách cho các cấu trúc này.

Nếu heap bị giới hạn quá sát, collector có thể phải chạy thường xuyên hoặc không còn đủ vùng để di chuyển đối tượng. GC không biến một workload vượt quá ngân sách thành workload có thể chạy vô hạn.

### 12.3. Thời điểm thu hồi không xác định

Đối tượng trở nên unreachable không có nghĩa nó được thu hồi ngay lập tức. Collector có thể chờ chu kỳ tiếp theo hoặc điều kiện phù hợp. Vì vậy, không dùng GC làm cơ chế xác định thời điểm đóng tệp, trả khóa hay hoàn tất giao dịch.

## 13. GC không thay thế quản lý tài nguyên bên ngoài

Bộ nhớ và tài nguyên hệ thống có vòng đời khác nhau. Một đối tượng quản lý tệp có thể trở nên unreachable, nhưng tệp mở vẫn là tài nguyên hệ điều hành cần được đóng. Chờ tới khi GC chạy để đóng tài nguyên có thể làm cạn file descriptor, socket hoặc kết nối.

| Tài nguyên | Cách quản lý nên ưu tiên |
| --- | --- |
| Bộ nhớ của đối tượng trong heap được quản lý | GC hoặc mô hình ownership phù hợp |
| Tệp đang mở | Đóng tường minh hoặc cleanup xác định theo scope |
| Socket/kết nối mạng | Đóng hoặc trả về pool theo hợp đồng |
| Khóa/mutex | Release theo phạm vi và quy tắc đồng bộ |
| Giao dịch | Commit/rollback tường minh |
| Thiết bị hoặc handle hệ điều hành | Đóng/giải phóng qua API nền tảng |

Finalizer hoặc cleanup hook có thể được cung cấp như một cơ chế dự phòng, nhưng thời điểm chạy thường không được bảo đảm và thứ tự giữa các đối tượng có thể phức tạp. Không nên dựa vào finalizer để thực hiện cleanup cần đúng thời hạn.

Một mô hình tốt thường kết hợp GC cho bộ nhớ đối tượng với close, scope guard, RAII, dispose hoặc cơ chế tương đương để giải phóng tài nguyên ngoài bộ nhớ đúng lúc.

## 14. Mô hình lai: GC và cơ chế khác cùng tồn tại

Trong một hệ thống thực tế, câu hỏi thường không phải “GC hay không GC cho tất cả”, mà là **vùng dữ liệu nào được quản lý bằng cơ chế nào**.

Ví dụ một ứng dụng có thể:

- Dùng tracing GC cho đồ thị đối tượng nghiệp vụ.
- Dùng pool cố định cho buffer mạng.
- Dùng arena cho dữ liệu tạm của một yêu cầu.
- Dùng ownership hoặc RAII để đóng tệp và socket.
- Dùng vùng native cấp phát tường minh cho thư viện hiệu năng cao.

~~~text
             ỨNG DỤNG / RUNTIME
                     |
        +------------+------------+
        |            |            |
        v            v            v
   Managed heap   Buffer pool   Region/Arena
     (GC)         (tái sử dụng)  (giải phóng nhóm)
        |
        v
   Đối tượng nghiệp vụ

   Tài nguyên OS:
   file / socket / lock
        |
        v
   Cleanup xác định theo scope/API
~~~

Mô hình lai có thể cân bằng năng suất, an toàn, hiệu năng và khả năng dự đoán. Nhưng ranh giới giữa các vùng cần được quy định rõ, nhất là khi dữ liệu đi qua giao diện native/managed hoặc được chia sẻ giữa các allocator.

### 14.1. Ranh giới managed và unmanaged

Khi một runtime GC tương tác với thư viện native, dữ liệu có thể nằm ngoài heap mà collector quản lý. Runtime cần biết vùng nào chứa tham chiếu tới đối tượng managed, vùng nào phải được pin, vùng nào cần handle gốc và ai chịu trách nhiệm giải phóng.

Nếu thư viện native giữ một tham chiếu mà GC không biết, đối tượng có thể bị thu hồi quá sớm hoặc không được di chuyển an toàn. Nếu runtime không nhận biết một vùng native đã được giải phóng, tham chiếu còn lại có thể trở thành không hợp lệ.

Do đó, API biên giữa hai mô hình cần quy định rõ ownership, thời gian giữ tham chiếu, pinning, callback và cleanup.

## 15. Cách chọn mô hình quản lý bộ nhớ

Không có một lựa chọn tốt nhất cho mọi chương trình. Hãy đánh giá theo những câu hỏi sau:

| Tiêu chí | GC có lợi thế khi... | Mô hình không cần tracing GC có lợi thế khi... |
| --- | --- | --- |
| **Vòng đời dữ liệu** | Đối tượng chia sẻ phức tạp, khó xác định chủ sở hữu | Vòng đời gắn với scope, tác vụ hoặc vùng rõ ràng |
| **Cấu trúc tham chiếu** | Đồ thị động, có chu trình và nhiều đường tham chiếu | Cấu trúc tuyến tính, ownership hoặc region dễ xác định |
| **Độ trễ** | Có thể chấp nhận hoặc kiểm soát pause | Cần thời gian cleanup/cấp phát xác định trong đường quan trọng |
| **Tài nguyên** | Có đủ bộ nhớ cho heap và metadata | Ngân sách nhỏ, kích thước tối đa biết trước |
| **Độ an toàn** | Muốn giảm lỗi giải phóng thủ công | Có ownership/API đủ rõ và công cụ kiểm tra phù hợp |
| **Tính đồng thời** | Runtime có collector hỗ trợ mô hình chia sẻ | Dữ liệu có thể phân vùng hoặc quản lý quyền sở hữu theo luồng |
| **Độ phức tạp vận hành** | Chấp nhận cấu hình và theo dõi GC | Có thể dự đoán cấp phát và cleanup theo thiết kế |

### 15.1. Câu hỏi quyết định

1. Dữ liệu có vòng đời rõ theo một yêu cầu, scope hoặc tác vụ không?
2. Nhiều thành phần có thể cùng giữ tham chiếu tới một đối tượng không?
3. Có cấu trúc tham chiếu vòng hoặc đồ thị động phức tạp không?
4. Hệ thống có deadline hoặc yêu cầu latency nghiêm ngặt không?
5. Có thể giới hạn trước số lượng và kích thước đối tượng không?
6. Có đủ ngân sách cho heap, metadata và hoạt động thu gom không?
7. Tài nguyên ngoài bộ nhớ được đóng bằng cơ chế xác định nào?
8. Có công cụ đo và kiểm thử được hành vi trong tải xấu nhất không?

Nếu vòng đời dữ liệu rõ và yêu cầu độ trễ nghiêm ngặt, ownership, region hoặc pool có thể phù hợp. Nếu đồ thị đối tượng động và chia sẻ phức tạp, tracing GC có thể giảm độ phức tạp. Trong nhiều hệ thống, phối hợp nhiều mô hình là lựa chọn thực tế.

## 16. Ví dụ so sánh hai hệ thống

### 16.1. Dịch vụ xử lý tài liệu

Một dịch vụ nhận tài liệu, tạo cây đối tượng, liên kết các nút, áp dụng biến đổi và trả kết quả. Nhiều bước xử lý cùng giữ tham chiếu tới các nút; sau khi yêu cầu hoàn tất, toàn bộ đồ thị có thể không còn được dùng.

Tracing GC có thể phù hợp vì:

- Đồ thị đối tượng có cấu trúc động.
- Vòng đời của nhiều đối tượng gắn với yêu cầu nhưng tham chiếu được truyền qua nhiều module.
- Việc theo dõi giải phóng từng nút có thể phức tạp.
- Dịch vụ có thể đo và cấu hình ngân sách heap cũng như độ trễ GC.

Dù dùng GC, dịch vụ vẫn cần giới hạn kích thước tài liệu, số yêu cầu đồng thời và đóng tệp/socket đúng lúc.

### 16.2. Bộ điều khiển thiết bị

Một bộ điều khiển đọc cảm biến theo chu kỳ, xử lý một số lượng kênh cố định và gửi lệnh tới thiết bị. Hệ thống có RAM nhỏ và deadline xử lý rõ.

Pool hoặc vùng bộ nhớ cố định có thể phù hợp vì:

- Số lượng buffer và kích thước có thể xác định trước.
- Vòng đời buffer gắn với một chu kỳ xử lý.
- Không cần đồ thị đối tượng tùy ý.
- Có thể tránh cấp phát động trong đường điều khiển quan trọng.
- Mức sử dụng bộ nhớ và thời gian xử lý dễ phân tích hơn.

Đây là ví dụ về sự phù hợp của mô hình, không phải quy tắc rằng mọi thiết bị nhúng đều không được dùng GC.

## 17. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Mọi runtime đều cần GC.”**  
Runtime có thể quản lý bộ nhớ bằng ownership, cấp phát tường minh, region, pool, stack hoặc vùng tĩnh mà không cần tracing collector.

**Nhầm lẫn 2 — “GC tự giải phóng mọi tài nguyên.”**  
GC chủ yếu thu hồi đối tượng trong vùng nhớ được quản lý. Tệp, socket, khóa, giao dịch và handle cần cleanup theo hợp đồng riêng.

**Nhầm lẫn 3 — “Đối tượng không còn dùng sẽ được thu hồi ngay.”**  
Đối tượng unreachable có thể chờ chu kỳ thu gom; thời điểm giải phóng không nhất thiết xác định.

**Nhầm lẫn 4 — “GC loại bỏ hoàn toàn memory leak.”**  
Nếu tham chiếu không còn cần thiết vẫn được giữ trong cache hoặc cấu trúc toàn cục, collector vẫn xem đối tượng là sống.

**Nhầm lẫn 5 — “Reference counting luôn thu hồi được chu trình.”**  
Reference counting đơn thuần không thu hồi chu trình không còn root nếu các đối tượng vẫn tham chiếu lẫn nhau.

**Nhầm lẫn 6 — “Không dùng GC nghĩa là phải quản lý thủ công từng byte.”**  
Ownership, RAII, scope, arena và pool có thể tự động hóa cleanup theo quy tắc xác định mà không cần tracing GC.

**Nhầm lẫn 7 — “GC luôn chậm hơn mọi mô hình khác.”**  
Hiệu năng phụ thuộc workload, allocator, collector và cách thiết kế. GC có thể làm cấp phát nhanh và giảm chi phí quản lý; nhưng có thể thêm pause và bộ nhớ phụ trội.

**Nhầm lẫn 8 — “GC không thể dùng trong hệ thống thời gian thực.”**  
Một số collector chuyên biệt nhắm tới độ trễ thấp hoặc có giới hạn thời gian. Cần đánh giá bảo đảm cụ thể; không nên suy luận chỉ từ nhãn GC.

**Nhầm lẫn 9 — “GC chạy thì RSS phải giảm.”**  
Runtime có thể giữ heap để tái sử dụng thay vì trả trang ngay cho hệ điều hành.

**Nhầm lẫn 10 — “Một ứng dụng chỉ có thể chọn một mô hình quản lý bộ nhớ.”**  
Mô hình lai có thể dùng GC cho đối tượng nghiệp vụ, pool cho buffer và cleanup xác định cho tài nguyên hệ thống.

## 18. Tự kiểm tra kiến thức

### Tình huống A: đồ thị tham chiếu

Hai đối tượng A và B tham chiếu lẫn nhau nhưng không còn đường đi từ bất kỳ GC root nào. Tracing GC có thể thu hồi chúng không?

**Gợi ý:** có. Collector lần theo từ roots nên không đánh dấu được A và B; cả hai có thể được thu hồi dù vẫn tham chiếu lẫn nhau.

### Tình huống B: tham chiếu còn sót

Một đối tượng không còn được nghiệp vụ sử dụng nhưng vẫn nằm trong cache toàn cục. Vì sao GC chưa thu hồi?

**Gợi ý:** cache vẫn giữ đường tham chiếu từ root tới đối tượng. Cần loại bỏ tham chiếu hoặc giới hạn vòng đời cache.

### Tình huống C: đóng tệp

Một đối tượng quản lý tệp trở nên unreachable. Có nên chờ GC để tệp được đóng không?

**Gợi ý:** không nên dựa vào thời điểm GC. Tệp là tài nguyên hệ thống; cần đóng tường minh hoặc cleanup xác định theo scope.

### Tình huống D: hệ thống điều khiển

Một bộ điều khiển có số lượng buffer cố định và deadline nghiêm ngặt. Mô hình nào có thể phù hợp?

**Gợi ý:** buffer pool hoặc vùng bộ nhớ cố định có thể giúp dự đoán thời gian và ngân sách. GC chuyên biệt vẫn có thể được cân nhắc nếu có bảo đảm đáp ứng deadline.

### Tình huống E: reference counting

A giữ tham chiếu tới B và B giữ tham chiếu tới A. Không còn thành phần nào khác dùng hai đối tượng. Vì sao reference counting đơn thuần chưa giải phóng được?

**Gợi ý:** mỗi đối tượng vẫn có một tham chiếu từ đối tượng kia, nên bộ đếm không về 0. Cần weak reference, phá chu trình hoặc cơ chế phát hiện chu trình bổ sung.

### Tình huống F: mô hình lai

Một ứng dụng dùng GC cho dữ liệu nghiệp vụ và pool cho buffer mạng. Điều này có mâu thuẫn không?

**Gợi ý:** không. Hai loại dữ liệu có đặc điểm vòng đời và yêu cầu khác nhau; mỗi vùng có thể dùng cơ chế quản lý phù hợp.

## 19. Ghi nhớ cốt lõi

**GC là một lựa chọn quản lý vòng đời đối tượng, không phải yêu cầu bắt buộc của mọi runtime.**

- Tracing GC lần theo từ GC roots để xác định đối tượng còn tiếp cận được; đối tượng không còn reachable có thể được thu hồi.
- GC phù hợp khi đồ thị đối tượng động, vòng đời khó xác định và có thể chấp nhận chi phí thu gom.
- Cấp phát tường minh, ownership/borrowing, RAII, reference counting, region/arena, pool, stack và dữ liệu tĩnh là những mô hình có thể không cần tracing GC.
- Mỗi mô hình có trade-off về độ an toàn, độ trễ, bộ nhớ phụ trội, khả năng chia sẻ và độ phức tạp.
- GC không bảo đảm giải phóng ngay và không thay thế cleanup tệp, socket, khóa, giao dịch hay handle.
- Nhiều runtime kết hợp GC với pool, arena hoặc quản lý tài nguyên xác định.

Hãy chọn cơ chế theo vòng đời dữ liệu, cấu trúc tham chiếu, ngân sách bộ nhớ, yêu cầu độ trễ và khả năng kiểm soát của hệ thống. Đây là nguyên tắc của **runtime chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình.
