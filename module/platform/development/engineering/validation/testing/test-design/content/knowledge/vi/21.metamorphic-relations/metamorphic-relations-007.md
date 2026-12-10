# Phân biệt quan hệ mong đợi với giả định chưa được xác minh

Trong kiểm thử phần mềm, đôi khi người kiểm thử không biết chính xác đầu ra đúng cho một đầu vào phức tạp. Một thuật toán có thể xử lý dữ liệu lớn, một dịch vụ có thể tổng hợp nhiều nguồn hoặc một quy trình nghiệp vụ có nhiều trạng thái. Khi không có oracle trực tiếp cho từng đầu vào, **kiểm thử dựa trên quan hệ biến đổi (metamorphic testing)** có thể giúp kiểm tra quan hệ giữa nhiều lần thực thi.

Tuy nhiên, quan hệ biến đổi chỉ có giá trị khi nó phản ánh một quy tắc đã được xác minh. Một nhận định như “đổi thứ tự đầu vào thì kết quả không đổi” nghe có vẻ hợp lý, nhưng có thể sai nếu thứ tự là một phần của nghiệp vụ. “Thêm một bộ lọc thì kết quả chỉ giảm” có thể sai khi hệ thống dùng phân trang, xếp hạng hoặc dữ liệu thay đổi giữa hai lần truy vấn. Nếu biến một giả định chưa rõ thành oracle, test có thể báo lỗi giả hoặc chấp nhận hành vi sai.

Bài học này tập trung vào việc phân biệt **quan hệ mong đợi có căn cứ** với **giả định chưa được xác minh**. Người thiết kế cần nêu rõ miền áp dụng, phép biến đổi, điều kiện tiền đề, quan hệ giữa các đầu ra và nguồn bằng chứng. Khi chưa có căn cứ, quan hệ phải được ghi là câu hỏi cần xác nhận, không được dùng làm tiêu chí PASS/FAIL.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích metamorphic testing và vai trò của quan hệ biến đổi khi thiếu oracle trực tiếp.
- Mô tả một quan hệ bằng đầu vào gốc, phép biến đổi, điều kiện tiền đề và quan hệ đầu ra.
- Phân biệt quy tắc đã được xác minh với giả định dựa trên trực giác hoặc quan sát hạn chế.
- Xác định nguồn bằng chứng để chấp nhận một quan hệ mong đợi.
- Nhận diện các giả định dễ sai về thứ tự, tính đơn điệu, tính bất biến, thời gian và dữ liệu.
- Thiết kế test cho các quan hệ bất biến, tương đương, đơn điệu, nghịch đảo và lặp.
- Kiểm tra quan hệ trên miền dữ liệu và trạng thái đúng với hợp đồng.
- Phân tích thất bại để phân biệt lỗi sản phẩm, lỗi quan hệ và lỗi thiết lập test.
- Kết hợp quan hệ biến đổi với ví dụ chuẩn, bất biến và test hồi quy.
- Ghi nhận quan hệ chưa xác minh và truy vết đến nguồn quyết định.

## 1. Quan hệ biến đổi là gì?

Metamorphic testing kiểm tra một hoặc nhiều lần thực thi có liên hệ với nhau. Người kiểm thử chọn một đầu vào ban đầu, áp dụng phép biến đổi đã xác định để tạo đầu vào mới, chạy chương trình với cả hai đầu vào rồi kiểm tra quan hệ giữa các đầu ra.

Ký hiệu:

- \(x\): đầu vào ban đầu.
- \(T(x)\): đầu vào sau khi áp dụng phép biến đổi T.
- \(F(x)\): đầu ra của hệ thống với đầu vào x.
- \(F(T(x))\): đầu ra khi chạy với đầu vào đã biến đổi.
- \(P(x,T(x))\): điều kiện tiền đề để phép biến đổi có ý nghĩa.
- \(R(F(x),F(T(x)))\): quan hệ mong đợi giữa hai đầu ra.

Một quan hệ biến đổi có thể được mô tả như sau:

\[
P(x,T(x)) \Rightarrow R(F(x),F(T(x)))
\]

Quan hệ này không nhất thiết yêu cầu hai đầu ra bằng nhau. Chúng có thể khác nhau theo một quy tắc cụ thể, ví dụ tăng đúng một phần tử, giữ nguyên tổng, thay đổi theo tỷ lệ hoặc giữ nguyên ý nghĩa nghiệp vụ.

### 1.1. Ví dụ đơn giản

Với hàm chuẩn hóa chuỗi, nếu hợp đồng quy định chuẩn hóa là thao tác đưa chuỗi về một dạng chuẩn duy nhất, có thể có quan hệ:

\[
N(N(x)) = N(x)
\]

Đây là tính lũy đẳng (idempotence): chuẩn hóa một lần hay nhiều lần cho cùng kết quả. Quan hệ này chỉ hợp lệ nếu hợp đồng thực sự định nghĩa N theo cách đó và không có yếu tố thay đổi theo lần gọi.

Với hàm sắp xếp theo thứ tự tăng dần, nếu chỉ quan tâm dãy giá trị:

\[
sort(permutation(x)) = sort(x)
\]

Hoán vị đầu vào không làm thay đổi dãy giá trị đã sắp xếp. Điều kiện này cần được điều chỉnh nếu hợp đồng yêu cầu giữ thứ tự ổn định của các phần tử có khóa bằng nhau hoặc đầu ra chứa thông tin phụ thuộc vị trí gốc.

### 1.2. Quan hệ biến đổi khác với đầu ra mong đợi trực tiếp

Oracle trực tiếp có thể nói: “Với đầu vào này, kết quả phải là 42.” Metamorphic oracle có thể nói: “Nếu tăng đầu vào theo phép biến đổi này, kết quả mới phải lớn hơn kết quả cũ đúng theo quy tắc đã xác nhận.”

Metamorphic relation giúp kiểm tra tính nhất quán giữa nhiều lần chạy mà không cần biết toàn bộ đầu ra đúng của từng lần. Tuy vậy, nó không tự chứng minh đầu ra gốc đúng. Một chương trình luôn trả về cùng một hằng số có thể thỏa nhiều quan hệ bất biến yếu.

Vì vậy, quan hệ biến đổi thường cần kết hợp với:

- Một số ví dụ chuẩn có đầu ra được xác nhận.
- Bất biến trực tiếp của miền nghiệp vụ.
- Kiểm tra cấu trúc hoặc giới hạn đầu ra.
- Một mô hình tham chiếu độc lập nếu có thể xây dựng.

## 2. Quan hệ mong đợi và giả định chưa được xác minh

Điểm phân biệt cốt lõi là **nguồn căn cứ**. Quan hệ mong đợi xuất phát từ hợp đồng, quy tắc nghiệp vụ, tiêu chuẩn, định luật hoặc bất biến đã được xác nhận. Giả định chưa được xác minh xuất phát từ trực giác, kinh nghiệm hạn chế, quan sát vài ví dụ hoặc cách hệ thống hiện tại tình cờ hoạt động.

| Tiêu chí | Quan hệ mong đợi có căn cứ | Giả định chưa được xác minh |
|---|---|---|
| Nguồn | Đặc tả, chính sách, hợp đồng, quy luật đã xác nhận | Trực giác, thói quen hoặc suy đoán |
| Miền áp dụng | Có điều kiện và ngoại lệ rõ | Thường nói chung cho mọi đầu vào |
| Kết quả khi vi phạm | Có thể điều tra như lỗi sản phẩm hoặc sai đặc tả | Chưa đủ căn cứ kết luận sản phẩm sai |
| Trạng thái | Được xác nhận và truy vết | Cần xác nhận hoặc thử nghiệm thêm |
| Vai trò trong test | Có thể dùng làm oracle | Chỉ là giả thuyết khám phá |

### 2.1. Nguồn bằng chứng có thể xác minh quan hệ

Một quan hệ có thể được chấp nhận khi được hỗ trợ bởi một hoặc nhiều nguồn phù hợp:

- Yêu cầu chức năng hoặc tiêu chí chấp nhận được phê duyệt.
- Quy tắc nghiệp vụ do chủ sở hữu nghiệp vụ xác nhận.
- Hợp đồng API, schema hoặc giao thức.
- Tiêu chuẩn kỹ thuật được dự án áp dụng.
- Quy luật toán học đúng trong miền đã nêu.
- Bất biến dữ liệu hoặc trạng thái được thiết kế và xác nhận.
- Tài liệu của thư viện hoặc nền tảng mà sản phẩm cam kết tuân thủ.
- Ví dụ chuẩn được nghiệp vụ hoặc chuyên gia xác nhận độc lập.

Một kết quả quan sát được nhiều lần không tự động trở thành quy tắc. Nó có thể chỉ phản ánh dữ liệu thử, cấu hình hiện tại hoặc hành vi tình cờ của phiên bản đang chạy.

### 2.2. Ghi rõ trạng thái của quan hệ

Có thể quản lý từng quan hệ theo ba trạng thái:

| Trạng thái | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Đã xác minh | Có nguồn căn cứ và miền áp dụng rõ | Dùng làm oracle cho test |
| Tạm giả định | Có lý do hợp lý nhưng chưa được xác nhận | Dùng để khám phá; chưa kết luận PASS/FAIL theo quan hệ đó |
| Bị bác bỏ | Bằng chứng hoặc đặc tả cho thấy quan hệ không đúng | Không dùng làm oracle; lưu bài học và cập nhật mô hình |

Nếu một quan hệ chỉ đúng trong một số điều kiện, hãy tách thành các quan hệ riêng theo miền áp dụng thay vì đánh dấu chung là “đúng”.

### 2.3. Không dùng hành vi hiện tại làm bằng chứng duy nhất

Giả sử sản phẩm hiện tại trả kết quả giống nhau khi đổi thứ tự hai bản ghi. Điều đó chưa chứng minh thứ tự không có ý nghĩa. Có thể dữ liệu thử không chứa trường hợp trùng điểm, không có phân trang hoặc chỉ có một nguồn dữ liệu.

Hãy xác minh quy tắc từ hợp đồng và kiểm tra các điều kiện có thể làm quan hệ thay đổi. Nếu chưa rõ, ghi câu hỏi cần chủ sở hữu sản phẩm xác nhận.

## 3. Cấu trúc của một metamorphic relation có thể kiểm chứng

Một quan hệ nên được mô tả đủ chi tiết để người khác hiểu và tái tạo.

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Mục tiêu | Chức năng hoặc quy tắc nào đang được kiểm tra? |
| Đầu vào gốc | Dữ liệu ban đầu là gì và thuộc miền nào? |
| Phép biến đổi | Thay đổi đầu vào như thế nào? |
| Tiền đề | Điều kiện nào phải đúng trước khi áp dụng? |
| Đầu ra quan sát | Cần lấy trường, trạng thái hoặc dữ liệu nào từ hệ thống? |
| Quan hệ mong đợi | Hai đầu ra phải bằng nhau, tăng/giảm, chứa nhau hay liên hệ ra sao? |
| Nguồn căn cứ | Yêu cầu hoặc quy luật nào xác nhận quan hệ? |
| Ngoại lệ | Khi nào quan hệ không còn áp dụng? |
| Bằng chứng | Log, API, dữ liệu, snapshot hoặc mã tương quan nào được lưu? |

Ví dụ mẫu:

~~~text
MR-ID: MR-SORT-01
Mục tiêu: Kiểm tra phép sắp xếp tăng dần
Đầu vào gốc: Danh sách số nguyên x
Biến đổi: Hoán vị thứ tự phần tử để tạo T(x)
Tiền đề: Chỉ xét giá trị phần tử; không kiểm tra thứ tự ổn định của đối tượng cùng khóa
Đầu ra: F(x), F(T(x))
Quan hệ: Hai đầu ra có cùng dãy giá trị đã sắp xếp
Nguồn: Hợp đồng sort tăng dần và bảo toàn phần tử
Trạng thái: Đã xác minh
~~~

Một mô tả như “đổi dữ liệu nhưng kết quả vẫn đúng” là chưa đủ. Cần nói rõ dữ liệu nào thay đổi, kết quả nào được so sánh và “đúng” theo quy tắc nào.

## 4. Các dạng quan hệ biến đổi thường dùng

Không phải mọi quan hệ đều là bất biến. Chọn dạng quan hệ theo đặc tính đã được xác nhận của chức năng.

### 4.1. Quan hệ bất biến (invariance)

Một phép biến đổi đầu vào không làm thay đổi một phần hoặc toàn bộ đầu ra.

Ví dụ:

- Hoán vị danh sách đầu vào không làm thay đổi kết quả sắp xếp theo giá trị.
- Thay đổi thứ tự các phần tử của một tập hợp không làm thay đổi kết quả phép hợp.
- Thay biểu diễn thời gian của cùng một thời điểm sang múi giờ khác không làm thay đổi instant được lưu, nếu API xử lý thời điểm tuyệt đối.

Điều kiện phải nêu rõ phần đầu ra nào được kỳ vọng bất biến. Không suy rộng “một phần không đổi” thành “toàn bộ kết quả không đổi”.

### 4.2. Quan hệ tương đương (equivalence)

Hai đầu vào khác cách biểu diễn nhưng tương đương theo hợp đồng phải cho kết quả tương đương theo một tiêu chí xác định.

Ví dụ:

- Hai biểu diễn ngày giờ cùng chỉ một thời điểm UTC phải được xử lý như cùng instant trong API lưu thời điểm.
- Hai cách viết mã định danh chỉ khác chữ hoa/chữ thường được coi tương đương nếu hợp đồng quy định so sánh không phân biệt hoa thường.
- Hai chuỗi Unicode ở dạng chuẩn khác nhau được coi tương đương nếu sản phẩm cam kết chuẩn hóa Unicode trước khi so sánh.

Đừng mặc định các biểu diễn “trông giống nhau” là tương đương. Hợp đồng phải xác định quy tắc chuẩn hóa, độ chính xác và cách xử lý locale.

### 4.3. Quan hệ đơn điệu (monotonicity)

Khi đầu vào thay đổi theo một hướng, đầu ra phải thay đổi theo hướng đã xác định hoặc không đi ngược hướng đó.

Ví dụ, với cùng giá gốc và cùng chính sách, tăng tỷ lệ giảm giá có thể không làm số tiền phải trả tăng. Quan hệ này cần điều kiện rõ:

- Giá gốc không âm.
- Tỷ lệ giảm nằm trong miền được hỗ trợ.
- Phí cố định, thuế và quy tắc cộng dồn được giữ nguyên.
- Quy tắc làm tròn được xác định.
- Không có chương trình khuyến mãi khác thay đổi theo ngưỡng.

Nếu có ngưỡng miễn phí vận chuyển, tăng số lượng có thể làm phí vận chuyển giảm đột ngột. Quan hệ đơn điệu vẫn có thể đúng nhưng phải mô tả chính xác đại lượng được so sánh.

### 4.4. Quan hệ nghịch đảo hoặc round-trip

Một phép mã hóa và giải mã có thể có quan hệ:

\[
decode(encode(x)) = x
\]

Quan hệ này chỉ áp dụng khi phép mã hóa không mất thông tin, đầu vào thuộc miền được hỗ trợ và không có chuẩn hóa có chủ đích làm thay đổi biểu diễn ban đầu.

Với nén có mất dữ liệu hoặc chuyển đổi định dạng có làm tròn, không thể yêu cầu kết quả khôi phục giống hệt đầu vào. Cần xác định sai số cho phép hoặc phần thông tin được bảo toàn.

### 4.5. Quan hệ lũy đẳng (idempotence)

Một thao tác lũy đẳng khi thực hiện lặp lại không làm thay đổi kết quả sau lần đầu:

\[
F(F(x)) = F(x)
\]

Ví dụ:

- Chuẩn hóa một đối tượng về dạng chuẩn.
- Đặt trạng thái tài khoản thành “đã khóa” nếu hợp đồng cho phép gọi lại mà không tạo tác dụng phụ mới.
- Gửi yêu cầu cùng idempotency key trong API thanh toán nếu hợp đồng cam kết xử lý lặp như cùng một yêu cầu.

Không mặc định mọi thao tác PUT, POST, lưu hoặc retry đều lũy đẳng. Cần xác minh hợp đồng, khóa định danh, phạm vi thời gian và tác dụng phụ.

### 4.6. Quan hệ bao hàm hoặc tập con

Một phép biến đổi có thể làm tập kết quả thu hẹp hoặc mở rộng theo quy tắc.

Ví dụ, trong truy vấn có ngữ nghĩa tập hợp, thêm một điều kiện lọc AND vào truy vấn có thể làm tập bản ghi thỏa mãn trở thành tập con của kết quả trước đó.

Quan hệ này cần giữ cùng snapshot dữ liệu, cùng quyền truy cập và cùng cách hiểu bộ lọc. Nếu kết quả có phân trang, xếp hạng hoặc giới hạn số bản ghi, cần so sánh tập kết quả đầy đủ hoặc một đại lượng được xác định rõ.

### 4.7. Quan hệ cộng hợp hoặc phân rã

Một thao tác trên toàn bộ dữ liệu có thể liên hệ với thao tác trên các phần dữ liệu.

Ví dụ, tổng số lượng của hai nhóm không chồng lấn có thể bằng tổng của từng nhóm nếu phép tổng hợp có tính cộng và cùng dùng một snapshot.

Quan hệ này không tự động đúng với:

- Trung bình nếu không tính trọng số theo số phần tử.
- Số lượng distinct nếu hai nhóm có giá trị trùng.
- Phân vị hoặc median.
- Tổng tiền có làm tròn ở từng dòng so với làm tròn sau khi cộng.

Phải xác định toán tử và quy tắc làm tròn trước khi dùng quan hệ phân rã.

## 5. Ví dụ quan hệ đã xác minh và giả định chưa được xác minh

Các ví dụ dưới đây minh họa cách đánh giá quan hệ. Trạng thái cuối cùng trong dự án phải dựa trên hợp đồng thực tế.

| Nhận định | Đánh giá ban đầu | Cần xác minh |
|---|---|---|
| Hoán vị đầu vào không đổi kết quả sort theo giá trị | Có thể là quan hệ hợp lệ | Hợp đồng sort, xử lý phần tử bằng khóa, tính ổn định |
| Thêm một bộ lọc AND luôn làm ít kết quả hơn | Giả định quá mạnh | Có thể bằng hoặc ít hơn; giữ snapshot và so sánh tập kết quả đầy đủ |
| Tăng tỷ lệ giảm luôn làm giá phải trả giảm | Chưa đủ điều kiện | Thuế, phí, ngưỡng, làm tròn, chương trình cộng dồn |
| Cùng instant ở hai múi giờ cho cùng thời điểm lưu | Có thể hợp lệ | API nhận instant hay ngày giờ địa phương; quy tắc DST |
| Gửi lại cùng yêu cầu luôn không tạo tác dụng phụ mới | Chưa xác minh | Idempotency key, thời hạn lưu key, phạm vi endpoint |
| Chuẩn hóa hai lần giống một lần | Chỉ đúng nếu hợp đồng quy định | Thuật toán chuẩn hóa và miền đầu vào |
| Thêm bản ghi không liên quan không làm đổi kết quả tìm kiếm | Thường là giả định | Xếp hạng, phân trang, số lượng tổng, cache và tính liên quan |

### 5.1. Quan hệ “bằng nhau” cần chỉ rõ bằng nhau ở đâu

Hai kết quả có thể:

- Bằng nhau về toàn bộ cấu trúc.
- Bằng nhau về tập phần tử nhưng khác thứ tự.
- Bằng nhau về giá trị nghiệp vụ nhưng khác metadata.
- Bằng nhau sau khi chuẩn hóa.
- Có cùng trạng thái cuối nhưng khác lịch sử sự kiện.

Nếu test chỉ cần so sánh số lượng hoặc tập giá trị, hãy viết đúng tiêu chí đó. So sánh toàn bộ JSON có thể quá chặt; so sánh chỉ HTTP status có thể quá lỏng.

### 5.2. Quan hệ có thể chỉ đúng trên một miền

Một quan hệ có thể đúng với số nguyên nhưng sai với số thực do sai số dấu phẩy động. Nó có thể đúng với thời điểm UTC nhưng sai với ngày địa phương. Nó có thể đúng với danh sách không trùng nhưng sai khi có phần tử trùng.

Hãy ghi miền áp dụng cùng ngoại lệ thay vì phát biểu một quy tắc tuyệt đối.

## 6. Ví dụ chi tiết: sắp xếp và phép hoán vị

Giả sử hợp đồng yêu cầu hàm sắp xếp danh sách số nguyên theo thứ tự tăng dần và giữ nguyên số lần xuất hiện của mỗi giá trị.

### 6.1. Quan hệ mong đợi

Với một danh sách x và một hoán vị T(x):

\[
sort(T(x)) = sort(x)
\]

Trong quan hệ này, hai đầu ra được so sánh theo dãy giá trị. Nguồn căn cứ là hợp đồng: kết quả là danh sách tăng dần chứa đúng các phần tử đầu vào.

### 6.2. Tiền đề và ngoại lệ

- Các phần tử thuộc cùng miền số nguyên được hỗ trợ.
- Phép biến đổi chỉ thay thứ tự đầu vào, không thêm hoặc bỏ phần tử.
- So sánh kết quả theo giá trị và số lần xuất hiện.
- Không kiểm tra thứ tự tương đối của đối tượng có cùng khóa nếu hợp đồng không quy định stable sort.

Nếu đầu vào là đối tượng có trường khóa và metadata, cần xác định quan hệ có bảo toàn toàn bộ đối tượng hay chỉ khóa sắp xếp.

### 6.3. Test case

| Bước | Hành động | Kỳ vọng |
|---|---|---|
| 1 | Sinh danh sách số nguyên x | x thuộc miền được hỗ trợ |
| 2 | Tạo hoán vị T(x) | T(x) chứa đúng các phần tử của x |
| 3 | Chạy sort(x) | Nhận đầu ra y |
| 4 | Chạy sort(T(x)) | Nhận đầu ra y2 |
| 5 | Kiểm tra y và y2 | Cùng dãy giá trị tăng dần |
| 6 | Kiểm tra từng đầu ra | Không giảm và bảo toàn đa tập đầu vào |

Việc kiểm tra độc lập từng đầu ra giúp tránh trường hợp hai lần chạy cùng trả về một kết quả sai nhưng vẫn bằng nhau.

### 6.4. Giả định dễ mắc

“Hai đầu ra phải giống hệt byte-for-byte” có thể quá chặt nếu kết quả chứa metadata thời gian, thứ tự ổn định chưa được cam kết hoặc ID được tạo mới. Hãy so sánh phần dữ liệu thuộc hợp đồng.

## 7. Ví dụ chi tiết: quan hệ đơn điệu trong tính giá

Giả sử chức năng tính giá áp dụng một tỷ lệ giảm giá d cho giá gốc p. Chủ sở hữu nghiệp vụ xác nhận:

- p không âm.
- d nằm trong khoảng từ 0 đến 1.
- Không có phí hoặc khuyến mãi khác thay đổi giữa hai lần tính.
- Thuế được tính theo cùng quy tắc và cùng thứ tự.
- Kết quả được làm tròn theo cùng một chính sách.

Trong miền này, tăng d không được làm tổng tiền phải trả tăng.

### 7.1. Quan hệ

Với \(d_1 \le d_2\):

\[
payable(p,d_2) \le payable(p,d_1)
\]

Quan hệ là bất đẳng thức, không yêu cầu số tiền phải giảm nghiêm ngặt. Hai tỷ lệ khác nhau có thể cho cùng số tiền sau làm tròn.

### 7.2. Những gì phải giữ cố định

- Giá gốc và đơn vị tiền tệ.
- Khách hàng và điều kiện đủ tư cách.
- Phí cố định, thuế, vận chuyển và cấu hình.
- Thời điểm áp dụng chính sách.
- Quy tắc làm tròn.

Nếu thay đổi một trong các yếu tố này giữa hai lần chạy, kết quả không còn kiểm tra riêng ảnh hưởng của tỷ lệ giảm.

### 7.3. Giả định chưa được xác minh

“Tăng phần trăm giảm thì tổng tiền luôn giảm” có thể sai khi:

- Một mức giảm cao hơn làm mất ưu đãi vận chuyển.
- Thuế được tính trên một cơ sở khác.
- Có mức giảm tối đa hoặc giới hạn theo nhóm hàng.
- Mã khuyến mãi không cộng dồn.
- Hệ thống áp dụng bậc giá hoặc phí theo ngưỡng.

Trước khi dùng quan hệ đơn điệu, phải xác nhận chính sách và miền áp dụng.

## 8. Ví dụ chi tiết: thời gian và múi giờ

Hai chuỗi ngày giờ có thể biểu diễn cùng một instant nhưng khác múi giờ. Nếu API nhận thời điểm tuyệt đối và lưu theo instant, việc đổi cách biểu diễn múi giờ không nên làm thay đổi instant được lưu.

Ví dụ:

- 12:00 UTC.
- 19:00 ở múi giờ UTC+7 cùng ngày.

Hai biểu diễn này cùng chỉ một thời điểm nếu offset và ngày được xác định chính xác.

### 8.1. Quan hệ có thể kiểm tra

Nếu hợp đồng quy định API nhận timestamp có offset:

- Gửi hai biểu diễn của cùng instant.
- Đọc giá trị instant đã lưu.
- So sánh instant sau khi chuẩn hóa về UTC.
- Kỳ vọng hai giá trị chỉ cùng một thời điểm.

### 8.2. Không suy rộng sang ngày địa phương

Một quy tắc “hạn nộp trong ngày” có thể dựa trên múi giờ địa phương của khóa học hoặc người học. Hai timestamp cùng instant nhưng ngày hiển thị khác nhau có thể dẫn đến cách trình bày khác nhau.

Các yếu tố cần xác nhận:

- Hạn nộp là instant tuyệt đối hay ngày giờ địa phương.
- Múi giờ lấy từ khóa học, người dùng hay cấu hình hệ thống.
- Cách xử lý giờ chuyển mùa (DST).
- Độ chính xác của timestamp.
- Hành vi khi thiếu offset.

Nếu chưa xác định, quan hệ thời gian là giả thuyết cần làm rõ, chưa phải oracle.

## 9. Ví dụ giả định cần bác bỏ: thêm bản ghi không liên quan vào tìm kiếm

Một người kiểm thử có thể nghĩ rằng thêm một bản ghi không liên quan vào dữ liệu sẽ không làm thay đổi kết quả tìm kiếm. Đây không phải lúc nào cũng đúng.

Kết quả có thể thay đổi do:

- Thuật toán xếp hạng có điểm tương đối.
- Kết quả bị giới hạn theo trang.
- Số lượng tổng hoặc facet thay đổi.
- Bản ghi mới ảnh hưởng cache hoặc chỉ mục.
- “Không liên quan” theo một trường nhưng liên quan theo trường khác.
- Dữ liệu cập nhật trong lúc hai truy vấn chạy.

### 9.1. Cách biến giả định thành quan hệ có thể xác minh

1. Xác định chính xác định nghĩa “không liên quan”.
2. Xác định phần đầu ra cần bất biến: tập ID, thứ tự, tổng số hay trang hiện tại.
3. Giữ nguyên snapshot dữ liệu và cấu hình xếp hạng.
4. Thêm một bản ghi thỏa điều kiện không liên quan theo hợp đồng.
5. Chạy lại truy vấn.
6. Kiểm tra đúng phần đầu ra được cam kết bất biến.
7. Xác nhận quan hệ với chủ sở hữu chức năng nếu hợp đồng chưa rõ.

Nếu hợp đồng chỉ cam kết bản ghi không liên quan không xuất hiện trong tập kết quả lọc, đừng yêu cầu toàn bộ thứ tự xếp hạng và số trang không đổi.

## 10. Phân biệt quan hệ được xác minh với giả định trong thực tế

Một quy trình rà soát quan hệ có thể dùng các bước:

1. Viết nhận định ban đầu bằng một câu cụ thể.
2. Nêu đầu vào và phép biến đổi.
3. Nêu chính xác phần đầu ra cần so sánh.
4. Ghi điều kiện tiền đề và ngoại lệ.
5. Tìm nguồn xác nhận độc lập.
6. Tìm ví dụ phản chứng có thể làm quan hệ sai.
7. Hỏi chủ sở hữu nghiệp vụ hoặc chuyên gia nếu còn mơ hồ.
8. Gán trạng thái đã xác minh, tạm giả định hoặc bị bác bỏ.
9. Chỉ dùng quan hệ đã xác minh làm oracle PASS/FAIL.
10. Lưu bằng chứng và phiên bản nguồn.

### 10.1. Câu hỏi để tìm giả định ẩn

- Có yếu tố nào khác thay đổi giữa hai lần chạy không?
- Phép biến đổi có giữ nguyên mọi điều kiện tiền đề không?
- Quan hệ có đúng ở giá trị biên không?
- Có trạng thái nào làm quan hệ thay đổi không?
- Kết quả có tính ngẫu nhiên hoặc phụ thuộc thời gian không?
- Có cache, phân trang, xếp hạng hoặc xử lý bất đồng bộ không?
- Quan hệ đúng cho toàn bộ đầu ra hay chỉ một phần?
- Có một triển khai sai nào vẫn thỏa quan hệ không?
- Nguồn nào xác nhận ngoại lệ?

### 10.2. Dùng ví dụ phản chứng

Trước khi phê duyệt quan hệ, thử tạo tình huống làm nó thất bại:

| Quan hệ dự kiến | Phản chứng cần thử |
|---|---|
| Đổi thứ tự đầu vào không đổi kết quả | Phần tử trùng, tie-break, thứ tự ưu tiên |
| Tăng đầu vào làm đầu ra không giảm | Ngưỡng, trần, làm tròn, overflow |
| Gọi lại thao tác không đổi trạng thái | Tác dụng phụ, timestamp, audit, phí giao dịch |
| Thêm bộ lọc làm kết quả thu hẹp | OR, phân trang, xếp hạng, snapshot khác nhau |
| Đổi múi giờ không đổi kết quả | Ngày địa phương, DST, thiếu offset |
| Mã hóa rồi giải mã khôi phục đầu vào | Chuẩn hóa, nén mất dữ liệu, độ chính xác |

Nếu tìm được phản chứng hợp lệ, quan hệ cần được giới hạn lại hoặc bác bỏ. Không nên loại phản chứng chỉ vì nó không giống dữ liệu kiểm thử thường dùng.

## 11. Thiết kế generator và phép biến đổi

Generator tạo đầu vào gốc; phép biến đổi tạo đầu vào liên quan. Cả hai cần tuân thủ miền áp dụng của quan hệ.

### 11.1. Generator cho đầu vào gốc

Generator nên bao gồm:

- Giá trị thông thường.
- Giá trị biên.
- Dữ liệu rỗng hoặc tối thiểu khi hợp đồng cho phép.
- Dữ liệu trùng lặp.
- Dữ liệu lớn hoặc lồng nhau.
- Trạng thái nghiệp vụ khác nhau.
- Các trường hợp đã từng làm lộ lỗi.

Nếu generator chỉ tạo dữ liệu đơn giản, quan hệ có thể luôn PASS vì chưa gặp điều kiện làm lộ sai khác.

### 11.2. Phép biến đổi phải có kiểm soát

Phép biến đổi cần:

- Thực hiện đúng thay đổi đã mô tả.
- Không vô tình làm thay đổi các yếu tố phải giữ cố định.
- Giữ đầu vào trong miền hợp lệ nếu quan hệ yêu cầu đầu vào hợp lệ.
- Có thể tái tạo và ghi nhận được.
- Không dựa vào trạng thái ngầm của môi trường.

Ví dụ, khi kiểm tra tính bất biến theo hoán vị, phải chắc rằng phép biến đổi chỉ thay thứ tự, không loại phần tử hoặc tạo bản sao.

### 11.3. Shrinking cho cặp đầu vào

Khi quan hệ thất bại, cần thu nhỏ cả đầu vào gốc và phép biến đổi sao cho chúng vẫn liên hệ đúng.

Ví dụ, nếu hoán vị làm lộ lỗi sort:

- Thu nhỏ danh sách gốc.
- Giữ một phép hoán vị hợp lệ của danh sách đã thu nhỏ.
- Giữ nguyên số lần xuất hiện từng phần tử.
- Kiểm tra quan hệ vẫn thất bại sau khi thu nhỏ.

Nếu shrink hai đầu vào độc lập, chúng có thể không còn là hai phiên bản liên quan theo phép biến đổi ban đầu. Khi đó, phản ví dụ không còn chứng minh vi phạm metamorphic relation.

## 12. Tính không xác định và hệ thống có trạng thái

Không phải mọi hệ thống đều trả cùng một đầu ra cho cùng một đầu vào. Kết quả có thể phụ thuộc thời gian, ngẫu nhiên, dữ liệu cập nhật, thứ tự sự kiện hoặc trạng thái bên ngoài.

### 12.1. Hệ thống không xác định

Với thuật toán ngẫu nhiên, có thể không yêu cầu hai lần chạy cho cùng đầu vào phải trả cùng kết quả. Thay vào đó, quan hệ có thể áp dụng cho phân phối, giới hạn hoặc tính chất thống kê.

Ví dụ:

- Tỷ lệ lỗi trong một số lượng mẫu phải nằm dưới ngưỡng đã xác định.
- Kết quả ngẫu nhiên phải nằm trong miền hợp lệ.
- Một phép biến đổi đầu vào phải làm thay đổi phân phối theo quy tắc được mô tả.

Các test thống kê cần xác định số mẫu, mức tin cậy, ngưỡng chấp nhận và cách kiểm soát seed. Không dùng một vài lần chạy để kết luận quan hệ xác suất đã bị vi phạm.

### 12.2. Hệ thống có trạng thái

Khi chạy hai đầu vào liên tiếp trên cùng hệ thống, lần chạy thứ hai có thể chịu ảnh hưởng từ lần thứ nhất. Để so sánh có ý nghĩa:

- Dùng hai môi trường hoặc snapshot tương đương.
- Reset trạng thái giữa các lần chạy nếu quan hệ yêu cầu trạng thái đầu giống nhau.
- Ghi nhận thời gian, cấu hình và dữ liệu phụ thuộc.
- Dùng correlation ID riêng nhưng giữ các điều kiện liên quan giống nhau.
- Xác minh tác dụng phụ do lần chạy đầu tạo ra không làm sai phép so sánh.

Nếu chính trạng thái sau lần chạy đầu là một phần của quan hệ, hãy mô hình hóa chuỗi thao tác thay vì reset.

### 12.3. Tính nhất quán cuối cùng

Với xử lý bất đồng bộ, hai lần gọi có thể trả về trạng thái trung gian khác nhau dù trạng thái cuối cùng tuân theo cùng quy tắc. Cần xác định quan hệ áp dụng cho:

- Phản hồi đồng bộ ngay sau request.
- Trạng thái sau khi xử lý nền hoàn tất.
- Sự kiện được phát.
- Trạng thái đọc từ nguồn dữ liệu nhất quán cuối cùng.

Không so sánh hai kết quả ở các thời điểm khác nhau rồi kết luận vi phạm quan hệ nếu hợp đồng không bảo đảm chúng đồng bộ.

## 13. Phân tích khi metamorphic test thất bại

Một quan hệ thất bại không tự động có nghĩa sản phẩm có lỗi. Có ít nhất bốn nhóm nguyên nhân:

1. Sản phẩm vi phạm quan hệ đã xác minh.
2. Quan hệ được viết sai hoặc chưa được xác minh.
3. Phép biến đổi vi phạm tiền đề.
4. Môi trường hoặc trạng thái giữa hai lần chạy không tương đương.

### 13.1. Quy trình điều tra

1. Lưu đầu vào gốc, đầu vào biến đổi và seed.
2. Xác minh phép biến đổi đúng như định nghĩa.
3. Kiểm tra cả hai đầu vào thỏa tiền đề.
4. Xác minh dữ liệu, cấu hình và snapshot giữa hai lần chạy.
5. So sánh đúng phần đầu ra thuộc quan hệ.
6. Đối chiếu nguồn xác nhận quan hệ.
7. Tái hiện bằng ví dụ nhỏ hoặc test xác định.
8. Kết luận lỗi sản phẩm, lỗi quan hệ, lỗi dữ liệu hoặc lỗi môi trường.
9. Cập nhật trạng thái quan hệ và test hồi quy.

### 13.2. Không sửa oracle chỉ để test xanh

Nếu test thất bại, không nới lỏng quan hệ ngay để bỏ qua sai khác. Trước tiên cần xác định:

- Quan hệ có căn cứ không?
- Có ngoại lệ nào đã bị bỏ sót không?
- Đầu vào có thuộc miền áp dụng không?
- Sai khác có ảnh hưởng nghiệp vụ không?

Nếu đặc tả xác nhận quan hệ nhưng sản phẩm vi phạm, tạo defect. Nếu quan hệ sai, sửa hoặc loại bỏ quan hệ và lưu căn cứ. Nếu đặc tả mơ hồ, chuyển thành câu hỏi cần quyết định.

## 14. Ví dụ xuyên suốt: quan hệ biến đổi cho bài nộp học tập

Giả sử nền tảng học trực tuyến lưu bài nộp của người học. Hệ thống hỗ trợ thay thế bài nộp trước hạn và hiển thị lịch sử nộp.

Một số quan hệ có thể được đề xuất:

| Mã | Quan hệ đề xuất | Trạng thái ban đầu | Căn cứ cần có |
|---|---|---|---|
| MR-SUB-01 | Đọc lại bài nộp sau khi lưu phải trả đúng nội dung đã lưu | Bản ghi đã xác nhận lưu | Hợp đồng lưu trữ bền vững |
| MR-SUB-02 | Thay tên hiển thị không đổi nội dung tệp | Tên hiển thị không tham gia xử lý nội dung | Quy tắc metadata và lưu trữ |
| MR-SUB-03 | Nộp lại cùng idempotency key không tạo thêm lần nộp | Cùng người học, bài tập, key còn hiệu lực | Hợp đồng idempotency |
| MR-SUB-04 | Đổi múi giờ hiển thị không đổi instant thời gian nộp | API lưu instant tuyệt đối | Hợp đồng thời gian |
| MR-SUB-05 | Thay thế bài nộp luôn xóa bản cũ | Chưa xác nhận | Chính sách lịch sử và lưu phiên bản |

MR-SUB-05 đang là giả định, không được dùng làm oracle cho đến khi xác nhận. Sản phẩm có thể giữ lịch sử phiên bản thay vì xóa bản cũ.

### 14.1. Test chi tiết cho MR-SUB-01

**Tiền đề đã xác minh**

- API trả trạng thái lưu thành công chỉ sau khi nội dung được lưu bền vững.
- ID bài nộp xác định duy nhất bản ghi.
- Tải lại nội dung trả dữ liệu đã lưu theo hợp đồng.

**Thực hiện**

1. Tạo nội dung tệp thử nghiệm với hash đã biết.
2. Nộp tệp và chờ trạng thái lưu thành công.
3. Đọc lại bài nộp bằng ID được trả về.
4. Tải nội dung tệp đã lưu.
5. Tính hash của nội dung tải về.

**Quan hệ mong đợi**

- Hash nội dung tải về bằng hash nội dung đã nộp.
- Metadata được kiểm tra theo các trường hợp đồng.
- Không có bản ghi nộp trùng ngoài chính sách.

**Bằng chứng**

- Response nộp bài.
- ID bài nộp.
- Trạng thái lưu.
- Hash đầu vào và đầu ra.
- Bản ghi lịch sử hoặc event log nếu có.

### 14.2. Xử lý giả định về thay thế bài nộp

Trước khi viết MR-SUB-05, cần hỏi:

- Thay thế có xóa nội dung cũ hay tạo phiên bản mới?
- Giáo viên có được xem lịch sử không?
- Thời gian nộp được giữ là thời điểm đầu hay cập nhật theo lần thay thế?
- Chính sách có khác sau hạn nộp không?
- Tác dụng phụ thông báo có phát lại không?

Sau khi có câu trả lời, có thể tạo một hoặc nhiều quan hệ riêng cho lịch sử, phiên bản, thời gian và thông báo. Không gộp chúng thành một khẳng định “bài cũ phải biến mất”.

## 15. Quản lý quan hệ và truy vết

Một danh mục quan hệ biến đổi giúp nhóm biết test đang kiểm tra quy tắc nào và vì sao quan hệ đó được tin cậy.

| Trường | Nội dung |
|---|---|
| MR-ID | Mã duy nhất của quan hệ |
| Tên | Mô tả ngắn |
| Chức năng | Phạm vi sản phẩm |
| Phép biến đổi | Cách tạo đầu vào liên quan |
| Tiền đề | Miền áp dụng và điều kiện |
| Quan hệ đầu ra | Điều phải đúng giữa các lần chạy |
| Nguồn | Yêu cầu, tiêu chuẩn, bất biến hoặc quyết định |
| Trạng thái xác minh | Đã xác minh, tạm giả định hoặc bị bác bỏ |
| Test case | Các test thực thi quan hệ |
| Bằng chứng | Kết quả, seed, log và snapshot |
| Chủ sở hữu | Người hoặc nhóm xác nhận quy tắc |
| Phiên bản | Phiên bản nguồn và thời điểm rà soát |

Khi yêu cầu thay đổi, rà soát các quan hệ phụ thuộc vào yêu cầu đó. Một quan hệ từng đúng có thể không còn đúng khi chính sách, miền dữ liệu hoặc cách tính thay đổi.

## 16. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Xem trực giác là quy tắc | Test báo lỗi giả hoặc chấp nhận hành vi sai | Tìm nguồn xác minh và ghi trạng thái |
| Giả định mọi phép biến đổi đều giữ nguyên kết quả | Bỏ qua tác động hợp lệ của thứ tự, thời gian hoặc trạng thái | Xác định chính xác phần đầu ra cần quan hệ |
| Không nêu tiền đề | Áp dụng quan hệ ngoài miền hợp lệ | Ghi điều kiện và ngoại lệ |
| So sánh toàn bộ đầu ra khi chỉ một phần cần bất biến | Test quá chặt và dễ lỗi giả | So sánh đúng trường hoặc ngữ nghĩa thuộc hợp đồng |
| So sánh quá ít | Lỗi dữ liệu hoặc tác dụng phụ bị bỏ sót | Bổ sung bất biến trực tiếp |
| Dùng cùng snapshot không được bảo đảm | Hai lần chạy khác dữ liệu nền | Cô lập hoặc cố định snapshot |
| Bỏ qua phân trang và xếp hạng | Quan hệ tập con bị áp dụng sai | Xác định ngữ nghĩa tập kết quả và thứ tự |
| Giả định retry luôn idempotent | Có thể tạo tác dụng phụ trùng | Kiểm tra hợp đồng và phạm vi idempotency key |
| Shrink hai đầu vào độc lập | Phản ví dụ không còn là cặp liên quan | Shrink nguồn và phép biến đổi cùng nhau |
| Sửa quan hệ sau khi test đỏ mà không điều tra | Che giấu lỗi sản phẩm | Xác minh lại tiền đề, nguồn và đầu ra trước khi đổi oracle |
| Không lưu trạng thái xác minh | Giả định có thể trở thành oracle lâu dài | Quản lý danh mục và người xác nhận |

## 17. Checklist rà soát quan hệ biến đổi

- [ ] Quan hệ có mã định danh và mục tiêu rõ.
- [ ] Đầu vào gốc và phép biến đổi được mô tả chính xác.
- [ ] Điều kiện tiền đề và miền áp dụng đã được ghi.
- [ ] Phần đầu ra cần so sánh được xác định rõ.
- [ ] Quan hệ mong đợi có nguồn căn cứ độc lập.
- [ ] Các ngoại lệ và điều kiện làm quan hệ không còn đúng đã được xem xét.
- [ ] Giả định chưa xác minh không được dùng làm oracle PASS/FAIL.
- [ ] Đã tìm phản chứng có thể làm quan hệ sai.
- [ ] Dữ liệu, snapshot, thời gian và cấu hình giữa hai lần chạy được kiểm soát.
- [ ] Generator tạo được dữ liệu biên và trường hợp rủi ro.
- [ ] Shrinker giữ quan hệ giữa đầu vào gốc và đầu vào biến đổi.
- [ ] Oracle kiểm tra đúng quan hệ và có bất biến bổ sung khi cần.
- [ ] Thất bại có thể tái tạo bằng seed, dữ liệu và phiên bản.
- [ ] Quan hệ được truy vết đến yêu cầu, chính sách hoặc bất biến.
- [ ] Quan hệ được rà soát lại khi nguồn hoặc miền dữ liệu thay đổi.

## Kết luận

Metamorphic testing giúp kiểm tra quan hệ giữa nhiều lần thực thi khi không dễ biết đầu ra đúng cho từng đầu vào. Nhưng một quan hệ chỉ có thể làm oracle khi nó được xác minh trong một miền áp dụng cụ thể. Hãy mô tả đầu vào, phép biến đổi, tiền đề, phần đầu ra cần so sánh và nguồn căn cứ; tìm phản chứng trước khi chấp nhận. Những nhận định chưa rõ cần được giữ ở trạng thái giả định và dùng cho khám phá, không dùng để kết luận sản phẩm sai. Khi quan hệ có căn cứ, dữ liệu được kiểm soát và bằng chứng được lưu, metamorphic testing trở thành cách mở rộng kiểm thử mà vẫn giữ được tính đúng đắn của kỳ vọng.
