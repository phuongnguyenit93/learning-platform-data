# Bộ nhớ đệm kết quả, vòng đời đối tượng và khả năng thu hồi

Bộ nhớ đệm kết quả (result cache) lưu lại kết quả của những phép tính đã thực hiện để có thể dùng lại khi gặp yêu cầu tương đương. Cách làm này giảm số lần tính toán lặp lại, nhưng mỗi kết quả được lưu cũng giữ lại bộ nhớ và có thể kéo dài vòng đời của các đối tượng liên quan.

Khi phân tích một thuật toán có cache, cần xem đồng thời ba vấn đề: **khi nào kết quả có thể được tái sử dụng, đối tượng nào còn sống và khi nào bộ nhớ có thể được thu hồi**. Một cache có tỷ lệ trúng cao vẫn có thể làm chương trình thiếu bộ nhớ nếu lưu không giới hạn. Ngược lại, thu hồi một đối tượng quá sớm có thể khiến phần khác của chương trình truy cập vào dữ liệu đã mất. Bài học này kết nối chi phí thời gian, không gian phụ trợ, vòng đời đối tượng và cách quản lý bộ nhớ trong các thuật toán.

## 1. Bộ nhớ đệm kết quả hoạt động như thế nào?

Giả sử một phép tính \(f(x)\) tốn nhiều thời gian và thường được gọi lại với cùng đầu vào. Thay vì tính lại mỗi lần, ta lưu cặp khóa và kết quả:

\[
\text{cache}[key(x)] = f(x)
\]

Khi có yêu cầu mới với đầu vào \(x\), chương trình tạo khóa tương ứng và kiểm tra cache:

1. Nếu khóa đã tồn tại, trả về kết quả đã lưu (cache hit).
2. Nếu khóa chưa tồn tại, tính \(f(x)\), lưu kết quả rồi trả về (cache miss).

Pseudocode:

    function cachedCompute(x):
        key = makeKey(x)

        if cache.contains(key):
            return cache[key]

        result = compute(x)
        cache[key] = result
        return result

Cache phù hợp khi kết quả có thể được tái sử dụng và chi phí tra cứu, lưu trữ nhỏ hơn lợi ích của việc tránh tính lại. Những trường hợp thường gặp gồm:

- Kết quả của hàm xác định, cùng đầu vào luôn cho cùng kết quả.
- Phân tích cú pháp hoặc biên dịch một biểu thức được dùng nhiều lần.
- Kết quả truy vấn dữ liệu ít thay đổi.
- Đường đi, khoảng cách hoặc trạng thái trung gian được truy vấn lặp lại.
- Các bài toán có nhiều lời gọi con trùng nhau, như quy hoạch động có ghi nhớ (memoization).

Không phải mọi phép tính đều nên cache. Nếu kết quả rẻ, đầu vào hiếm khi lặp lại hoặc kết quả phụ thuộc trạng thái thay đổi mà khóa không thể mô tả, cache có thể tăng chi phí và làm sai kết quả.

### 1.1. Memoization và cache kết quả

Memoization thường là kỹ thuật lưu kết quả theo đối số của một hàm để tránh giải lại cùng bài toán con. Nó thường được tích hợp trực tiếp vào hàm đệ quy hoặc hàm tính toán.

Cache kết quả là khái niệm rộng hơn: dữ liệu có thể được lưu trong bộ nhớ của tiến trình, trong dịch vụ dùng chung, hoặc ở một tầng lưu trữ bên ngoài. Cả hai đều tái sử dụng kết quả, nhưng phạm vi, vòng đời, chính sách loại bỏ và yêu cầu đồng bộ có thể khác nhau.

Ví dụ Fibonacci dạng đệ quy thuần có nhiều lời gọi lặp lại cùng một chỉ số. Memoization lưu \(F(i)\) sau lần tính đầu tiên; các lần sau tra cứu kết quả đã có. Với \(n\) cần tính, chỉ có \(n+1\) trạng thái từ 0 đến \(n\), thay vì cây lời gọi có số nhánh tăng theo hàm mũ.

### 1.2. Khóa cache phải mô tả đầy đủ đầu vào có ý nghĩa

Một lỗi quan trọng là tạo khóa không phân biệt được hai phép tính có kết quả khác nhau. Khóa cần chứa mọi yếu tố ảnh hưởng đến kết quả, chẳng hạn:

- Tất cả đối số có ý nghĩa của hàm.
- Phiên bản dữ liệu hoặc cấu hình.
- Ngôn ngữ, quyền truy cập hoặc ngữ cảnh người dùng nếu chúng làm thay đổi kết quả.
- Phiên bản thuật toán hoặc định dạng đầu ra khi kết quả phụ thuộc chúng.

Ví dụ, cache truy vấn giá sản phẩm chỉ theo productId có thể sai nếu giá còn phụ thuộc khu vực, loại tiền hoặc nhóm khách hàng. Khóa cần phản ánh các yếu tố đó, hoặc cache phải được tách theo ngữ cảnh tương ứng.

Khóa quá ngắn có thể trả kết quả của một yêu cầu khác. Khóa quá dài hoặc chứa thành phần không ổn định có thể khiến các yêu cầu tương đương không bao giờ dùng chung một mục cache.

## 2. Tính đúng đắn khi tái sử dụng kết quả

Cache là một phần của đường đi thực thi, nên cần có điều kiện bảo đảm kết quả cũ vẫn hợp lệ.

### 2.1. Kết quả phải còn tương ứng với trạng thái hiện tại

Nếu hàm tính toán phụ thuộc dữ liệu có thể thay đổi, kết quả đã lưu có thể trở nên lỗi thời. Ví dụ, kết quả tính tồn kho tại thời điểm \(t_0\) không nhất thiết đúng tại thời điểm \(t_1\) sau khi có giao dịch mới.

Có một số cách xử lý phổ biến:

- **Vô hiệu hóa tường minh:** khi dữ liệu nguồn thay đổi, xóa hoặc đánh dấu mục cache liên quan là không hợp lệ.
- **Phiên bản hóa:** đưa phiên bản dữ liệu vào khóa. Khi dữ liệu đổi phiên bản, yêu cầu mới tự tra một khóa khác.
- **Thời hạn sống (TTL):** chỉ cho phép mục cache được dùng trong một khoảng thời gian.
- **Làm mới nền:** tiếp tục phục vụ kết quả cũ trong khi tính lại, nếu yêu cầu nghiệp vụ cho phép dữ liệu tạm thời chưa mới nhất.

TTL giới hạn tuổi của mục cache, nhưng không tự bảo đảm dữ liệu luôn mới. Nếu dữ liệu nguồn thay đổi ngay sau khi cache được ghi, mục đó vẫn có thể lỗi thời trong thời gian TTL còn hiệu lực. Khi cần tính đúng tức thời, phải có cơ chế đồng bộ hoặc vô hiệu hóa phù hợp với yêu cầu nhất quán.

### 2.2. Phân biệt vô hiệu hóa và loại bỏ

Hai thao tác này có mục đích khác nhau:

- **Vô hiệu hóa (invalidation):** mục cache không còn được phép dùng vì kết quả không còn đúng hoặc không còn phù hợp.
- **Loại bỏ (eviction):** mục cache bị xóa để giải phóng dung lượng hoặc theo chính sách quản lý cache.

Một mục có thể bị loại bỏ dù vẫn đúng; khi cần, chương trình tính lại. Một mục có thể phải bị vô hiệu hóa dù cache còn nhiều chỗ trống, vì dữ liệu nguồn đã thay đổi.

Nếu nhầm lẫn hai khái niệm, chương trình có thể tiếp tục trả dữ liệu lỗi thời chỉ vì mục đó chưa bị đẩy ra khỏi cache.

### 2.3. Kết quả có thể bị thay đổi sau khi trả về

Nếu cache lưu một đối tượng có thể thay đổi, trả trực tiếp tham chiếu đến đối tượng đó có thể làm lần gọi sau nhận kết quả đã bị người gọi sửa.

Ví dụ, chương trình lấy một kết quả từ cache rồi thêm phần tử vào danh sách bên trong đối tượng. Nếu đó là cùng đối tượng đang được cache, thao tác thêm phần tử cũng thay đổi dữ liệu lưu trữ. Điều này có thể phá vỡ tính đúng đắn và làm kết quả của các lời gọi sau phụ thuộc thứ tự gọi.

Một số cách phòng tránh:

- Lưu đối tượng bất biến (immutable) nếu phù hợp.
- Trả bản sao khi người gọi cần quyền sửa dữ liệu.
- Chỉ cho phép sửa qua API kiểm soát được và cập nhật phiên bản cache.
- Tách dữ liệu chia sẻ khỏi trạng thái riêng của từng người gọi.

Bản sao sâu có thể tốn thời gian và bộ nhớ đáng kể. Vì vậy, cần cân nhắc chi phí sao chép so với lợi ích của cache.

## 3. Chính sách giữ và loại bỏ mục cache

Cache có dung lượng hữu hạn thường phải chọn mục nào được giữ lại khi đạt giới hạn.

| Chính sách | Cách hoạt động | Phù hợp khi |
|---|---|---|
| FIFO | Loại mục được đưa vào sớm nhất | Muốn chính sách đơn giản, ít theo dõi truy cập |
| LRU | Loại mục ít được sử dụng gần đây nhất | Truy cập gần đây là tín hiệu cho khả năng dùng lại |
| LFU | Loại mục có tần suất truy cập thấp nhất | Có nhóm khóa phổ biến ổn định |
| TTL | Mục hết hạn sau một khoảng thời gian | Kết quả chỉ nên được dùng trong một thời hạn |
| Dung lượng theo byte | Loại mục cho đến khi tổng bộ nhớ dưới giới hạn | Kích thước kết quả biến thiên nhiều |

LRU thường được cài bằng cách kết hợp bảng băm và danh sách liên kết hai chiều. Bảng băm tìm mục theo khóa; danh sách liên kết giữ thứ tự truy cập. Khi một mục được dùng, nó được đưa lên đầu danh sách. Khi cache đầy, mục ở cuối danh sách bị loại bỏ.

Với bảng băm và danh sách liên kết, thao tác tra cứu, cập nhật thứ tự và loại mục thường có chi phí kỳ vọng \(O(1)\). Tuy nhiên, cấu trúc cần thêm bộ nhớ cho khóa, giá trị, nút danh sách và metadata. Chính sách thực tế còn có chi phí đồng bộ nếu nhiều luồng cùng truy cập.

### 3.1. Giới hạn theo số mục và theo byte

Giới hạn 1.000 mục không đồng nghĩa giới hạn bộ nhớ ổn định nếu mỗi mục có kích thước khác nhau. Một cache có thể chứa 1.000 kết quả nhỏ hoặc 1.000 kết quả rất lớn.

Nếu kích thước mục thứ \(i\) là \(s_i\), tổng bộ nhớ dữ liệu cache xấp xỉ:

\[
S_{\mathrm{cache}}=\sum_{i\in C}s_i+S_{\mathrm{metadata}}
\]

trong đó \(C\) là tập mục đang được giữ. Giới hạn theo byte kiểm soát trực tiếp hơn mức tiêu thụ bộ nhớ. Hệ thống có thể đồng thời giới hạn số mục để kiểm soát overhead của bảng băm, nút liên kết và đối tượng nhỏ.

### 3.2. Cache không giới hạn có thể trở thành nguồn rò rỉ bộ nhớ

Nếu mỗi khóa mới đều được thêm vào cache và không bao giờ bị loại bỏ, số mục có thể tăng theo số yêu cầu hoặc số đầu vào phân biệt. Dù mỗi kết quả vẫn đúng, bộ nhớ giữ lại tăng dần.

Về mặt phân tích, nếu có \(u(n)\) khóa khác nhau được lưu, mỗi mục chiếm trung bình \(s\) byte, bộ nhớ cache tăng gần:

\[
S(n)=\Theta(u(n)\,s)
\]

Nếu \(u(n)\) không bị chặn theo thời gian, cache có thể tiếp tục lớn lên. Một giới hạn dung lượng, chính sách TTL hoặc eviction phù hợp giúp kiểm soát lượng dữ liệu còn được giữ.

## 4. Vòng đời của một đối tượng

Để hiểu cache ảnh hưởng đến bộ nhớ ra sao, cần hiểu một đối tượng đi qua những trạng thái nào từ khi được tạo đến khi bộ nhớ của nó có thể được thu hồi.

Một mô hình khái quát:

1. **Cấp phát:** vùng nhớ được dành cho đối tượng.
2. **Khởi tạo:** trường dữ liệu được thiết lập để đối tượng ở trạng thái hợp lệ.
3. **Đang được sử dụng:** một hoặc nhiều phần của chương trình có thể truy cập đối tượng.
4. **Mất khả năng truy cập:** không còn đường tham chiếu hợp lệ từ các gốc sống của chương trình đến đối tượng.
5. **Có thể thu hồi:** cơ chế quản lý bộ nhớ xác định vùng nhớ không còn cần thiết.
6. **Đã thu hồi:** vùng nhớ được trả về bộ cấp phát hoặc có thể được tái sử dụng.

Các trạng thái này không nhất thiết xuất hiện ngay lập tức theo cùng một thời điểm trong mọi ngôn ngữ. Trong môi trường có bộ thu gom rác, một đối tượng không còn được dùng về mặt nghiệp vụ có thể vẫn chưa được thu hồi nếu còn tham chiếu mạnh giữ nó sống.

### 4.1. Tham chiếu và khả năng tiếp cận

Có thể xem các đối tượng như một đồ thị:

- Mỗi đối tượng là một đỉnh.
- Mỗi tham chiếu từ đối tượng này đến đối tượng khác là một cạnh.
- Các gốc sống (GC roots) là những điểm bắt đầu mà chương trình có thể truy cập, chẳng hạn biến toàn cục, biến cục bộ còn sống trên stack, thanh ghi hoặc tham chiếu từ runtime.

Một đối tượng còn sống theo cơ chế tracing garbage collection nếu nó có thể được đi tới từ một gốc sống theo các tham chiếu mạnh.

Sơ đồ quan hệ có thể hình dung như sau:

    Gốc sống -> Đối tượng A -> Đối tượng B
           \
            -> Cache -> Kết quả được lưu

    Đối tượng X -> Đối tượng Y
    (không có đường đi từ gốc sống đến X hoặc Y)

Trong sơ đồ, A, B, cache và kết quả được lưu còn có thể truy cập từ gốc sống. X và Y không có đường đi từ gốc sống; nếu không còn cơ chế nào khác giữ chúng, chúng có thể được thu hồi bởi bộ thu gom rác.

### 4.2. Tham chiếu mạnh và tham chiếu yếu

Tham chiếu mạnh giữ đối tượng có thể truy cập được. Nếu cache giữ tham chiếu mạnh đến một kết quả, kết quả đó vẫn sống ngay cả khi phần còn lại của chương trình không còn cần nó.

Tham chiếu yếu (weak reference) cho phép quan sát một đối tượng mà không giữ nó sống theo quy tắc thu gom rác. Nếu không còn tham chiếu mạnh, đối tượng có thể bị thu hồi; khi đọc tham chiếu yếu, chương trình phải xử lý khả năng đối tượng đã biến mất.

Weak reference hữu ích cho một số bảng tra cứu phụ trợ, cache không sở hữu vòng đời của đối tượng và metadata gắn với đối tượng. Tuy nhiên, nó không thay thế chính sách dung lượng: đối tượng còn được nơi khác giữ mạnh vẫn có thể tồn tại lâu, và cache vẫn cần quản lý số khóa cùng metadata của chính nó.

## 5. Cơ chế thu hồi bộ nhớ

Các ngôn ngữ và runtime có thể dùng những cơ chế khác nhau để xác định khi nào một đối tượng không còn cần thiết.

### 5.1. Quản lý thủ công

Trong quản lý thủ công, chương trình hoặc lập trình viên phải giải phóng vùng nhớ khi không còn sử dụng. Cách làm này cho phép kiểm soát rõ thời điểm thu hồi nhưng đòi hỏi kỷ luật cao.

Các lỗi thường gặp:

- **Quên giải phóng:** vùng nhớ không còn được dùng nhưng vẫn bị giữ lại.
- **Giải phóng hai lần:** cùng một vùng nhớ bị trả lại nhiều lần, có thể làm hỏng trạng thái bộ cấp phát.
- **Dùng sau khi giải phóng:** tham chiếu vẫn được dùng sau khi vùng nhớ đã được thu hồi.
- **Giải phóng quá sớm:** một phần khác của chương trình vẫn cần đối tượng.

Các ngôn ngữ có quyền sở hữu hoặc cơ chế mượn tham chiếu có thể phát hiện hoặc ngăn một số lỗi này ngay khi biên dịch.

### 5.2. Đếm tham chiếu

Đếm tham chiếu (reference counting) duy trì số lượng tham chiếu đang trỏ đến một đối tượng. Khi một tham chiếu được tạo, bộ đếm tăng; khi tham chiếu bị loại bỏ, bộ đếm giảm. Khi bộ đếm về 0, đối tượng có thể được giải phóng ngay.

Ưu điểm là thời điểm giải phóng thường dễ dự đoán hơn so với tracing garbage collection. Tuy nhiên, chu trình tham chiếu gây vấn đề.

Ví dụ, đối tượng A tham chiếu B và B tham chiếu A. Khi mọi tham chiếu từ bên ngoài đến cả hai bị bỏ, bộ đếm của mỗi đối tượng vẫn có thể là 1 do tham chiếu trong chu trình. Bộ đếm không về 0, nên một bộ đếm tham chiếu đơn giản không thể tự thu hồi chu trình đó.

Một số runtime kết hợp đếm tham chiếu với bộ thu gom chu trình hoặc cơ chế khác để xử lý trường hợp này.

### 5.3. Tracing garbage collection

Tracing garbage collection bắt đầu từ các gốc sống và lần theo tham chiếu để đánh dấu những đối tượng còn có thể truy cập. Các đối tượng không được đánh dấu là ứng viên thu hồi.

Cơ chế này có thể thu hồi chu trình tham chiếu nếu toàn bộ chu trình không còn đường đi từ gốc sống. Đổi lại, thời điểm thu hồi không nhất thiết trùng với thời điểm đối tượng mất tham chiếu cuối cùng. Runtime có thể chờ một chu kỳ thu gom phù hợp.

Vì vậy, “đối tượng không còn được dùng” và “bộ nhớ đã được trả lại” là hai thời điểm khác nhau. Bộ nhớ heap mà runtime quản lý cũng không nhất thiết được trả ngay cho hệ điều hành sau mỗi lần thu gom; runtime có thể giữ vùng nhớ để tái sử dụng cho các lần cấp phát tiếp theo.

### 5.4. Bộ nhớ có thể thu hồi và tài nguyên ngoài bộ nhớ

Thu gom bộ nhớ không đồng nghĩa với giải phóng mọi tài nguyên. Một đối tượng có thể giữ file handle, socket, khóa, kết nối cơ sở dữ liệu hoặc tài nguyên hệ điều hành.

Những tài nguyên này thường cần được đóng hoặc trả lại một cách tường minh, chẳng hạn bằng close, dispose, defer, using hoặc cơ chế RAII tùy ngôn ngữ. Không nên dựa vào thời điểm garbage collector chạy để giải phóng tài nguyên có giới hạn.

Ví dụ, nếu cache giữ một đối tượng chứa socket mở, loại mục khỏi cache có thể làm đối tượng mất khả năng truy cập từ cache. Nhưng socket chỉ được đóng đúng cách nếu vòng đời tài nguyên được quản lý riêng hoặc đối tượng có cơ chế cleanup đáng tin cậy.

## 6. Vì sao đối tượng vẫn sống dù chương trình không còn cần nó?

Một đối tượng chỉ có thể được thu hồi khi cơ chế quản lý bộ nhớ xác định nó không còn được giữ bởi các tham chiếu có ý nghĩa. Một tham chiếu sót lại có thể giữ cả một cụm đối tượng sống.

### 6.1. Cache giữ tham chiếu mạnh

Giả sử một cache toàn cục lưu kết quả gồm một cây đối tượng lớn. Dù màn hình đã đóng hoặc yêu cầu đã hoàn tất, cache vẫn giữ tham chiếu đến kết quả. Từ gốc toàn cục, bộ thu gom rác vẫn đi đến cache rồi đến toàn bộ cây đối tượng.

Do đó, đối tượng chưa thể thu hồi. Đây là lý do cache cần giới hạn dung lượng, TTL hoặc eviction. Việc cache có chức năng tái sử dụng không làm nó được miễn trừ khỏi phân tích vòng đời.

### 6.2. Tham chiếu trong closure, listener và cấu trúc toàn cục

Các đối tượng có thể bị giữ lại bởi:

- Closure giữ biến bên ngoài.
- Event listener chưa được gỡ bỏ.
- Timer hoặc callback chạy lặp.
- Bảng đăng ký hoặc singleton toàn cục.
- Hàng đợi công việc chưa được xử lý.
- Cấu trúc đồ thị hoặc cây vẫn giữ liên kết đến nút cũ.

Ví dụ, một thành phần giao diện bị tháo khỏi màn hình nhưng listener trên đối tượng toàn cục vẫn giữ closure tham chiếu đến thành phần đó. Cả thành phần và các đối tượng mà nó tham chiếu có thể tiếp tục sống.

### 6.3. Rò rỉ bộ nhớ trong môi trường có garbage collection

Rò rỉ bộ nhớ không chỉ xảy ra khi phải tự gọi free. Trong môi trường có garbage collection, chương trình vẫn có thể giữ tham chiếu đến những đối tượng không còn cần thiết. Các đối tượng đó vẫn reachable nên collector không thể thu hồi.

Một cache không giới hạn, danh sách lịch sử không được cắt bớt hoặc map lưu mọi khóa từng gặp đều có thể tạo ra dạng rò rỉ này.

## 7. Phân tích chi phí thời gian và không gian của cache

Cache trao đổi bộ nhớ để giảm thời gian tính lại. Phân tích cần tính cả chi phí tra cứu, cập nhật, loại bỏ và bộ nhớ giữ lại.

### 7.1. Chi phí kỳ vọng khi có cache

Gọi:

- \(T_L\): thời gian tra cứu cache.
- \(T_C\): thời gian tính kết quả khi cache miss.
- \(T_S\): thời gian lưu kết quả.
- \(h\): xác suất hoặc tỷ lệ cache hit trong mô hình tải đang xét.

Một mô hình đơn giản cho thời gian trung bình mỗi yêu cầu là:

\[
\mathbb E[T]
\approx T_L+(1-h)(T_C+T_S)
\]

Mô hình này giả định cache hit chỉ cần tra cứu, còn cache miss cần tính và lưu kết quả; nó bỏ qua một số chi phí như đồng bộ, eviction và sao chép. Nếu \(T_C\) rất lớn và \(h\) cao, cache có thể giảm thời gian đáng kể. Nếu phép tính vốn rẻ hoặc \(h\) thấp, chi phí tra cứu và quản lý cache có thể làm chương trình chậm hơn.

Tỷ lệ hit cần được đo trên tải phù hợp. Một benchmark lặp cùng một khóa hàng triệu lần có thể cho hit rate rất cao nhưng không đại diện cho tải có nhiều khóa duy nhất.

### 7.2. Chi phí không gian

Nếu cache giữ tối đa \(C\) mục và mỗi mục có kích thước trung bình \(s\), bộ nhớ dữ liệu cache xấp xỉ:

\[
S_{\mathrm{cache}}=O(Cs)
\]

Nếu \(s\) đã tính cả khóa, kết quả và metadata thì biểu thức bao quát phần lưu trữ chính. Nếu không, cần cộng overhead của cấu trúc dữ liệu, tham chiếu, bảng băm và chính sách eviction.

Với kích thước mục khác nhau, dùng tổng kích thước thực tế:

\[
S_{\mathrm{cache}}
=O\left(\sum_{i\in C}s_i+M\right)
\]

trong đó \(M\) là metadata và overhead cấu trúc.

### 7.3. Không gian đỉnh và số byte đã cấp phát

Phân tích không gian cần phân biệt:

- **Tổng lượng cấp phát:** tổng byte được yêu cầu trong suốt quá trình chạy.
- **Bộ nhớ còn sống:** bộ nhớ thuộc các đối tượng hiện vẫn có thể truy cập.
- **Bộ nhớ đỉnh:** lượng bộ nhớ còn sống lớn nhất tại một thời điểm.
- **Bộ nhớ giữ lại:** bộ nhớ còn bị giữ bởi cache, gốc sống hoặc tham chiếu lâu dài.

Một thuật toán có thể cấp phát tổng cộng rất nhiều byte qua hàng triệu đối tượng tạm thời nhưng chỉ cần một lượng bộ nhớ sống nhỏ nếu các đối tượng cũ được thu hồi hoặc tái sử dụng. Ngược lại, cache giữ kết quả lâu dài có thể làm bộ nhớ sống và bộ nhớ đỉnh tăng theo số mục được lưu.

Khi nói độ phức tạp không gian \(O(n)\), cần xác định đang tính bộ nhớ phụ trợ đỉnh theo kích thước đầu vào, có tính cache hay không, và cache có giới hạn cố định hay tăng theo \(n\).

## 8. Cạnh tranh khi nhiều luồng cùng dùng cache

Trong chương trình song song, nhiều luồng có thể cùng tra cứu hoặc ghi một khóa.

Một tình huống phổ biến là cache stampede: nhiều yêu cầu cùng thấy một khóa chưa có, rồi cùng tính một kết quả đắt tiền. Cache cuối cùng chỉ cần một giá trị, nhưng CPU và I/O đã bị lặp lại nhiều lần.

Một số cách xử lý:

- **Single-flight:** với mỗi khóa, chỉ cho một luồng tính; các luồng khác chờ kết quả đó.
- **Khóa theo mục:** chỉ đồng bộ các yêu cầu cùng khóa, tránh khóa toàn bộ cache.
- **Tính trước:** tạo sẵn kết quả cho các khóa phổ biến nếu chi phí và nhu cầu có thể dự đoán.
- **Giới hạn công việc đồng thời:** tránh quá nhiều cache miss lớn làm bộ nhớ tạm thời tăng đột biến.

Đồng bộ cũng có chi phí. Khóa toàn cục đơn giản nhưng có thể làm giảm song song; khóa theo mục phức tạp hơn nhưng cho phép nhiều khóa khác nhau được tính đồng thời.

Khi có nhiều luồng, cần bảo đảm một mục không bị đọc dở trong lúc bị thay thế hoặc giải phóng. Các cấu trúc cache phải có quy tắc nhất quán và vòng đời rõ ràng cho kết quả đang được người gọi sử dụng.

## 9. Quy trình thiết kế và đánh giá cache

Có thể dùng quy trình sau khi quyết định lưu kết quả:

1. **Xác định phép tính có thể tái sử dụng.** Cùng một khóa có thực sự bảo đảm cùng một kết quả không?
2. **Xây dựng khóa đầy đủ.** Bao gồm tất cả đối số, phiên bản dữ liệu và ngữ cảnh có ảnh hưởng.
3. **Xác định yêu cầu mới dữ liệu.** Chọn vô hiệu hóa, phiên bản hóa, TTL hoặc làm mới theo mức nhất quán cần có.
4. **Chọn giới hạn dung lượng.** Quyết định giới hạn số mục, số byte hoặc cả hai.
5. **Chọn chính sách eviction.** Dựa trên đặc điểm truy cập và chi phí tính lại.
6. **Xác định quyền sở hữu đối tượng.** Cache giữ tham chiếu mạnh hay yếu? Người gọi có được sửa kết quả không?
7. **Quản lý tài nguyên riêng.** Đóng file, socket và kết nối theo vòng đời tường minh.
8. **Xử lý truy cập đồng thời.** Quy định hành vi khi nhiều luồng cùng miss một khóa.
9. **Đo cả lợi ích lẫn chi phí.** Theo dõi hit rate, miss rate, eviction, byte đang giữ, bộ nhớ đỉnh, thời gian tính lại và độ trễ.
10. **Thử tải có nhiều khóa khác nhau.** Đánh giá cả tải lặp lại và tải gần như không có cache hit.

## 10. Những nhầm lẫn thường gặp

**Cho rằng cache luôn làm chương trình nhanh hơn.** Cache có chi phí tra cứu, cấp phát, sao chép, đồng bộ và loại bỏ. Lợi ích phụ thuộc tỷ lệ hit và chi phí tính lại.

**Dùng khóa không đầy đủ.** Hai yêu cầu khác nhau có thể dùng chung một khóa và nhận nhầm kết quả.

**Coi TTL là bảo đảm dữ liệu luôn mới.** TTL chỉ giới hạn tuổi tối đa theo thời gian cấu hình; dữ liệu có thể thay đổi ngay sau khi cache được ghi.

**Nhầm eviction với invalidation.** Eviction giải phóng dung lượng; invalidation ngăn dùng kết quả không còn đúng.

**Giới hạn số mục nhưng bỏ qua kích thước từng mục.** Một số lượng mục cố định vẫn có thể tiêu thụ nhiều bộ nhớ nếu kết quả lớn.

**Cho rằng garbage collection tự sửa được rò rỉ.** Đối tượng còn reachable từ cache, listener hoặc biến toàn cục không thể bị thu hồi bởi tracing collector.

**Dựa vào garbage collection để đóng tài nguyên.** File handle, socket và kết nối cần được quản lý theo vòng đời riêng.

**Đo tổng lượng cấp phát thay cho bộ nhớ đỉnh.** Tổng lượng cấp phát không cho biết bao nhiêu đối tượng cùng sống tại một thời điểm.

## 11. Bài tập tự luyện

1. Một hàm tính kết quả trong 100 ms, tra cứu cache tốn 1 ms. Nếu tỷ lệ hit là 80%, hãy ước lượng thời gian trung bình mỗi yêu cầu theo mô hình đơn giản, chưa tính chi phí eviction.
2. Một cache giữ tối đa 500 mục. Vì sao giới hạn này chưa đủ kiểm soát bộ nhớ nếu kích thước kết quả thay đổi rất lớn?
3. Một kết quả truy vấn phụ thuộc userId, productId và region. Nếu khóa chỉ chứa productId, hãy mô tả một trường hợp cache trả kết quả sai.
4. Một cache có TTL 10 phút. Dữ liệu nguồn thay đổi sau 1 phút. Kết quả cũ có thể được phục vụ trong bao lâu? Cần thêm cơ chế nào nếu yêu cầu cập nhật tức thời?
5. Hai đối tượng A và B tham chiếu lẫn nhau nhưng không còn tham chiếu từ gốc sống. Vì sao tracing garbage collection có thể thu hồi chúng, trong khi reference counting đơn giản có thể không?
6. Một đối tượng đã bị xóa khỏi cache nhưng vẫn được một listener toàn cục giữ tham chiếu. Vì sao bộ nhớ chưa thể thu hồi?
7. Phân biệt tổng lượng cấp phát, bộ nhớ còn sống và bộ nhớ đỉnh. Đại lượng nào phù hợp nhất khi đánh giá nguy cơ vượt giới hạn heap?
8. Nhiều luồng cùng yêu cầu một khóa cache chưa tồn tại. Hãy mô tả cache stampede và cách single-flight giảm công việc lặp lại.

Bộ nhớ đệm kết quả có thể giảm thời gian tính toán khi đầu vào lặp lại, nhưng mỗi mục được giữ sẽ kéo dài vòng đời của dữ liệu và làm tăng bộ nhớ sống. Muốn cache vừa đúng vừa hiệu quả, cần xác định khóa đầy đủ, chính sách mới dữ liệu, giới hạn dung lượng, quyền sở hữu tham chiếu và cách thu hồi. Phân tích đồng thời thời gian, bộ nhớ đỉnh và vòng đời đối tượng giúp đánh giá đúng lợi ích cũng như chi phí của kỹ thuật này.
