# Xây thuộc tính cùng generator cho collection hoặc phép chuyển đổi

Kiểm thử một collection hoặc một phép chuyển đổi dữ liệu thường gặp khó khăn khi số lượng input lớn và expected output không dễ liệt kê. Một hàm sắp xếp có thể nhận danh sách với mọi độ dài, phần tử trùng, giá trị biên và thứ tự bất kỳ. Một bộ chuyển đổi có thể nhận nhiều biểu diễn tương đương, dữ liệu thiếu trường hoặc cấu trúc lồng nhau. Viết từng ví dụ thủ công giúp kiểm tra các trường hợp quan trọng, nhưng khó khám phá hết những tổ hợp đầu vào.

Property-based testing (PBT) giải quyết vấn đề bằng cách mô tả thuộc tính phải đúng với nhiều input được sinh tự động. Generator tạo dữ liệu theo miền đã định nghĩa; property mô tả invariant hoặc quan hệ kết quả; framework chạy nhiều trường hợp và tìm input làm thuộc tính thất bại. Khi có lỗi, shrinking rút gọn input để tạo phản ví dụ dễ hiểu và có thể chuyển thành test hồi quy.

Bài học này hướng dẫn xây thuộc tính cùng generator cho collection hoặc phép chuyển đổi. Trọng tâm là xác định miền dữ liệu, ràng buộc generator, phân bố trường hợp, viết property có oracle rõ, kiểm tra cấu trúc collection, xác minh các phép biến đổi và quản lý phản ví dụ. Cách làm kết hợp với phân lớp tương đương, giá trị biên, kiểm thử theo mô hình và truy vết yêu cầu để việc sinh dữ liệu tự động tạo ra bằng chứng có ý nghĩa.

## 1. Khi nào dùng property-based testing?

PBT kiểm tra một thuộc tính tổng quát trên nhiều input thay vì chỉ so sánh một số input cố định với output được viết sẵn.

Ví dụ, với hàm loại bỏ phần tử trùng khỏi danh sách:

- Kết quả không chứa phần tử trùng theo quy tắc equality đã chọn.
- Mọi giá trị xuất hiện trong kết quả đều có trong input.
- Mỗi giá trị hợp lệ trong input được giữ lại theo chính sách.
- Gọi hàm hai lần không làm thay đổi kết quả nếu phép biến đổi được định nghĩa là idempotent.

Test ví dụ có thể kiểm tra một danh sách cụ thể như [3, 1, 3, 2]. PBT có thể sinh danh sách rỗng, danh sách một phần tử, nhiều phần tử trùng, phần tử âm, chuỗi Unicode hoặc danh sách dài để kiểm tra cùng các property.

### 1.1. Bài toán phù hợp

PBT đặc biệt hữu ích khi:

- Miền input lớn hoặc gần như vô hạn.
- Có thể mô tả quy tắc đúng bằng invariant.
- Có nhiều cấu trúc dữ liệu và tổ hợp giá trị.
- Expected output khó liệt kê nhưng có quan hệ có thể kiểm tra.
- Muốn tìm phản ví dụ ngoài các ví dụ mà người viết test đã nghĩ tới.
- Có thể rút gọn input thất bại thành trường hợp nhỏ.

Ví dụ phù hợp:

- Sắp xếp, lọc, ánh xạ, gộp và loại trùng collection.
- Chuyển đổi giữa JSON, DTO, domain object và database record.
- Chuẩn hóa chuỗi, ngày tháng hoặc mã định danh.
- Phân trang, nhóm, tổng hợp và phân loại dữ liệu.
- Parser và serializer.
- Thuật toán trên cây, đồ thị hoặc cấu trúc lồng nhau.
- Các phép tính có invariant về số lượng, thứ tự hoặc bảo toàn dữ liệu.

### 1.2. Khi nào test ví dụ vẫn cần thiết?

PBT không thay thế hoàn toàn example-based testing. Test ví dụ vẫn hữu ích khi:

- Acceptance criterion yêu cầu một kết quả cụ thể.
- Có lỗi đã biết cần giữ thành regression test.
- Một mã lỗi hoặc thông báo cụ thể cần xác minh.
- Cần kiểm tra một boundary được phê duyệt.
- Dữ liệu mẫu giúp người đọc hiểu quy tắc nghiệp vụ.
- Generator khó tạo ra một trạng thái hiếm nhưng quan trọng.

Cách kết hợp tốt là giữ các ví dụ trọng yếu và dùng PBT để mở rộng số lượng input trong cùng miền.

### 1.3. Property phải bắt nguồn từ hợp đồng

Không tự đặt property chỉ vì nó có vẻ hợp lý về mặt toán học. Property phải đúng theo yêu cầu, mô hình dữ liệu hoặc contract.

Ví dụ, một hàm deduplicate có thể giữ phần tử xuất hiện đầu tiên, giữ phần tử cuối cùng hoặc không cam kết thứ tự. Property về thứ tự phải căn cứ vào contract. Nếu API không cam kết thứ tự, test không nên ép output có thứ tự cụ thể.

## 2. Xác định miền dữ liệu trước khi viết generator

Generator là bộ tạo input. Chất lượng của PBT phụ thuộc vào việc generator tạo đúng miền dữ liệu và đủ đa dạng để kích hoạt các quy tắc cần kiểm tra.

Trước khi viết generator, xác định:

- Kiểu collection: list, array, set, map, queue, tree hoặc graph.
- Kiểu phần tử.
- Miền giá trị của từng trường.
- Quan hệ giữa các phần tử.
- Ràng buộc về số lượng và cấu trúc.
- Giá trị hợp lệ, không hợp lệ và biên.
- Equality, ordering và identity semantics.
- Quy tắc null, missing và duplicate.
- Kích thước tối đa mà test được phép sinh.
- Các invariant phải giữ trước và sau phép biến đổi.

### 2.1. Miền dữ liệu của collection

Ví dụ một collection Enrollment có thể chứa:

- learnerId: mã người học.
- courseId: mã khóa học.
- status: pending, active, cancelled hoặc completed.
- createdAt: thời điểm tạo.
- score: điểm có thể chưa có.
- metadata: thông tin bổ sung.

Các ràng buộc có thể gồm:

- Mỗi enrollment có learnerId và courseId hợp lệ.
- Một người học không có hai enrollment active cho cùng khóa học.
- Score chỉ có khi trạng thái cho phép.
- createdAt không được nằm ngoài miền thời gian được chấp nhận.
- status thuộc enum được định nghĩa.

Nếu generator tạo dữ liệu vi phạm ràng buộc mà property giả định dữ liệu hợp lệ, test có thể thất bại do input không thuộc miền. Cần phân biệt generator hợp lệ với generator cố ý tạo dữ liệu invalid để kiểm tra validation.

### 2.2. Miền hợp lệ và miền không hợp lệ

Có thể tạo hai generator riêng:

- validEnrollmentGenerator: luôn tạo enrollment hợp lệ theo model.
- rawEnrollmentGenerator: có thể tạo field thiếu, enum lạ, giá trị biên hoặc quan hệ sai.

Không nên dùng một generator không kiểm soát rồi thêm nhiều điều kiện lọc sau khi sinh. Cách đó có thể loại bỏ phần lớn input và làm số lần thử thực tế thấp hơn dự kiến.

### 2.3. Ràng buộc giữa các trường

Một object có thể có điều kiện phụ thuộc:

- status = completed yêu cầu completedAt có giá trị.
- status = pending không có completedAt.
- score nằm trong miền 0 đến 100 nếu có.
- currency quyết định precision của amount.
- parentId phải trỏ tới một node khác tồn tại nếu mô hình yêu cầu.

Generator nên xây object theo dependency đó, hoặc tạo dữ liệu nền rồi dẫn xuất các trường phụ thuộc. Không tạo từng field độc lập nếu điều đó thường xuyên sinh object bất khả thi.

### 2.4. Xác định equality và ordering

Collection có thể so sánh phần tử theo:

- Giá trị toàn bộ object.
- Một khóa định danh.
- Một số trường được chọn.
- Case-sensitive hoặc case-insensitive.
- Comparator tùy chỉnh.
- Identity của object trong bộ nhớ.

Ví dụ, hai enrollment có cùng learnerId và courseId nhưng khác createdAt có được coi là trùng không? Generator và property cần dùng cùng quy tắc equality mà sản phẩm cam kết.

## 3. Thiết kế generator có chủ đích

Generator tốt cần tạo input đa dạng nhưng vẫn có ý nghĩa. Một generator chỉ sinh giá trị ngẫu nhiên đều trong miền rộng có thể hiếm khi tạo được các trường hợp cần thiết như list rỗng, duplicate, boundary hoặc dữ liệu lệch phân bố.

### 3.1. Generator cho giá trị nguyên thủy

Bắt đầu từ generator cho:

- Integer và decimal.
- Boolean.
- String.
- Enum.
- Date, time và instant.
- Optional/null.
- ID hoặc key.
- Byte array.

Định nghĩa rõ miền hợp lệ và cách tạo invalid input. Ví dụ, scoreGenerator có thể sinh điểm từ 0 đến 100; invalidScoreGenerator có thể sinh số âm, lớn hơn 100, chuỗi hoặc null nếu schema không cho phép.

### 3.2. Generator cho collection

Một generator cho list nên kiểm soát:

- Độ dài.
- Giá trị phần tử.
- Tỷ lệ phần tử trùng.
- Tỷ lệ phần tử đặc biệt.
- Thứ tự.
- Mẫu phân bố.

Các lớp kích thước thường hữu ích:

| Nhóm | Ví dụ độ dài | Mục đích |
|---|---:|---|
| Empty | 0 | Kiểm tra collection rỗng |
| Singleton | 1 | Kiểm tra phần tử đơn |
| Small | 2–5 | Dễ shrink và kiểm tra tương tác |
| Medium | 6–50 | Kiểm tra nhiều phần tử |
| Large | Theo giới hạn test | Kiểm tra xử lý kích thước lớn |

Không phải mọi test đều cần tạo list rất lớn. Kích thước lớn làm tăng thời gian chạy và chi phí shrink. Dùng phân bố có trọng số để các kích thước nhỏ và biên xuất hiện thường xuyên, đồng thời vẫn có một tỷ lệ input lớn.

### 3.3. Sinh phần tử trùng có chủ đích

Nếu chỉ sinh số ngẫu nhiên trên một miền rất rộng, khả năng trùng có thể thấp. Để kiểm tra deduplication hoặc grouping, generator nên có các chiến lược:

- Sinh các phần tử hoàn toàn độc lập.
- Chọn một số phần tử nền rồi lấy mẫu lặp lại.
- Tạo các nhóm có cùng key nhưng khác payload.
- Tạo toàn bộ phần tử giống nhau.
- Tạo collection chỉ có unique item.

Nhờ đó, test không phụ thuộc vào xác suất tình cờ tạo duplicate.

### 3.4. Sinh thứ tự có cấu trúc

Với thuật toán sort hoặc merge, nên có các dạng:

- Đã tăng dần.
- Đã giảm dần.
- Gần như đã sắp xếp.
- Thứ tự ngẫu nhiên.
- Nhiều phần tử có cùng key.
- Các giá trị xen kẽ thấp và cao.

Một generator có thể chọn một cấu trúc trước rồi tạo dữ liệu phù hợp. Điều này giúp phủ các tình huống mà random shuffle thuần túy có thể không tạo đủ thường xuyên.

### 3.5. Sinh Unicode và chuỗi đặc biệt

Với phép chuyển đổi chuỗi, generator nên cân nhắc:

- Chuỗi rỗng.
- Khoảng trắng đầu/cuối.
- Nhiều loại whitespace.
- Ký tự ASCII.
- Chữ có dấu.
- Emoji.
- Ký tự kết hợp dấu.
- Ký tự RTL.
- Ký tự điều khiển nếu được phép kiểm tra.
- Chuỗi dài và chuỗi gần giới hạn.

Nếu giới hạn được tính theo byte, code point hoặc grapheme cluster, generator phải tạo dữ liệu để phân biệt các cách đếm đó.

## 4. Kiểm soát phân bố và tính đại diện của generator

Generator có thể sinh đúng miền nhưng vẫn thiên lệch. Nếu 99% input là list dài vừa phải, test có thể hiếm khi kiểm tra empty hoặc singleton.

### 4.1. Phân bố có trọng số

Chia generator thành nhóm và chọn nhóm theo trọng số:

~~~text
collectionGenerator:
    choose weighted:
        15% empty
        20% singleton
        35% small collection
        20% medium collection
        10% large collection
~~~

Các tỷ lệ trên chỉ minh họa. Tỷ lệ thực tế nên dựa trên risk, miền sản phẩm và giới hạn thời gian chạy.

### 4.2. Coverage classification của input

Ngoài số lần chạy, framework hoặc test harness có thể ghi nhận input thuộc nhóm nào:

- Empty.
- Singleton.
- Contains duplicates.
- All elements equal.
- Contains null.
- Contains boundary value.
- Already sorted.
- Reverse sorted.
- Contains unknown enum.
- Maximum size.

Nhờ vậy, nhóm biết generator thực sự tạo ra các nhóm cần kiểm tra hay chưa.

### 4.3. Tránh generator tạo quá nhiều invalid input ngoài mục tiêu

Nếu property đang kiểm tra sort trên list số nguyên hợp lệ, generator không nên liên tục tạo null hoặc object hỏng. Ngược lại, nếu mục tiêu là kiểm tra parser, invalid input có thể là trọng tâm.

Mỗi property cần một miền input rõ. Nếu cần kiểm tra nhiều miền, tạo generator và property riêng để kết quả dễ diễn giải.

### 4.4. Dùng assumption có giới hạn

Một số framework hỗ trợ assumption hoặc filter để bỏ qua input không thỏa điều kiện. Dùng quá nhiều assumption có thể làm framework phải sinh rất nhiều input mới và cuối cùng không đạt số mẫu yêu cầu.

Ưu tiên generator xây dữ liệu thỏa ràng buộc ngay từ đầu. Dùng assumption cho điều kiện khó biểu diễn trực tiếp và theo dõi tỷ lệ input bị loại.

## 5. Viết property có thể kiểm chứng

Property là mệnh đề đúng với mọi input thuộc miền được định nghĩa. Property cần có oracle đủ mạnh để phát hiện lỗi, không chỉ lặp lại logic implementation.

### 5.1. Các dạng property phổ biến

- Invariant: một điều kiện luôn đúng.
- Preservation: thuộc tính hoặc dữ liệu được bảo toàn.
- Idempotence: áp dụng nhiều lần tương đương một lần.
- Round-trip: chuyển đi rồi chuyển về giữ được thông tin theo contract.
- Monotonicity: thay đổi input theo một hướng không làm kết quả thay đổi ngược chiều.
- Ordering: output thỏa quy tắc thứ tự.
- Uniqueness: khóa hoặc phần tử không trùng.
- Conservation: tổng hoặc số lượng được bảo toàn.
- Metamorphic relation: kết quả giữa các input liên quan có quan hệ xác định.

### 5.2. Property không nên chỉ gọi lại implementation

Ví dụ không có giá trị:

~~~text
property:
    assert transform(input) == transform(input)
~~~

Mệnh đề này gần như luôn đúng và không kiểm tra hành vi.

Một oracle tốt có thể dựa trên:

- Invariant độc lập.
- Implementation tham chiếu đơn giản.
- Mô hình toán học.
- Contract đã phê duyệt.
- Kết quả của một phép biến đổi độc lập.
- Quan hệ giữa input và output.

### 5.3. Tránh property quá yếu

Với hàm sort, chỉ kiểm tra output có cùng số lượng phần tử với input là chưa đủ. Một hàm có thể trả về cùng một phần tử nhiều lần và vẫn giữ length.

Cần kết hợp nhiều property:

- Output không giảm theo comparator.
- Output là permutation của input.
- Số lượng phần tử được bảo toàn.
- Tần suất mỗi giá trị được bảo toàn.
- Nếu sort stable được cam kết, thứ tự tương đối của phần tử có cùng key được giữ.

### 5.4. Property có điều kiện

Một số property chỉ đúng khi input thỏa tiền đề.

Ví dụ, reverse(reverse(xs)) = xs đúng với list có thứ tự và reverse được định nghĩa là phép đảo thứ tự. Với set không có thứ tự, property này không có ý nghĩa.

Ghi rõ precondition trong property hoặc dùng generator đúng loại collection. Không áp một property cho kiểu dữ liệu không có semantics tương ứng.

## 6. Property cho collection: list, array, set và map

Mỗi loại collection có semantics khác nhau. Property phải phản ánh đúng kiểu dữ liệu.

### 6.1. List và array

List thường có thứ tự và có thể chứa phần tử trùng.

Các property có thể kiểm tra:

- Length không âm.
- Index hợp lệ trả phần tử tương ứng.
- Slice không vượt giới hạn.
- Concatenate giữ thứ tự hai list.
- Reverse hai lần trả lại list ban đầu.
- Map giữ số lượng phần tử nếu không filter.
- Filter chỉ giữ phần tử thỏa predicate.
- Sort giữ multiset phần tử.

Ví dụ với concatenate:

~~~text
concat(xs, ys):
    length(concat(xs, ys)) = length(xs) + length(ys)
    prefix(concat(xs, ys), length(xs)) = xs
    suffix(concat(xs, ys), length(ys)) = ys
~~~

### 6.2. Set

Set thường không giữ duplicate và không cam kết thứ tự, trừ khi kiểu cụ thể có ordering.

Property:

- Thêm một phần tử đã tồn tại không tăng cardinality.
- Union có tính giao hoán: A ∪ B = B ∪ A.
- Union có tính kết hợp: (A ∪ B) ∪ C = A ∪ (B ∪ C).
- Giao của A với B là tập con của cả A và B.
- Difference A-B không chứa phần tử thuộc B.
- Chuyển list sang set loại duplicate theo equality semantics.

Không so sánh thứ tự khi collection không cam kết thứ tự.

### 6.3. Map hoặc dictionary

Map liên kết key với value. Property cần xét semantics khi key trùng:

- Insert key mới tăng số entry.
- Update key đã có thay value theo contract.
- Lookup key vừa ghi trả value tương ứng.
- Xóa key làm lookup không còn tìm thấy.
- Keys trong map là unique theo equality semantics.
- Serialize/deserialize giữ mapping.
- Thứ tự iteration chỉ được kiểm tra nếu map cam kết ordering.

Generator cho map cần tạo cả key unique và input pair có key trùng nếu mục tiêu là kiểm tra chính sách overwrite hoặc reject.

### 6.4. Queue và deque

Queue có thứ tự xử lý theo chính sách, thường FIFO. Property có thể kiểm tra:

- Push rồi pop trả phần tử theo thứ tự.
- Số phần tử tăng/giảm đúng.
- Queue rỗng trả trạng thái empty theo contract.
- Capacity được giữ nếu bounded queue.
- Deque hỗ trợ hai đầu theo semantics đã định.

Nếu queue có concurrency hoặc delivery semantics, cần bổ sung property về thứ tự, duplicate và acknowledgement.

## 7. Property cho phép biến đổi collection

Phép biến đổi nhận collection và tạo collection hoặc kết quả khác. Nên kiểm tra cả nội dung, thứ tự, số lượng và side effect.

### 7.1. Map

Với phép map một-một, nếu hàm f trả đúng một output cho mỗi input:

- Output length bằng input length.
- Phần tử thứ i của output bằng f(input[i]).
- Thứ tự phần tử được giữ.
- Input không bị thay đổi nếu API cam kết pure transformation.

Không áp property giữ length nếu map có thể bỏ phần tử hoặc trả collection lồng nhau theo contract khác.

### 7.2. Filter

Với filter theo predicate p:

- Mọi phần tử output đều thỏa p.
- Mọi phần tử input thỏa điều kiện được giữ lại theo multiplicity.
- Thứ tự tương đối được giữ nếu filter stable.
- Output không dài hơn input.
- Filter với predicate luôn true trả lại nội dung input.
- Filter với predicate luôn false trả collection rỗng.

Cần kiểm tra duplicate: nếu input có một giá trị xuất hiện ba lần và predicate true, list output thường cũng giữ ba lần.

### 7.3. Sort

Với sort theo comparator:

- Output được sắp theo comparator.
- Output là permutation của input.
- Multiplicity được giữ.
- Sort lần hai không đổi kết quả nếu comparator deterministic và total theo contract.
- Stable ordering được giữ nếu API cam kết stability.

Một comparator không nhất quán có thể khiến sort không có kết quả xác định. Generator comparator hoặc dữ liệu nên bảo đảm quan hệ ordering cần thiết, hoặc có test riêng kiểm tra xử lý comparator invalid.

### 7.4. Deduplicate

Với phép loại trùng:

- Output không có duplicate theo equality đã định.
- Mỗi giá trị đại diện trong output có nguồn từ input.
- Tập giá trị output bằng tập giá trị input nếu hàm chỉ loại duplicate.
- Cardinality output không lớn hơn input.
- Áp dụng lần nữa không đổi output nếu phép biến đổi idempotent.
- Thứ tự giữ phần tử đầu tiên hoặc cuối cùng nếu contract cam kết.

Property về thứ tự cần được viết riêng, không suy ra từ tính duy nhất.

### 7.5. Group by

Với phép nhóm theo key:

- Mọi input item xuất hiện trong đúng một group nếu grouping không lọc.
- Key của group khớp với key function của các phần tử.
- Tổng số phần tử trong các group bằng input length.
- Không có phần tử bị mất hoặc nhân đôi.
- Thứ tự trong group được giữ nếu contract yêu cầu.

Nếu key function trả null hoặc key có kiểu phức tạp, cần xác định null grouping và equality của key.

### 7.6. Flatten

Với phép làm phẳng list lồng nhau:

- Thứ tự phần tử được giữ theo traversal order.
- Tổng số phần tử output bằng tổng số phần tử ở các list con.
- Không làm thay đổi giá trị phần tử.
- Flatten một list đã phẳng không đổi nội dung nếu semantics định nghĩa như vậy.

Nếu hỗ trợ độ sâu giới hạn, generator cần tạo cấu trúc ở các mức ngay dưới, tại và trên giới hạn.

### 7.7. Reduce hoặc aggregate

Với phép aggregate, property phụ thuộc phép toán:

- Tổng số lượng phần tử được xử lý.
- Tổng số tiền hoặc điểm theo quy tắc rounding.
- Kết quả trên collection rỗng theo identity hoặc lỗi được quy định.
- Tính kết hợp chỉ áp dụng nếu phép toán có tính associative theo miền và precision.
- Thứ tự có thể ảnh hưởng với phép toán không giao hoán.

Không giả định cộng số thực có tính kết hợp chính xác do sai số floating point. Với tiền tệ, dùng decimal hoặc minor units theo contract.

## 8. Property cho phép chuyển đổi dữ liệu

Transformation có thể chuyển một biểu diễn sang biểu diễn khác: object sang JSON, dữ liệu API sang domain model, CSV sang record hoặc schema cũ sang schema mới.

### 8.1. Round-trip property

Với encode và decode:

~~~text
decode(encode(x)) = x
~~~

Property này đúng khi encoding giữ đầy đủ thông tin và equality được định nghĩa phù hợp.

Nếu serializer bỏ field mặc định, chuẩn hóa timezone hoặc không giữ thứ tự key, so sánh object nguyên bản có thể quá chặt. Có thể so sánh phần semantics được contract bảo đảm.

### 8.2. Canonicalization

Một hàm canonicalize có thể có property idempotent:

~~~text
canonicalize(canonicalize(x)) = canonicalize(x)
~~~

Ví dụ:

- Chuẩn hóa khoảng trắng.
- Chuẩn hóa định dạng mã.
- Sắp xếp key trong representation canonical.
- Chuẩn hóa Unicode theo form đã chọn.

Cần xác định canonical form chính xác. Không xóa hoặc đổi ký tự có ý nghĩa chỉ để làm property dễ đạt.

### 8.3. Schema migration

Với migration từ schema V1 sang V2, property có thể gồm:

- Các field được bảo toàn giữ nguyên semantics.
- Giá trị được chuyển đổi theo mapping đã định.
- Default chỉ được áp dụng khi field thiếu theo đúng chính sách.
- Dữ liệu invalid được reject hoặc quarantine.
- Migration chạy lại không nhân đôi dữ liệu nếu được thiết kế idempotent.
- Tổng số bản ghi được bảo toàn nếu migration không lọc hoặc gộp.

Nếu migration có chủ đích loại bỏ hoặc gộp dữ liệu, property phải mô tả đúng phép biến đổi thay vì yêu cầu count luôn bằng nhau.

### 8.4. Chuyển đổi ngày giờ

Property cần xem xét:

- Instant sau encode/decode được bảo toàn.
- Offset hoặc timezone được giữ nếu contract yêu cầu.
- Date-only không bị đổi ngày do timezone.
- Precision bị mất phải nằm trong giới hạn cho phép.
- DST ambiguous hoặc nonexistent local time được xử lý theo chính sách.

Không so sánh local date-time và instant như cùng một kiểu dữ liệu.

### 8.5. Chuyển đổi tiền tệ và số thập phân

Property có thể kiểm tra:

- Giá trị không bị overflow.
- Precision và scale được giữ hoặc làm tròn theo policy.
- Currency code được bảo toàn.
- Tổng ledger khớp sau chuyển đổi.
- Không chuyển nhầm đơn vị major/minor.
- Round-trip không tạo chênh lệch ngoài sai số được cho phép.

Không dùng phép so sánh gần đúng tùy tiện. Sai số cho phép phải xuất phát từ hợp đồng tính toán.

## 9. Xây generator cho cấu trúc phức tạp

Collection thực tế thường chứa object lồng nhau, quan hệ cha-con hoặc dữ liệu có invariant xuyên phần tử. Generator cần tạo cả cấu trúc và quan hệ.

### 9.1. Generator cho object lồng nhau

Một generator có thể xây từ các generator con:

~~~text
enrollmentGenerator:
    learner = learnerGenerator()
    course = courseGenerator()
    status = statusGenerator()
    createdAt = instantGenerator()
    return Enrollment(learner, course, status, createdAt)
~~~

Nếu có ràng buộc như status = completed yêu cầu completedAt, generator phải tạo các field theo status hoặc dùng builder đảm bảo tính nhất quán.

### 9.2. Generator cho cây

Với tree:

- Có node gốc hoặc cây rỗng nếu contract cho phép.
- Node con thuộc đúng parent.
- Không có cycle nếu cấu trúc là tree.
- Mỗi node không có quá số con tối đa.
- Depth nằm trong giới hạn.
- ID unique nếu yêu cầu.

Generator đệ quy cần giới hạn depth và kích thước để tránh stack overflow hoặc input quá lớn. Shrinker cần có khả năng bỏ subtree mà vẫn giữ tree hợp lệ.

### 9.3. Generator cho graph

Với graph:

- Node và edge được định nghĩa.
- Edge chỉ trỏ tới node tồn tại.
- Self-loop có được phép không?
- Duplicate edge có được phép không?
- Graph có directed hay undirected?
- Có yêu cầu connected hoặc acyclic không?

Không sinh graph bất kỳ nếu property giả định graph connected hoặc DAG. Tạo generator theo từng loại graph để miền test rõ ràng.

### 9.4. Generator cho dữ liệu có quan hệ

Ví dụ collection đơn hàng:

- Mỗi line item tham chiếu product tồn tại.
- Quantity dương.
- Unit price theo currency.
- Total được tính từ line items theo rounding policy.
- Order status quyết định payment status hợp lệ.

Có thể tạo product catalog trước, rồi sinh order tham chiếu catalog. Cách này tránh sinh ID không có record tương ứng.

## 10. Shrinking và phản ví dụ tối giản

Khi property thất bại, framework thường cố tìm input nhỏ hơn nhưng vẫn làm property thất bại. Quá trình đó gọi là shrinking.

### 10.1. Vì sao cần shrinking?

Một input 200 phần tử có thể khó đọc. Nếu shrink thành 2 phần tử, lỗi có thể hiện rõ:

~~~text
Input: [A, B]
Expected order: [A, B]
Actual order:   [B, A]
~~~

Một object lớn có thể được rút còn field gây ra sai lệch. Phản ví dụ nhỏ giúp:

- Hiểu nguyên nhân.
- Xác định điều kiện kích hoạt.
- Tạo regression test.
- Trao đổi với developer.
- Tránh phụ thuộc vào dữ liệu ngẫu nhiên lớn.

### 10.2. Shrinking theo cấu trúc

Với list:

- Giảm số phần tử.
- Bỏ từng đoạn.
- Rút giá trị về 0 hoặc giá trị đơn giản.
- Giảm độ dài chuỗi.
- Loại các trường optional.

Với tree:

- Bỏ subtree.
- Giảm số node.
- Giảm depth.
- Rút giá trị node.

Với object:

- Loại field không cần thiết.
- Thay value bằng default.
- Giảm kích thước nested collection.
- Giữ lại quan hệ bắt buộc.

### 10.3. Shrink phải giữ điều kiện cần thiết

Nếu input ban đầu là graph connected, shrink bỏ edge có thể làm graph mất connected. Nếu property chỉ áp dụng cho tree, shrink phải tiếp tục tạo tree hợp lệ.

Có thể:

- Dùng custom shrinker bảo toàn invariant.
- Sinh dữ liệu từ cấu trúc mà shrinker hiểu.
- Chỉ shrink các trường không làm mất precondition.
- Ghi rõ nếu phản ví dụ tối giản không còn thuộc miền hợp lệ.

### 10.4. Phản ví dụ sau shrink

Lưu cả input ban đầu và input tối giản. Đôi khi shrinker tìm một input thất bại khác với cùng property nhưng không còn thể hiện đúng nguyên nhân ban đầu. Giữ seed và trace để replay quá trình.

## 11. Thiết kế property cho các trường hợp biên của collection

Generator cần chủ động tạo các dạng cấu trúc thường gây lỗi.

### 11.1. Collection rỗng

Kiểm tra:

- Hàm có trả kết quả hợp lệ không?
- Có lỗi khi lấy phần tử đầu/cuối không?
- Aggregate có identity value hay trả lỗi?
- Filter/map/sort có giữ collection rỗng không?
- Serializer có encode collection rỗng thành đúng representation không?

Không giả định null tương đương collection rỗng. Đây thường là hai lớp dữ liệu khác nhau.

### 11.2. Singleton

Một phần tử giúp kiểm tra:

- Index 0.
- Reverse không đổi nội dung.
- Sort không đổi phần tử.
- Deduplicate giữ đúng một phần tử.
- Reduce trả phần tử hoặc identity theo contract.

### 11.3. Tất cả phần tử giống nhau

Dạng này quan trọng với deduplicate, count, grouping và sort stability.

Property có thể kiểm tra:

- Deduplicate tạo đúng một đại diện nếu equality coi chúng bằng nhau.
- Count bằng số phần tử ban đầu.
- Group by tạo một group nếu key giống nhau.
- Sort không làm mất multiplicity.

### 11.4. Tất cả phần tử khác nhau

Kiểm tra:

- Deduplicate không loại nhầm.
- Map giữ số lượng.
- Sort giữ tất cả phần tử.
- Set cardinality bằng list length khi equality không có collision.

### 11.5. Phần tử null hoặc missing

Nếu kiểu dữ liệu cho phép null, cần xác định:

- Null được giữ, loại bỏ hay từ chối?
- Sort null ở đầu hay cuối?
- Group null vào một nhóm hay báo lỗi?
- Map có bỏ qua null không?
- Serializer biểu diễn null và absent khác nhau thế nào?

Nếu kiểu không cho phép null, generator valid không nên tạo null; generator invalid nên kiểm tra validation riêng.

### 11.6. Kích thước sát giới hạn

Với collection tối đa N phần tử:

- N-1.
- N.
- N+1.
- Kích thước 0.
- Kích thước 1.
- Kích thước lớn theo giới hạn tài nguyên.

Property cần kiểm tra cả kết quả lẫn cách xử lý vượt giới hạn: reject, truncate, paginate hoặc stream theo contract.

## 12. Metamorphic properties cho collection và transformation

Metamorphic relation kiểm tra mối quan hệ giữa nhiều lần gọi khi không cần biết output cụ thể của mọi input.

### 12.1. Reverse hai lần

Với list có thứ tự:

~~~text
reverse(reverse(xs)) = xs
~~~

Property kiểm tra thứ tự và multiplicity được khôi phục.

### 12.2. Sort hai lần

Với comparator deterministic và cùng cấu hình:

~~~text
sort(sort(xs)) = sort(xs)
~~~

Property kiểm tra tính idempotent của sort. Cần dùng equality phù hợp; nếu sort không stable và comparator coi nhiều phần tử tương đương, thứ tự giữa các phần tử đó có thể không được cam kết.

### 12.3. Filter liên tiếp

Với predicate p:

~~~text
filter(p, filter(p, xs)) = filter(p, xs)
~~~

Property đúng nếu filter thuần và predicate không phụ thuộc trạng thái bên ngoài.

Với hai predicate p và q, kết quả lọc liên tiếp tương đương lọc bằng điều kiện AND nếu semantics của predicate và evaluation không có side effect.

### 12.4. Map identity

~~~text
map(identity, xs) = xs
~~~

Chỉ đúng khi map giữ thứ tự, multiplicity và không có chuyển đổi phụ.

### 12.5. Map composition

Với hàm f và g thuần:

~~~text
map(g, map(f, xs)) = map(g after f, xs)
~~~

Property có thể kiểm tra composition. Cần đảm bảo hai cách thực hiện dùng cùng semantics về lỗi, null và side effect.

### 12.6. Partition và recombine

Nếu partition(p, xs) trả hai collection giữ các phần tử thỏa và không thỏa p:

- Mỗi input element xuất hiện đúng một lần trong hai output theo multiplicity.
- Hai nhóm không giao nhau theo predicate.
- Concatenate hai nhóm có thể không giữ thứ tự toàn cục; nếu cần giữ thứ tự, contract phải xác định cách recombine.

### 12.7. Chọn metamorphic relation đúng

Không áp property như tính giao hoán cho mọi phép aggregate. Ví dụ, phép nối chuỗi không giao hoán; phép trừ không kết hợp; floating-point addition có sai số theo thứ tự. Relation phải dựa trên toán học và semantics thực tế của implementation.

## 13. Property cho tính bảo toàn dữ liệu

Nhiều transformation cần bảo đảm không làm mất, thêm hoặc sửa dữ liệu ngoài ý muốn.

### 13.1. Multiset preservation

Với sort hoặc permutation, output phải giữ tần suất từng phần tử như input. So sánh set là chưa đủ vì set bỏ qua duplicate.

Ví dụ input [A, A, B] và output [A, B, B] có cùng set {A, B} nhưng multiplicity khác. Property cần dùng multiset/count map hoặc cách so sánh tương đương.

### 13.2. Count conservation

Với groupBy không lọc:

~~~text
sum(length(group) for group in groupBy(key, xs)) = length(xs)
~~~

Với map một-một:

~~~text
length(map(f, xs)) = length(xs)
~~~

Với filter:

~~~text
length(filter(p, xs)) <= length(xs)
~~~

Cần xác định rõ phép biến đổi có thể loại hoặc nhân bản phần tử không.

### 13.3. Key preservation

Khi chuyển đổi record:

- ID phải được bảo toàn.
- Tenant hoặc owner không bị thay đổi.
- Foreign key vẫn trỏ tới record hợp lệ.
- Field không thuộc phạm vi chuyển đổi không bị mất.
- Field derived được tính lại đúng theo rule.

Một property chỉ so sánh tổng số record không phát hiện được việc gắn nhầm owner hoặc tráo ID.

### 13.4. Invariant nghiệp vụ

Ví dụ collection enrollment:

- Không có hai enrollment active cùng learnerId và courseId.
- Enrollment completed có completedAt.
- Cancelled enrollment không chiếm capacity nếu rule quy định.
- Tổng active enrollment không vượt capacity.
- Mỗi enrollment thuộc một learner và course tồn tại.

Generator valid cần tạo dữ liệu thỏa invariant ban đầu. Transformation cần giữ invariant nếu contract yêu cầu.

## 14. Property cho phép chuẩn hóa và làm sạch dữ liệu

Các phép normalize thường cần property idempotent, preservation và consistency.

### 14.1. Chuẩn hóa chuỗi

Property có thể gồm:

- Kết quả không có whitespace đầu/cuối nếu rule yêu cầu.
- Chuẩn hóa hai lần không đổi kết quả.
- Không làm mất ký tự được phép.
- Các dạng Unicode tương đương được xử lý theo normalization form đã chọn.
- Chuỗi rỗng và chuỗi chỉ có whitespace được xử lý theo contract.

Không dùng property output luôn lowercase nếu hệ thống chỉ chuẩn hóa một số field hoặc cần giữ case gốc để hiển thị.

### 14.2. Chuẩn hóa mã định danh

Ví dụ mã khóa học có thể bỏ dấu gạch ngang và chuyển chữ thường. Property cần làm rõ:

- Những ký tự nào được phép?
- Khoảng trắng có được trim không?
- Unicode có được normalize không?
- Hai mã khác nhau có thể trở thành cùng canonical key không?
- Có phát hiện collision không?

Generator nên tạo cặp input khác nhau nhưng có thể canonicalize về cùng key để kiểm tra collision và uniqueness.

### 14.3. Chuẩn hóa object

Một hàm normalize object có thể:

- Sắp xếp key.
- Loại field default.
- Chuyển kiểu số.
- Chuẩn hóa timestamp.
- Gộp field alias.

Property cần kiểm tra những field nào được giữ, field nào được biến đổi và field nào bị loại theo schema. Không chỉ so sánh object cuối cùng với snapshot nếu snapshot không giải thích được semantics.

## 15. Property cho serialization và deserialization

Serialization thường được kiểm tra bằng round-trip, schema validity và preservation.

### 15.1. Round-trip object

~~~text
decode(encode(x)) ≈ x
~~~

Dấu tương đương biểu thị semantics theo contract, không nhất thiết bằng tuyệt đối. Ví dụ, map key order có thể thay đổi nhưng mapping vẫn tương đương.

### 15.2. Canonical serialization

Nếu hệ thống cần chữ ký hoặc hash trên serialized representation, canonicalization quan trọng:

- Thứ tự field hoặc key.
- Encoding UTF-8.
- Number formatting.
- Null và absent.
- Escape sequence.
- Whitespace.
- Unicode normalization.

Property có thể kiểm tra cùng object cho cùng canonical bytes. Nếu thứ tự map không được cam kết nhưng canonical serializer cần deterministic output, generator phải tạo map với insertion order khác nhau để xác minh canonicalization.

### 15.3. Unknown fields và versioning

Với schema evolution:

- Reader mới xử lý field cũ.
- Reader cũ xử lý unknown field theo contract.
- Default được áp dụng đúng khi field absent.
- Null không bị nhầm với absent.
- Enum value không biết được reject, preserve hoặc map fallback theo chính sách.

Generator có thể tạo payload với field thêm, thiếu hoặc enum lạ. Tách property cho valid schema và compatibility behavior.

## 16. Property cho phép chuyển đổi có lỗi

Transformation không phải lúc nào cũng thành công. Cần kiểm tra lỗi và side effect.

### 16.1. Atomicity

Nếu chuyển đổi thất bại giữa chừng, trạng thái đầu ra không được để lại một phần nếu contract yêu cầu atomicity.

Ví dụ import 100 record:

- Nếu chế độ all-or-nothing, lỗi một record phải rollback toàn bộ batch.
- Nếu chế độ partial success, mỗi record có kết quả riêng và report phải phản ánh số thành công/thất bại.

Property cần phản ánh đúng mode.

### 16.2. Error mapping

Với invalid input:

- Lỗi có mã hoặc cấu trúc theo contract.
- Không để lộ stack trace hoặc secret.
- Không ghi dữ liệu một phần ngoài chính sách.
- Input lỗi được xác định đủ để sửa.
- Lỗi một phần tử không làm hỏng phần tử khác nếu xử lý độc lập được cam kết.

### 16.3. Batch transformation

Với batch:

- Tổng số input bằng số thành công cộng số thất bại nếu không có loại bỏ khác.
- Mỗi input có kết quả tương ứng.
- Không có duplicate output ngoài policy.
- Thứ tự output được giữ nếu contract yêu cầu.
- Retry batch không lặp side effect.
- Một record lỗi không chặn toàn batch nếu policy cho phép tiếp tục.

## 17. Property cho phép chuyển đổi theo thứ tự và tính ổn định

Một số phép biến đổi phụ thuộc thứ tự input. Cần xác định khi nào thứ tự là dữ liệu và khi nào nó chỉ là cách trình bày.

### 17.1. Stable transformation

Nếu API cam kết giữ thứ tự:

- Map giữ thứ tự input.
- Filter giữ thứ tự tương đối của phần tử được giữ.
- Stable sort giữ thứ tự tương đối của các phần tử bằng nhau theo comparator.
- Grouping giữ thứ tự phần tử trong từng group nếu contract quy định.

Generator nên tạo nhiều phần tử có cùng key nhưng có ID riêng để phát hiện đảo thứ tự.

### 17.2. Unordered transformation

Nếu output là set hoặc map không có ordering guarantee:

- So sánh theo membership hoặc key-value mapping.
- Không sort output trong test nếu việc sort có thể che lỗi duplicate hoặc multiplicity.
- Dùng multiset nếu duplicate vẫn có ý nghĩa.
- Kiểm tra order riêng chỉ khi contract cam kết.

### 17.3. Determinism

Với transformation deterministic, cùng input và cùng cấu hình phải cho cùng output semantics.

Nếu output có timestamp, random ID hoặc metadata biến đổi, cần tách các field không deterministic và kiểm tra phần còn lại. Không bỏ qua toàn bộ output chỉ vì có một field thay đổi.

## 18. Pseudocode xây generator và property

Ví dụ sau minh họa cách tổ chức test theo phong cách tổng quát; cú pháp thực tế tùy framework.

### 18.1. Generator list số nguyên có duplicate

~~~text
integerListGenerator:
    choose length from 0..100
    choose values from -1000..1000
    sometimes:
        choose a small pool of 1..4 values
        build list by sampling repeatedly from that pool
    return list
~~~

Generator tạo cả list unique và list có duplicate. Có thể tách thành hai generator để kiểm soát tỷ lệ rõ hơn.

### 18.2. Property cho sort

~~~text
property sort_preserves_elements(xs):
    result = sort(xs)

    assert is_sorted(result)
    assert multiset(result) == multiset(xs)
    assert sort(result) == result
~~~

is_sorted và multiset nên là oracle độc lập, không gọi lại cùng implementation sort. Nếu comparator có tie, property stability cần thêm ID phụ để xác minh thứ tự tương đối.

### 18.3. Property cho filter

~~~text
property filter_keeps_exactly_matching_items(xs, predicate):
    result = filter(predicate, xs)

    assert every(item in result, predicate(item))
    assert multiset(result) ==
           multiset(items in xs where predicate(item))
~~~

Nếu filter cam kết stable, thêm assertion về thứ tự tương đối.

### 18.4. Property cho round-trip

~~~text
property serialization_round_trip(value):
    encoded = encode(value)
    decoded = decode(encoded)

    assert semantically_equal(decoded, value)
~~~

Generator phải chỉ tạo value thuộc schema được hỗ trợ. Một property riêng có thể sinh payload invalid để kiểm tra error handling.

### 18.5. Property cho normalize

~~~text
property normalization_is_idempotent(value):
    once = normalize(value)
    twice = normalize(once)

    assert twice == once
~~~

Nếu normalize có field timestamp hoặc metadata được tạo mới mỗi lần, cần định nghĩa rõ chúng có thuộc semantics hay phải được loại khỏi phép so sánh.

## 19. Tổ chức property thành nhóm có thể truy vết

Mỗi property nên có ID và liên kết tới requirement hoặc invariant nguồn. Không nên chỉ đặt tên chung như property_1.

### 19.1. Property register

| Trường | Ví dụ |
|---|---|
| Property ID | PROP-SORT-ORDER-01 |
| Requirement ID | REQ-COLLECTION-SORT-01 |
| Đối tượng | List of Enrollment |
| Generator | enrollmentListGenerator |
| Precondition | Mọi item có sort key hợp lệ |
| Property | Output không giảm theo comparator |
| Oracle | Independent ordering predicate |
| Shrinker | List shrinker bảo toàn item schema |
| Coverage | Empty, singleton, duplicate key, large |
| Evidence | Seed, input, output, run ID |
| Regression | Test case tạo từ phản ví dụ |

### 19.2. Một requirement có nhiều property

Ví dụ requirement “lọc danh sách enrollment theo trạng thái” có thể tạo:

- Property mọi output đều có status được chọn.
- Property mọi input thỏa điều kiện đều được giữ.
- Property không làm thay đổi thứ tự tương đối nếu stable.
- Property lọc với predicate false trả list rỗng.
- Property lọc với predicate true giữ toàn bộ list.
- Property lọc hai lần với cùng predicate tương đương một lần.

Không cần tạo một property cho mỗi giá trị thông thường nếu chúng không tạo khác biệt về hành vi.

### 19.3. Một property có thể bao phủ nhiều item

Property sort có thể kiểm tra nhiều lớp kích thước, duplicate và thứ tự đầu vào. Tuy nhiên, report cần lưu classification của input để biết nhóm nào đã được sinh. Một property chạy 1.000 lần nhưng chỉ sinh list nhỏ unique chưa chứng minh đã bao phủ duplicate hoặc large list.

## 20. Đo coverage của generator và property

Số lần chạy chỉ là số mẫu được thử, không phải coverage đầy đủ. Cần theo dõi generator đã tạo những nhóm input nào và property nào đã được kiểm tra.

### 20.1. Generator coverage

Có thể đo tỷ lệ input thuộc các nhóm:

- Empty.
- Singleton.
- Contains duplicate.
- All equal.
- Already sorted.
- Reverse sorted.
- Contains boundary.
- Contains null.
- Maximum size.
- Deep nesting.
- Invalid schema.

Framework có thể hỗ trợ label/classify/cover. Nếu không, có thể ghi classification trong test harness.

### 20.2. Property execution

Ghi nhận:

- Số lần property được chạy.
- Số input hợp lệ được tạo.
- Số input bị loại bởi assumption.
- Seed.
- Thời gian chạy.
- Số lần shrink.
- Property thất bại.
- Input tối giản.
- Mức độ bao phủ các nhóm dữ liệu.

Không tăng số lần chạy vô hạn để bù generator kém. Hãy cải thiện phân bố hoặc thêm generator chuyên biệt.

### 20.3. Phân biệt generator coverage và code coverage

Generator coverage nói về miền input đã được sinh. Code coverage nói về cấu trúc code được thực thi. Property coverage nói về các thuộc tính đã được xác minh.

Ba số liệu bổ sung cho nhau nhưng không thay thế nhau.

Ví dụ, generator có thể sinh empty list nhưng implementation trả lỗi và property phát hiện lỗi. Input class đã được thực thi; property đã được kiểm tra nhưng không đạt. Báo cáo nên phân biệt execution với passing.

## 21. Quản lý seed, replay và regression

Một lỗi PBT phải có thể tái hiện càng nhiều càng tốt.

### 21.1. Lưu thông tin khi Fail

- Property ID.
- Test run ID.
- Seed.
- Framework và version.
- Generator version.
- Input ban đầu.
- Input sau shrink.
- Cấu hình kích thước.
- Environment.
- Expected property.
- Actual result.
- Stack trace và log.

### 21.2. Replay cùng seed

Cùng seed chỉ đảm bảo cùng chuỗi nếu thuật toán, version và thứ tự lời gọi không đổi. Khi framework hoặc generator được cập nhật, cùng seed có thể tạo input khác.

Do đó, lưu cả seed và phản ví dụ đã shrink. Có thể replay trực tiếp phản ví dụ để tránh phụ thuộc generator.

### 21.3. Chuyển phản ví dụ thành regression

Khi tìm thấy lỗi:

1. Xác nhận phản ví dụ thuộc miền hợp lệ hoặc miền invalid đang kiểm tra.
2. Xác định property và invariant bị vi phạm.
3. Lưu input tối giản.
4. Tạo example-based regression test nếu phù hợp.
5. Giữ property tổng quát để tiếp tục khám phá.
6. Liên kết regression test với defect và requirement.
7. Xác minh lỗi không còn tái hiện sau sửa.

Không xóa seed gây lỗi sau khi đã tạo regression. Nó vẫn có thể hữu ích khi kiểm tra generator hoặc thay đổi implementation.

## 22. Kết hợp PBT với kỹ thuật thiết kế test khác

PBT mở rộng input nhưng vẫn cần kỹ thuật khác để xác định miền và tiêu chí.

### 22.1. Equivalence partitioning

Dùng equivalence partition để định nghĩa nhóm input. Generator chọn giá trị trong từng lớp và ghi classification.

Ví dụ amount:

- Hợp lệ.
- Âm.
- Vượt max.
- Sai kiểu.
- Null.
- Scale vượt giới hạn.

Có thể tạo generator riêng cho mỗi lớp để bảo đảm mỗi nhóm xuất hiện.

### 22.2. Boundary value analysis

Tạo generator tập trung quanh min, max, size limit hoặc expiry boundary. Đừng chỉ random trên toàn miền vì xác suất tạo đúng giá trị sát biên thường thấp.

### 22.3. Decision table

Sinh tổ hợp điều kiện theo rule trong decision table. Loại tổ hợp impossible theo constraint và kiểm tra từng action.

PBT có thể sinh nhiều payload cho một rule, nhưng không nên bỏ qua việc bảo đảm từng rule quan trọng đã được kích hoạt.

### 22.4. State transition

Sinh chuỗi event hợp lệ và không hợp lệ theo state model. Property có thể kiểm tra state invariant sau mỗi event, không chỉ ở trạng thái cuối.

### 22.5. Risk-based testing

Tăng trọng số hoặc tần suất cho input có rủi ro cao:

- Empty và maximum size.
- Duplicate key.
- Giá trị tiền tệ sát rounding boundary.
- Unicode.
- Data migration.
- Trạng thái terminal.
- Các tổ hợp quyền và tenant.
- Input có thể gây resource exhaustion.

Không nên chỉ dựa vào tần suất ngẫu nhiên để bao phủ rủi ro cao.

## 23. Kiểm soát side effect khi chạy property nhiều lần

Property có thể chạy hàng trăm hoặc hàng nghìn lần. Nếu mỗi lần tạo dữ liệu thật, gửi email hoặc gọi payment provider, chi phí và tác động có thể rất lớn.

### 23.1. Ưu tiên transformation thuần

Với unit-level PBT, ưu tiên hàm thuần:

- Input được truyền rõ.
- Output được trả về.
- Không đọc đồng hồ toàn cục.
- Không gọi network.
- Không ghi database thật.
- Không thay đổi trạng thái dùng chung.

Điều này giúp property deterministic và dễ shrink.

### 23.2. Khi cần kiểm tra side effect

Dùng fake repository, in-memory store, sandbox hoặc isolated test environment. Mỗi input cần cleanup và namespace riêng.

Có thể kiểm tra property:

- Mỗi input logic tạo tối đa một side effect.
- Invalid input không tạo side effect.
- Retry không nhân đôi tác động.
- Kết quả ghi có thể đọc lại.
- Lỗi giữa chừng giữ atomicity theo contract.

### 23.3. Không để test song song chia sẻ mutable state

Nếu framework chạy property song song, generator hoặc fixture không nên dùng một object mutable chung. Mỗi case cần dữ liệu độc lập hoặc cơ chế đồng bộ phù hợp.

Random generator dùng chung cũng có thể làm kết quả khó replay nếu thứ tự thread thay đổi. Dùng seed hoặc RNG scope riêng theo case nếu framework hỗ trợ.

## 24. Ví dụ tổng hợp: property cho collection enrollment

Giả sử hệ thống có danh sách enrollment. Hàm activeEnrollments lọc enrollment active; hàm groupByCourse nhóm theo courseId; hàm sortByCreatedAt sắp xếp theo thời điểm tạo.

### 24.1. Model dữ liệu

- Enrollment có id, learnerId, courseId, status, createdAt.
- ID duy nhất.
- status thuộc enum.
- Mỗi enrollment có learnerId và courseId hợp lệ.
- Có thể có nhiều enrollment lịch sử cho cùng learner/course, nhưng tối đa một bản active theo invariant.

### 24.2. Generator

Tạo generator valid cho enrollment:

- Chọn số lượng từ 0 đến giới hạn test.
- Sinh learner và course ID từ tập ID có kiểm soát.
- Sinh status theo phân bố có trọng số.
- Sinh createdAt trong khoảng thời gian xác định.
- Có chủ đích tạo các enrollment cùng course, cùng learner và duplicate sort key.
- Bảo đảm invariant active enrollment nếu property giả định dữ liệu hợp lệ.

Tạo generator invalid riêng để kiểm tra duplicate active enrollment, unknown status hoặc missing key.

### 24.3. Property cho activeEnrollments

- Mọi output có status = active.
- Mọi input active xuất hiện trong output đúng multiplicity.
- Không có input non-active trong output.
- Thứ tự tương đối được giữ nếu filter stable.
- Input không bị thay đổi.

### 24.4. Property cho groupByCourse

- Mỗi enrollment xuất hiện trong group có key bằng courseId.
- Tổng số item trong các group bằng input length.
- Không mất hoặc nhân đôi enrollment.
- Mỗi item chỉ nằm trong một group nếu mỗi enrollment có một courseId.
- Thứ tự trong group được giữ nếu contract cam kết.

### 24.5. Property cho sortByCreatedAt

- Output không giảm theo createdAt.
- Output là permutation của input.
- Sort lần hai không đổi kết quả.
- Nếu stable, các enrollment cùng createdAt giữ thứ tự ban đầu.

### 24.6. Property cho invariant nghiệp vụ

Với generator valid:

- Không có hai enrollment active cùng learnerId và courseId.
- Mọi status completed có completedAt nếu schema yêu cầu.
- Số lượng active theo course không vượt capacity nếu input model có capacity.

Với generator invalid, property validation cần xác minh dữ liệu vi phạm bị từ chối hoặc cách ly theo contract.

## 25. Ví dụ tổng hợp: property cho phép chuyển đổi JSON sang domain object

Giả sử API nhận JSON Enrollment và chuyển thành domain object.

### 25.1. Generator payload hợp lệ

Sinh payload với:

- ID đúng định dạng.
- learnerId và courseId tồn tại trong fixture.
- status thuộc enum được hỗ trợ.
- createdAt theo ISO-8601.
- Optional fields có thể có hoặc vắng mặt.
- Metadata chứa chuỗi Unicode và giá trị đặc biệt được phép.

### 25.2. Property

- Deserialize payload hợp lệ không lỗi.
- Serialize domain object rồi deserialize lại giữ semantics.
- ID, learnerId, courseId và status được bảo toàn.
- Timestamp giữ cùng instant.
- Field optional absent được áp dụng default theo schema.
- Field null được xử lý khác absent nếu contract phân biệt.
- Unknown field được bỏ qua hoặc từ chối theo chính sách.

### 25.3. Generator invalid

Tạo riêng:

- JSON malformed.
- Missing required field.
- Sai kiểu.
- Unknown enum.
- Timestamp không hợp lệ.
- Giá trị vượt giới hạn.
- Nested object sai schema.

Property kiểm tra parser trả lỗi có cấu trúc, không crash, không ghi dữ liệu và không để lộ thông tin nội bộ.

### 25.4. Shrinking

Nếu payload thất bại:

- Loại metadata không liên quan.
- Rút chuỗi.
- Bỏ field optional.
- Giảm số lượng nested item.
- Giữ field bắt buộc.
- Giữ nguyên giá trị gây lỗi.

Phản ví dụ tối giản có thể cho thấy parser sai ở một enum hoặc một dạng timestamp cụ thể.

## 26. Ví dụ tổng hợp: property cho phép chuyển đổi dữ liệu tiền tệ

Giả sử hệ thống chuyển amount từ API decimal sang minor unit để lưu ledger.

### 26.1. Miền dữ liệu

- Amount không âm.
- Currency được hỗ trợ.
- Precision theo currency.
- Giá trị không vượt giới hạn.
- Quy tắc rounding được xác định.

### 26.2. Property

- Chuyển đổi decimal sang minor unit không tạo giá trị ngoài giới hạn.
- Chuyển ngược về decimal cho giá trị tương đương theo precision currency.
- Cùng amount và currency tạo cùng minor unit nếu transformation deterministic.
- Giá trị vượt scale bị reject hoặc round theo policy.
- Tổng amount trước và sau chuyển đổi khớp theo quy tắc rounding.
- Currency không bị đổi hoặc bỏ qua.

### 26.3. Generator tập trung vào boundary

Sinh giá trị:

- 0.
- Một minor unit.
- Ngay dưới và trên rounding midpoint.
- Max amount.
- Max amount cộng một đơn vị precision.
- Số có scale hợp lệ.
- Số có scale vượt giới hạn.
- Currency có precision khác nhau.

Không random decimal trên miền rộng rồi hy vọng gặp đúng midpoint. Tạo generator chuyên biệt cho các điểm biên.

## 27. Tiêu chí đánh giá chất lượng property và generator

Trước khi đưa property vào suite, review:

### 27.1. Chất lượng property

- Có nguồn từ requirement hoặc invariant không?
- Có đúng với toàn bộ miền input không?
- Có precondition rõ không?
- Có oracle độc lập không?
- Có đủ mạnh để phát hiện sai lệch?
- Có tránh phụ thuộc implementation detail không?
- Có xử lý duplicate và ordering đúng semantics không?
- Có phân biệt valid và invalid input không?

### 27.2. Chất lượng generator

- Có tạo đúng miền dữ liệu không?
- Có tạo empty, singleton và size boundary không?
- Có tạo duplicate khi cần không?
- Có tạo các lớp tương đương không?
- Có phân bố hợp lý không?
- Có giới hạn kích thước và độ sâu không?
- Có bảo toàn invariant đầu vào không?
- Có tránh assumption/filter quá nhiều không?
- Có seed và replay không?
- Có shrinker phù hợp không?

### 27.3. Chất lượng bằng chứng

- Property ID và requirement link có rõ không?
- Seed, generator version và input có được lưu không?
- Counterexample có được giữ lại không?
- Có thể replay không?
- Regression test có được tạo khi phát hiện lỗi không?
- Report phân biệt executed, failed và passed không?

## 28. Các sai sót thường gặp

**Generator chỉ sinh dữ liệu ngẫu nhiên đều:** Có thể hiếm khi tạo empty, duplicate hoặc boundary. Hãy phân bố có chủ đích và tạo generator chuyên biệt.

**Generator tạo dữ liệu sai invariant trong property valid:** Lỗi test có thể đến từ input không hợp lệ. Tách valid generator và invalid generator.

**Property lặp lại implementation:** Nếu oracle gọi cùng logic với hàm đang test, cùng một lỗi có thể xuất hiện ở cả hai. Dùng invariant hoặc mô hình độc lập.

**Property quá yếu:** Chỉ kiểm tra length không phát hiện tráo hoặc duplicate. Kiểm tra nội dung, multiplicity, ordering và quan hệ.

**Giả định mọi collection có thứ tự:** Set hoặc map có thể không cam kết iteration order. So sánh theo semantics của kiểu dữ liệu.

**Dùng set để kiểm tra permutation:** Set bỏ qua số lần xuất hiện. Dùng multiset hoặc count map.

**Bỏ qua equality semantics:** Hai object có thể trùng theo key nhưng khác payload. Xác định equality trước khi viết dedup property.

**Áp tính kết hợp cho floating point:** Sai số làm thứ tự cộng thay đổi kết quả. Dùng decimal hoặc tolerance theo contract.

**Không giới hạn kích thước:** Generator có thể tạo input quá lớn làm suite chậm hoặc cạn tài nguyên. Đặt size budget và nhóm kích thước.

**Dùng quá nhiều assumption:** Framework phải loại bỏ nhiều input và không đạt số mẫu. Xây generator thỏa constraint ngay từ đầu.

**Shrinker phá precondition:** Phản ví dụ sau shrink không còn thuộc miền. Dùng shrinker bảo toàn cấu trúc hoặc ghi rõ miền.

**Chỉ lưu seed:** Generator hoặc framework đổi version có thể làm seed không replay đúng. Lưu cả input đã shrink.

**Không chuyển phản ví dụ thành regression:** Lỗi đã tìm có thể quay lại mà không có test cố định. Giữ example-based regression cùng property tổng quát.

**Chạy PBT với dependency thật không giới hạn:** Có thể tạo chi phí, dữ liệu trùng hoặc tác động thật. Dùng fake, sandbox và namespace.

**Đếm số lần chạy như coverage:** Nhiều mẫu không chứng minh mọi lớp đã xuất hiện. Ghi classification và property coverage.

**Viết property theo giả định chưa xác nhận:** Một tính chất toán học có thể không thuộc contract. Xác minh semantics trước khi biến thành oracle.

## 29. Quy trình xây property và generator

Có thể áp dụng trình tự sau:

1. Xác định requirement, transformation hoặc collection cần kiểm tra.
2. Định nghĩa input domain và kiểu dữ liệu.
3. Ghi invariant và ràng buộc giữa các field.
4. Xác định equality, ordering, null và duplicate semantics.
5. Chia miền thành lớp tương đương và boundary.
6. Tạo generator valid và invalid riêng.
7. Thiết kế phân bố kích thước, duplicate và giá trị đặc biệt.
8. Viết property từ contract hoặc invariant độc lập.
9. Kiểm tra property bằng ví dụ nhỏ trước.
10. Thêm classification để quan sát generator coverage.
11. Thiết lập seed, replay và shrinking.
12. Giới hạn kích thước, thời gian và side effect.
13. Chạy property với số mẫu phù hợp.
14. Phân tích counterexample và xác minh lỗi.
15. Tạo regression test từ phản ví dụ.
16. Liên kết property, generator, requirement, test run và defect.
17. Theo dõi property Fail, Blocked và nhóm input chưa được sinh.

### 29.1. Mẫu mô tả property

| Trường | Nội dung |
|---|---|
| Property ID | Mã property |
| Requirement ID | Yêu cầu nguồn |
| Subject | Collection hoặc transformation |
| Input domain | Miền dữ liệu |
| Preconditions | Invariant đầu vào |
| Generator | Tên và version |
| Distribution | Kích thước và nhóm giá trị |
| Property | Mệnh đề cần đúng |
| Oracle | Cách đánh giá độc lập |
| Shrinker | Quy tắc rút gọn |
| Evidence | Seed, input, output và run ID |
| Regression link | Test cố định từ counterexample |

### 29.2. Mẫu báo cáo khi thất bại

~~~text
Property: PROP-ENROLL-GROUP-COUNT-01
Requirement: REQ-ENROLL-GROUPING-02
Run: RUN-2027-0184
Seed: 48152
Generator: enrollment-list-v3
Classification: contains-duplicate-course-id
Input size: 7
Shrunk input size: 2
Failure: grouped item count != input item count
Counterexample: [E-01(course-A), E-02(course-A)]
Expected: 2 items across groups
Actual: 1 item
Regression: TC-ENROLL-GROUP-COUNT-REG-01
~~~

Dữ liệu trong ví dụ chỉ minh họa. Report thực tế cần lưu đủ input hoặc artifact để replay, đồng thời loại bỏ thông tin nhạy cảm.

## 30. Checklist nghiệm thu

- Requirement hoặc invariant nguồn đã được xác định chưa?
- Input domain có định nghĩa rõ không?
- Collection type và semantics ordering/equality đã rõ chưa?
- Valid và invalid generator có tách biệt khi cần không?
- Generator có bảo toàn precondition không?
- Có tạo empty, singleton và size boundary không?
- Duplicate, all-equal và all-distinct đã được sinh khi cần chưa?
- Có dữ liệu Unicode, null, missing và malformed phù hợp không?
- Phân bố generator có chủ đích và được quan sát không?
- Property có oracle độc lập và đủ mạnh không?
- Property có kiểm tra multiplicity, ordering và preservation khi cần không?
- Transformation có round-trip, idempotence hoặc metamorphic property phù hợp không?
- Property có đúng với semantics của kiểu dữ liệu không?
- Shrinker có giữ precondition và cấu trúc hợp lệ không?
- Seed, framework version và generator version có được lưu không?
- Counterexample đã shrink có được giữ để replay không?
- Lỗi đã phát hiện có regression test không?
- Generator coverage có được phân biệt với code coverage không?
- Test có giới hạn size, runtime và side effect không?
- Dependency thật có được cô lập hoặc sandbox khi cần không?
- Property và test có traceability tới requirement không?
- Report phân biệt Pass, Fail, Blocked và input chưa được sinh không?

## Kết luận

Xây thuộc tính cùng generator bắt đầu bằng việc xác định đúng miền dữ liệu và semantics của collection hoặc phép chuyển đổi. Generator cần tạo có chủ đích các kích thước, lớp tương đương, giá trị biên, duplicate và cấu trúc đặc biệt; property phải diễn đạt invariant, preservation, ordering, round-trip hoặc quan hệ biến hình theo contract. Shrinking biến input thất bại thành phản ví dụ dễ hiểu, còn seed và regression test giữ khả năng tái hiện. Khi property, generator, dữ liệu và bằng chứng được truy vết tới requirement, PBT mở rộng đáng kể không gian kiểm tra mà vẫn giữ được kết quả có thể giải thích và bảo trì.
