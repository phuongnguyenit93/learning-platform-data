# Giới hạn khối lượng đăng ký của sinh viên có cảnh báo

> **Trọng tâm:** Xác định trần đăng ký theo quyết định cảnh báo, cơ sở đào tạo, chương trình của khóa và phiên bản chính sách có hiệu lực cho kỳ mục tiêu. **Nguyên tắc cốt lõi:** Tính khối lượng trên các lần đăng ký sau thay đổi và kiểm tra lại ngay khi chốt; đạt trần không thay thế kiểm tra tiên quyết, lịch học hay suất lớp.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi khi tính khối lượng.
- Xác định đúng chính sách, quyết định cảnh báo và ngoại lệ áp dụng cho một hồ sơ đào tạo cụ thể.
- Tính tổng trước/sau thao tác thêm, hủy, đổi lớp, học lại và chuyển từ danh sách chờ.
- Kiểm chứng một yêu cầu bằng chương trình áp dụng cho khóa, kết quả tiên quyết và lịch học, kể cả khi có công nhận tín chỉ hoặc phúc khảo.
- Thiết kế kết quả chấp nhận/từ chối có căn cứ và tiêu chí nghiệm thu cho hai yêu cầu tranh hạn mức hoặc tranh suất cuối.

## 1. Vấn đề nghiệp vụ cần giải quyết

Trong quản lý đào tạo từ tuyển sinh đến tốt nghiệp, cảnh báo học tập không chỉ là một thông báo về kết quả đã qua. Khi quy định của cơ sở đào tạo có yêu cầu, cảnh báo còn làm thay đổi khối lượng sinh viên được đăng ký cho kỳ tiếp theo. Mục đích nghiệp vụ là tạo một kế hoạch học tập có thể thực hiện, đồng thời giữ được quyền học lại, học cải thiện và tiếp tục tích lũy của sinh viên.

Bài học này tập trung vào câu hỏi: **với tình trạng cảnh báo đã được xác lập, sinh viên được chốt thêm bao nhiêu khối lượng trong một kỳ cụ thể?** Việc tính điểm trung bình, xác định mức cảnh báo hay ra quyết định buộc thôi học thuộc các nghiệp vụ liên quan, không được thay thế bằng phép kiểm tra giới hạn đăng ký.

Một kết quả kiểm tra đúng phải trả lời được:

- Áp dụng quy định nào của cơ sở đào tạo nào, cho đối tượng và kỳ nào?
- Mức cảnh báo nào đang có hiệu lực đối với lần đăng ký này?
- Những lần đăng ký nào đang chiếm khối lượng và được cộng bao nhiêu?
- Đề nghị thêm, bỏ hoặc đổi lớp làm tổng khối lượng thay đổi thế nào?
- Có ngoại lệ hợp lệ không, và quyết định có còn đúng tại thời điểm chốt không?

**Toàn bộ mã, số tín chỉ, ngưỡng và mốc thời gian trong bài là dữ liệu giả định để học. Không coi đây là giới hạn chung của các cơ sở đào tạo hoặc một quy định pháp luật hiện hành.**

## 2. Phân biệt đúng các đối tượng đào tạo

| Đối tượng | Ý nghĩa trong bài toán giới hạn |
|---|---|
| Học phần | Đơn vị trong chương trình đào tạo, có mã và khối lượng theo phiên bản được áp dụng. |
| Lớp học phần | Lần tổ chức giảng dạy một học phần, có lịch, giảng viên, sĩ số và kỳ mở lớp. |
| Kỳ học | Phạm vi cộng khối lượng theo quy định. Các đợt học trong cùng kỳ không tự động có hạn mức riêng. |
| Lần đăng ký | Quan hệ cụ thể giữa sinh viên và lớp học phần, có trạng thái và lịch sử xử lý. Đây là đối tượng làm phát sinh hoặc giải phóng khối lượng đăng ký. |
| Lần thi | Một cơ hội đánh giá gắn với việc học hoặc điều kiện dự thi. Đăng ký thi lại không tự động là đăng ký học lại. |
| Tín chỉ tích lũy | Khối lượng được công nhận hoàn thành theo quy tắc của chương trình. Không đồng nhất với khối lượng đang đăng ký trong kỳ. |
| Quyết định cảnh báo | Kết quả xác lập tình trạng học tập, có cơ sở ban hành, mức, kỳ xét, kỳ áp dụng, hiệu lực và lịch sử sửa đổi. |
| Chính sách giới hạn | Bộ quy tắc xác định trần khối lượng, cách cộng khối lượng, thời điểm kiểm tra và thẩm quyền cho phép ngoại lệ. |

Ví dụ, sinh viên đã học một học phần 4 tín chỉ nhưng chưa đạt. Sang kỳ sau, sinh viên đăng ký học lại một lớp học phần của môn đó. Lần đăng ký mới chiếm 4 tín chỉ của kỳ mới, dù chưa làm tăng tín chỉ tích lũy. Nếu sinh viên chỉ đăng ký một lần thi lại theo điều kiện được cho phép mà không đăng ký học lại, không cộng thêm 4 tín chỉ đăng ký học chỉ vì có thêm lần thi.

Ngược lại, đổi từ lớp buổi sáng sang lớp buổi chiều của cùng một học phần không được tạo ra hai lần học đang có hiệu lực một cách vô ý. Phải xác định đây là đổi lớp, đăng ký thêm một học phần khác, hay dữ liệu trùng.

## 3. Gắn giới hạn với cơ sở đào tạo và phiên bản chính sách

### 3.1. Không dùng một con số chung cho mọi sinh viên

Con số như “12 tín chỉ” chỉ có ý nghĩa khi đi cùng phạm vi và căn cứ áp dụng. Một cấu hình đầy đủ có thể phải phân biệt:

- Cơ sở đào tạo ban hành quy định; cơ sở hoặc phân hiệu thực hiện nếu có phạm vi riêng.
- Trình độ, hình thức đào tạo, chương trình và nhóm khóa tuyển sinh.
- Kỳ mục tiêu, loại kỳ và các đợt đăng ký thuộc kỳ đó.
- Mức cảnh báo và điều kiện chuyển tiếp giữa các phiên bản quy định.
- Đơn vị tính, cách làm tròn nếu có và các loại học phần được đưa vào tổng.
- Thẩm quyền duyệt vượt trần, mức được duyệt và phạm vi ngoại lệ.

Không mặc định mọi phân hiệu có quy định riêng. Nếu cơ sở đào tạo dùng chung một chính sách, phải kế thừa đúng chính sách chung thay vì nhân bản thành các ngưỡng độc lập.

Việc chọn phiên bản cũng không chỉ dựa vào “ngày hôm nay”. Chính sách có thể quy định áp dụng cho kỳ bắt đầu từ một thời điểm, cho một khóa tuyển sinh, hoặc cho các lần đăng ký được chốt sau ngày hiệu lực. Những cách áp dụng này phải được mô tả rõ và không được thay thế cho nhau.

### 3.2. Bộ chính sách giả định dùng xuyên suốt bài

Cơ sở đào tạo giả định **CS-A** áp dụng chính sách **CS-A/KL-2027.1** cho nhóm chương trình đại học tín chỉ thuộc phạm vi đã công bố, trong kỳ **HK1-2027**.

| Thành phần | Quy tắc giả định |
|---|---|
| Đơn vị giới hạn | Tín chỉ đăng ký học trong toàn kỳ HK1-2027. |
| Sinh viên không có cảnh báo áp dụng cho kỳ này | Tối đa 18 tín chỉ. |
| Cảnh báo mức 1 | Tối đa 12 tín chỉ. |
| Cảnh báo mức 2 | Tối đa 9 tín chỉ. |
| Nguồn tình trạng cảnh báo | Quyết định cảnh báo đã ban hành, có hiệu lực cho HK1-2027, tại mốc xác lập 15/08/2027. |
| Hiệu chỉnh sau mốc xác lập | Chỉ thay đổi căn cứ khi có quyết định hiệu chỉnh hợp lệ cho cùng kỳ áp dụng; phải rà soát các đăng ký bị ảnh hưởng. |
| Học lại, học cải thiện | Cộng khối lượng của lần đăng ký hiện tại như các lớp khác. |
| Chờ lớp, yêu cầu duyệt vượt trần chưa được chốt | Chưa chiếm khối lượng chính thức; phải kiểm tra lại khi chuyển thành đăng ký được xác nhận. |
| Học phần không tính vào điểm trung bình nhưng có tín chỉ đăng ký | Vẫn cộng, trừ khi chính sách có điều khoản loại trừ cụ thể. |
| Học phần không có tín chỉ | Không làm tăng tổng tín chỉ; nếu có giới hạn giờ học riêng thì kiểm tra riêng. |
| Hủy hợp lệ trong đợt điều chỉnh | Giải phóng khối lượng khi việc hủy có hiệu lực. |
| Rút học phần sau mốc điều chỉnh | Trong ví dụ này, không giải phóng khối lượng dùng cho trần của kỳ. Đây là quy tắc riêng của chính sách giả định. |
| Khối lượng tối thiểu | Không áp dụng ngưỡng đăng ký tối thiểu thông thường cho nhóm đang bị giới hạn do cảnh báo trong ví dụ này. |
| Ngoại lệ | Quyết định của người có thẩm quyền phải nêu sinh viên, kỳ, phiên bản chính sách và trần được phép. |

Các quy tắc về rút học phần hoặc học phần đặc biệt có thể khác ở một cơ sở khác. Vì vậy, không suy diễn cách cộng khối lượng chỉ từ ký hiệu điểm hoặc tên trạng thái hiển thị trên màn hình.

Nếu không tìm được chính sách phù hợp, hoặc có hai phiên bản cùng được đánh dấu áp dụng nhưng không có quy tắc ưu tiên, kết quả phải là **chưa đủ căn cứ để quyết định**. Không tự lấy ngưỡng cao hơn, thấp hơn hoặc phiên bản có số lớn hơn.

### 3.3. Chương trình áp dụng cho khóa là căn cứ khác với trần đăng ký

Trong sản phẩm mẫu, hồ sơ của SV024 thuộc chương trình giả định **CS-A/CNTT-K2025/v1**. Phiên bản này xác định số tín chỉ của học phần D là 4 và yêu cầu hoàn thành học phần T trước khi đăng ký D. Chính sách **CS-A/KL-2027.1** xác định trần đăng ký; không lấy quy tắc tiên quyết của chương trình khóa 2027 thay cho chương trình khóa 2025 chỉ vì lớp D01 mở trong năm 2027.

Quyết định công nhận tín chỉ **CN-T-01** của SV024, nếu hợp lệ và được chương trình K2025/v1 chấp nhận tương đương T, có thể làm đạt điều kiện tiên quyết. Quyết định này không tự tạo lần đăng ký học trong HK1-2027, nên không tự cộng số tín chỉ được công nhận vào tổng đăng ký kỳ này. Ngược lại, lần đăng ký học lại B02 vẫn chiếm 4 tín chỉ dù cách thay thế điểm cũ được xử lý riêng.

Đơn phúc khảo đang chờ không phải kết quả học phần đã sửa. Chỉ dùng kết quả được công bố có hiệu lực và quy tắc công nhận/tiên quyết đúng phiên bản; nếu phúc khảo dẫn đến hiệu chỉnh cảnh báo, cần có căn cứ hiệu chỉnh hợp lệ như mục 4. Một thay đổi có thể tác động tiên quyết, trần hoặc cả hai, nhưng không được suy ra tác động còn lại khi chưa có quyết định tương ứng.

## 4. Xác định tình trạng cảnh báo dùng khi đăng ký

Một sinh viên có thể có nhiều quyết định cảnh báo qua các kỳ. Không lấy “bản ghi cảnh báo mới nhất” nếu bản ghi đó không áp dụng cho kỳ đăng ký đang xét.

Cần đi theo chuỗi xác định:

1. Xác định cơ sở quản lý hồ sơ đào tạo và kỳ đăng ký mục tiêu.
2. Chọn chính sách có phạm vi phù hợp, gồm điều khoản chuyển tiếp nếu có.
3. Xác định mốc hoặc sự kiện mà chính sách dùng để chốt tình trạng cảnh báo.
4. Lấy quyết định đã ban hành, còn hiệu lực và áp dụng cho kỳ mục tiêu.
5. Kiểm tra quyết định bị thay thế, thu hồi hoặc hiệu chỉnh trước khi suy ra mức giới hạn.
6. Ghi lại căn cứ đã dùng cho kết quả kiểm tra.

Phải phân biệt ba tình huống:

| Tình huống | Cách hiểu |
|---|---|
| Có kết luận hợp lệ rằng sinh viên không thuộc diện cảnh báo cho kỳ này | Dùng nhóm không cảnh báo theo chính sách. |
| Có cảnh báo đã ban hành và áp dụng cho kỳ này | Dùng mức tương ứng. |
| Chưa có dữ liệu hoặc quyết định chưa hoàn tất | Chưa xác định được nhóm áp dụng; không coi là không cảnh báo. |

Trong chính sách giả định, kết quả dự báo từ điểm tạm tính không tự động thay thế quyết định cảnh báo đã ban hành. Có thể dùng nó để tư vấn kế hoạch học, nhưng không âm thầm hạ hoặc nâng trần.

Nếu điểm được sửa làm cơ quan có thẩm quyền hiệu chỉnh quyết định từ mức 1 xuống không cảnh báo, cần đánh giá lại các yêu cầu đã bị từ chối nếu quy trình cho phép. Việc tăng trần không tự động đăng ký thêm lớp cho sinh viên.

Nếu hiệu chỉnh làm trần giảm từ 12 xuống 9 khi sinh viên đã có 11 tín chỉ, hồ sơ chuyển sang diện cần xử lý theo quy định chuyển tiếp. Không tự ý hủy một lớp ngẫu nhiên để ép tổng xuống 9. Cần xác định phương án giữ nguyên, điều chỉnh có tư vấn, hoặc duyệt ngoại lệ theo đúng thẩm quyền.

## 5. Tính khối lượng trước và sau yêu cầu

### 5.1. Tính theo lần đăng ký đang có hiệu lực

Gọi:

- **R** là tập các lần đăng ký của sinh viên thuộc phạm vi kỳ cần kiểm tra.
- **q(r)** là khối lượng tính giới hạn của lần đăng ký r theo chính sách và phiên bản học phần áp dụng.
- **a(r)** bằng 1 nếu lần đăng ký r phải được cộng vào trần ở thời điểm kiểm tra, bằng 0 nếu không.
- **L hiện tại** là tổng q(r) × a(r) trên tập R.
- **L sau** là tổng khối lượng của trạng thái đăng ký dự kiến sau toàn bộ thay đổi.
- **C áp dụng** là trần theo cảnh báo, hoặc trần thay thế từ ngoại lệ hợp lệ.

Điều kiện về khối lượng:

> L sau ≤ C áp dụng.

Đây chỉ là điều kiện về trần. Sinh viên vẫn phải đáp ứng điều kiện tiên quyết, lịch học, thời hạn đăng ký, sĩ số lớp và các điều kiện học vụ khác. Đủ trần không đồng nghĩa với được đăng ký.

Với một giao dịch đổi lớp hoặc thay thế nhiều lần đăng ký:

> L sau = L hiện tại − khối lượng thực sự được giải phóng + khối lượng mới thực sự chiếm chỗ.

Không trừ một lần đăng ký chỉ vì sinh viên đã gửi yêu cầu hủy. Chỉ trừ khi việc hủy sẽ có hiệu lực trong cùng giao dịch hoặc đã được xác nhận hợp lệ.

### 5.2. Bảng trạng thái tính khối lượng

Theo CS-A/KL-2027.1:

| Trạng thái nghiệp vụ | Cộng vào L hiện tại? | Lưu ý |
|---|---:|---|
| Đăng ký đã xác nhận | Có | Kể cả học lại hoặc học cải thiện. |
| Đang học từ đăng ký đã xác nhận | Có | Không giải phóng trần chỉ vì đã qua một đợt đăng ký. |
| Chờ lớp | Không | Khi có chỗ phải kiểm tra lại, không coi lần xếp hàng là quyền được vượt trần. |
| Đề nghị ngoại lệ đang chờ duyệt | Không | Phê duyệt chưa đồng nghĩa đăng ký thành công. |
| Hủy đã có hiệu lực trong đợt điều chỉnh | Không | Lưu lịch sử lần đăng ký, không xóa dấu vết để tính lại. |
| Rút học phần muộn thuộc điều khoản không giải phóng trần | Có | Không nhầm với hủy trong đợt điều chỉnh. |
| Đề nghị bị từ chối hoặc hết hiệu lực trước khi chốt | Không | Không tạo khối lượng chính thức. |
| Chỉ có một lần thi bổ sung, không đăng ký học mới | Không phát sinh thêm | Không lấy số lần thi để nhân số tín chỉ. |

Nếu cơ sở có trạng thái giữ chỗ tạm thời và đồng thời giữ hạn mức, phải mô hình hóa rõ phần khối lượng đang được giữ, thời điểm hết hạn và cách chống tính hai lần khi chuyển sang xác nhận. Ví dụ trong bài không giữ hạn mức cho hàng chờ hay đề nghị ngoại lệ.

### 5.3. Không trộn các loại khối lượng

Một học phần có thể đồng thời có tín chỉ, giờ thực hành và thời lượng thực tập. Không cộng “3 tín chỉ + 45 giờ” thành một tổng. Nếu chính sách giới hạn cả tín chỉ và giờ tiếp xúc trong tuần, đây là hai điều kiện phải kiểm tra riêng.

Cũng không thay số tín chỉ đăng ký bằng số tín chỉ còn thiếu để tốt nghiệp. Một học phần học cải thiện có thể không làm tăng số tín chỉ tích lũy nhưng vẫn chiếm toàn bộ khối lượng đăng ký của kỳ hiện tại.

Khi số tín chỉ của học phần đã đổi theo phiên bản chương trình, lấy khối lượng có căn cứ của lần đăng ký đang xét. Không dùng danh mục học phần hiện tại để sửa ngược tất cả tổng của các kỳ cũ.

## 6. Sản phẩm mẫu: tính và chốt khối lượng cho SV024

Sinh viên giả định **SV024** thuộc CS-A, bị cảnh báo mức 1 áp dụng cho HK1-2027. Chưa có ngoại lệ nên C áp dụng = 12 tín chỉ.

| Mã lần đăng ký | Học phần và lớp học phần | Trạng thái | Tín chỉ được cộng |
|---|---|---|---:|
| E01 | Học phần A, lớp A01 | Đã xác nhận | 3 |
| E02 | Học phần B, lớp B02, học lại | Đã xác nhận | 4 |
| E03 | Học phần C, lớp C01 | Đã xác nhận | 2 |
| E04 | Học phần E, lớp E01 | Chờ lớp | 0, khối lượng lớp là 3 |
| **Tổng** | | | **9** |

Các ca dưới đây độc lập, đều bắt đầu từ bảng trên; không cộng dồn kết quả của ca trước vào ca sau.

| Yêu cầu | L sau | Quyết định về giới hạn |
|---|---:|---|
| Thêm học phần D, lớp D01, 4 tín chỉ | 9 + 4 = 13 | Từ chối chốt vì vượt 1 tín chỉ; có thể chuyển quy trình xin ngoại lệ nếu được phép. |
| Thêm học phần F, lớp F01, 3 tín chỉ | 9 + 3 = 12 | Đạt điều kiện khối lượng; còn kiểm tra các điều kiện đăng ký khác. |
| Hủy E01 có hiệu lực và thêm D01 trong một giao dịch | 9 − 3 + 4 = 10 | Đạt điều kiện khối lượng nếu cả hai thay đổi thành công cùng nhau. |
| Xác nhận E04 khi có chỗ | 9 + 3 = 12 | Đạt điều kiện khối lượng tại thời điểm hiện tại. |
| Đăng ký thêm một lần thi của học phần B, không đăng ký học lại mới | 9 | Không phát sinh khối lượng học mới; điều kiện dự thi được xét riêng. |
| Gửi lại đúng yêu cầu đã tạo E03 do thao tác lặp | 9 | Trả lại kết quả đã xử lý; không tạo thêm lần đăng ký để cộng thành 11. |

### 6.1. Hủy và thêm phải xét như một phương án thống nhất

Nếu nghiệp vụ cho phép đổi từ E01 sang D01 theo một phương án gắn kết, phải kiểm tra trạng thái sau đổi là 10 tín chỉ, thay vì từ chối vì nhìn thấy 13 ở bước thêm tạm.

Tuy nhiên, không được công bố đổi thành công khi mới hủy E01 nhưng thêm D01 thất bại vì hết chỗ. Có thể thực hiện thay thế đồng thời, hoặc giữ nguyên đăng ký cũ cho đến khi phương án mới chắc chắn được xác nhận. Nếu quy trình chỉ hỗ trợ hai giao dịch độc lập, phải cho sinh viên biết nguy cơ mất chỗ; không trình bày nó như một thao tác đổi lớp bảo đảm.

### 6.2. Hai yêu cầu cùng lúc

Vẫn từ L hiện tại = 9, sinh viên gửi một yêu cầu thêm 2 tín chỉ và một yêu cầu thêm 3 tín chỉ từ hai phiên làm việc.

- Nếu cả hai cùng chỉ nhìn tổng 9, từng yêu cầu đều tưởng mình hợp lệ.
- Nếu cùng được chốt, tổng sẽ là 14, vượt trần 12.
- Tại thời điểm xác nhận, phải bảo đảm chỉ một yêu cầu dùng được phần hạn mức còn lại trước.
- Nếu yêu cầu 2 tín chỉ chốt trước, tổng lên 11; yêu cầu 3 tín chỉ sau đó bị từ chối vì tổng dự kiến là 14.
- Nếu yêu cầu 3 tín chỉ chốt trước, tổng lên 12; yêu cầu 2 tín chỉ sau đó bị từ chối vì tổng dự kiến cũng là 14.

Việc sinh viên từng nhìn thấy “còn 3 tín chỉ” không phải cam kết giữ hạn mức. Kết quả hiển thị trước chỉ là tạm tính nếu chưa có cơ chế giữ hợp lệ.

### 6.3. Kịch bản đầu-cuối và bộ tiêu chí chấp nhận hoàn chỉnh

**Đầu vào bổ sung của nhánh này:** SV024 có hồ sơ CS-A/CNTT-K2025/v1, các đăng ký E01–E04 như bảng trên và yêu cầu **YC-D01** thêm D01, 4 tín chỉ. Quyết định cảnh báo **CB-024-01** xác lập mức 1 cho HK1-2027. CN-T-01 đã có hiệu lực, được chương trình K2025/v1 chấp nhận tương đương T. D01 còn một suất, lịch D01 không trùng E01–E03; đợt đăng ký và ý định đăng ký của sinh viên còn hiệu lực. Các mã quyết định và điều kiện này đều là giả định học tập.

Quy trình bắt đầu bằng yêu cầu của sinh viên, kết thúc bằng kết quả chốt và hồ sơ giải thích được. Các bước trong bảng sau nối tiếp nhau, khác với các ca độc lập ở bảng ví dụ ban đầu:

| Bước | Dữ kiện và phép kiểm | Kết quả nghiệp vụ, đầu ra lưu lại |
|---|---|---|
| 1. Tiếp nhận YC-D01 | L = 9, D01 = 4, C = 12; L sau = 13 | Từ chối chốt vì vượt 1; không tạo E05, không chiếm suất. Lưu CB-024-01, CS-A/KL-2027.1, chương trình K2025/v1 và phép tính 9 + 4 > 12. |
| 2. Xét đề nghị ngoại lệ | Người có thẩm quyền duyệt EX-07: SV024, HK1-2027, chính sách CS-A/KL-2027.1, trần thay thế 14, còn thời hạn sử dụng | Có căn cứ kiểm tra lại YC-D01 nếu yêu cầu vẫn hiệu lực; chưa tự đăng ký. L vẫn là 9. |
| 3. Kiểm tra và chốt lại | L mới nhất vẫn 9; 9 + 4 = 13 ≤ 14; CN-T-01 đáp ứng tiên quyết T; không trùng lịch; D01 vẫn còn một suất | Xác nhận lần đăng ký mới E05 gắn YC-D01 và D01. L thành 13, suất D01 còn 0. Ghi kết quả chốt, khối lượng từng lần, EX-07 và các căn cứ kiểm tra. |
| 4. Xét E04 khi lớp có chỗ | Sau bước 3, L = 13; E04 cần 3; 13 + 3 = 16 > 14 | Không chuyển E04 thành xác nhận, L giữ 13. Ghi lý do vượt 2 tín chỉ và xử lý vị trí chờ theo quy tắc hàng chờ của CS-A, không xem vị trí chờ là quyền vượt trần. |
| 5. Trả kết quả và lưu hồ sơ | E01–E03, E05 đã xác nhận; E04 chưa xác nhận | Thông báo YC-D01 thành công với tổng 13/14, riêng E04 chưa thành công. Lưu lịch sử từ chối ban đầu và kết quả sau ngoại lệ, không ghi đè quyết định cũ. |

**Bộ tiêu chí chấp nhận để bàn giao nghiệp vụ:**

| Mã | Given — Khi đã có | When — Khi xảy ra | Then — Kết quả phải có |
|---|---|---|---|
| AC-01 | CB-024-01 mức 1; L = 9; chưa có ngoại lệ | YC-D01 được xét với 4 tín chỉ | Từ chối chốt ở tổng 13/12; không thay danh sách đăng ký hoặc suất lớp. |
| AC-02 | EX-07 hợp lệ, L = 9; tiên quyết, lịch, thời hạn đều đạt; còn một suất | YC-D01 được kiểm tra lại và chốt | Có đúng một E05, tổng 13/14 và suất còn 0; trả lại kết quả E05 nếu gửi lại cùng yêu cầu, không cộng thêm 4. |
| AC-03 | Một người khác đã lấy suất cuối trước khi YC-D01 chốt | YC-D01 đến bước xác nhận | Không tạo E05; L vẫn 9, dù trần 14 đủ. Chỉ đưa vào hàng chờ nếu quy trình và lựa chọn của sinh viên cho phép. |
| AC-04 | E05 đã xác nhận; L = 13; EX-07 còn hiệu lực | E04 được xét chuyển từ chờ sang xác nhận | Chặn ở 16/14, không giữ chỗ lớp bằng một đăng ký vượt trần. |
| AC-05 | Có đơn phúc khảo T nhưng chưa có kết quả hợp lệ, đồng thời không có CN-T-01 hoặc căn cứ đạt T khác | Sinh viên đề nghị chốt D01 | Không coi tiên quyết đã đạt chỉ vì đang phúc khảo; đủ trần không cho phép bỏ qua điều kiện học phần. |
| AC-06 | Có CN-T-01 nhưng áp dụng cho hồ sơ/chương trình khác, chưa được K2025/v1 chấp nhận | Kiểm tra tiên quyết của SV024 | Không dùng quyết định ngoài phạm vi; trả rõ căn cứ còn thiếu và không cộng tín chỉ công nhận thành khối lượng đăng ký HK1-2027. |

**Vì sao chọn thiết kế này:**

1. **Tách đạt trần với đăng ký thành công:** Giữ được kết quả đúng khi sinh viên đủ hạn mức nhưng không lấy được suất cuối; ngoại lệ chỉ thay trần, không cấp chỗ học.
2. **Gắn đầu ra với mã lần đăng ký và mã yêu cầu:** E05 chỉ hình thành khi chốt thành công, nên thao tác gửi lặp không nhân đôi tải học; hàng chờ vẫn tách khỏi đăng ký chính thức.
3. **Chốt trên trạng thái mới nhất:** Cả hạn mức của SV024 và suất chung của D01 đều phải được bảo đảm khi xác nhận. Hai người không thể cùng nhận một suất cuối, cũng như hai yêu cầu của SV024 không thể cùng tiêu phần trần còn lại.
4. **Lưu từng căn cứ đúng phạm vi:** Chương trình K2025/v1 giải thích tiên quyết và tín chỉ; CB-024-01 cùng CS-A/KL-2027.1 giải thích trần; CN-T-01 giải thích công nhận; EX-07 giải thích ngoại lệ. Phúc khảo chưa có kết quả không được âm thầm thay một trong các căn cứ đó.

Nhánh hết suất trong AC-03 là phương án thay thế bước 3: nếu xảy ra, không tiếp tục dùng tổng 13 của nhánh thành công. Mỗi nhánh phải tính từ kết quả chốt thực tế, không cộng dồn các khả năng loại trừ nhau.

## 7. Ngoại lệ vượt trần và các giới hạn của phê duyệt

Ngoại lệ là một quyết định học vụ có phạm vi, không phải nút bỏ qua mọi kiểm tra.

Một quyết định tối thiểu cần xác định:

- Sinh viên, hồ sơ đào tạo và kỳ được áp dụng.
- Chính sách gốc và lý do cần ngoại lệ.
- Trần được phép sau phê duyệt hoặc chính xác các lần đăng ký được cho phép.
- Thời hạn sử dụng và điều kiện tiếp tục hiệu lực.
- Người hoặc cấp có thẩm quyền; thời điểm phê duyệt.
- Quy tắc xử lý khi thay đổi mức cảnh báo, thay đổi đăng ký, hết hiệu lực hoặc bị thu hồi.

Ví dụ, SV024 được duyệt ngoại lệ **EX-07** nâng trần của HK1-2027 từ 12 lên **14 tín chỉ**. Đây là trần thay thế, không phải cộng thêm 14 vào trần cũ và cũng không phải tự động đăng ký bất kỳ lớp nào.

Từ tổng ban đầu 9:

- Thêm D01 có 4 tín chỉ tạo tổng 13, đạt trần ngoại lệ 14.
- Nếu sau đó muốn xác nhận thêm E04 có 3 tín chỉ, tổng dự kiến là 16, vẫn bị chặn.
- Quyết định này không áp dụng cho kỳ sau, sinh viên khác hoặc một hồ sơ đào tạo khác của cùng người.

Nếu có nhiều ngoại lệ, phải áp dụng quy tắc hợp nhất hoặc ưu tiên đã được cơ sở quy định. Không tự cộng các mức tăng, tự chọn mức cao nhất, hoặc dùng quyết định đã hết hạn.

Phải phân biệt **thời hạn được sử dụng phê duyệt để chốt đăng ký** với **thời hạn được duy trì các đăng ký đã chốt**. Một phê duyệt hết hạn sử dụng không nhất thiết làm các đăng ký hợp lệ trước đó bị hủy. Nếu quyết định bị thu hồi, hồ sơ cần được đánh giá theo điều khoản thu hồi và chuyển tiếp, không xử lý bằng cách xóa đăng ký tự động.

Cố vấn học tập có thể đề xuất kế hoạch giảm tải hoặc đề nghị ngoại lệ. Quyền tư vấn không mặc nhiên bao gồm quyền ký duyệt vượt trần.

## 8. Những điểm kiểm tra trong vòng đời đăng ký

### 8.1. Khi lập kế hoạch

Có thể cho sinh viên xem tổng dự kiến, trần dự kiến và cảnh báo thiếu căn cứ. Kế hoạch chưa xác nhận không được tính là kết quả đăng ký chính thức.

Nếu quyết định cảnh báo chưa hoàn tất, phải thể hiện rõ “trần chưa được xác lập”, thay vì hiển thị một con số có vẻ chắc chắn.

### 8.2. Khi chốt đăng ký

Đánh giá lại chính sách, cảnh báo, ngoại lệ và tổng khối lượng trên trạng thái có hiệu lực mới nhất. Việc kiểm tra và chốt phải bảo đảm không có hai yêu cầu cùng dùng một phần hạn mức còn lại.

Kết quả có thể là:

| Kết quả | Ý nghĩa |
|---|---|
| Đạt kiểm tra khối lượng | Chưa vượt trần; các kiểm tra khác vẫn có thể ngăn đăng ký. |
| Vượt trần | Có đủ căn cứ để xác định tổng dự kiến lớn hơn mức cho phép. |
| Cần xử lý ngoại lệ | Chính sách cho phép đề nghị nhưng chưa có phê duyệt dùng được; chưa chốt đăng ký. |
| Chưa đủ căn cứ | Thiếu hoặc xung đột chính sách, quyết định cảnh báo hay khối lượng; không giả lập thành kết quả đạt. |

### Sơ đồ quyết định tại thời điểm chốt

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu cho hồ sơ và kỳ mục tiêu"] --> B["Chọn chính sách và chương trình của khóa"]
    B --> C{"Đủ căn cứ cảnh báo và ngoại lệ?"}
    C -->|Không| D["Trả chưa đủ căn cứ, không chốt"]
    C -->|Có| E["Tính tổng sau toàn bộ thay đổi trên dữ liệu mới nhất"]
    E --> F{"Thao tác thêm hoặc đổi có đạt trần?"}
    F -->|Không| G["Từ chối hoặc chuyển đề nghị ngoại lệ, chưa đăng ký"]
    F -->|Có| H["Kiểm tra tiên quyết, lịch học và thời hạn"]
    H --> I{"Các điều kiện khác đã đạt?"}
    I -->|Không| J["Trả lý do chưa đạt, giữ trạng thái hợp lệ trước đó"]
    I -->|Có| K{"Còn suất và hạn mức khi xác nhận?"}
    K -->|Không| L["Không chốt; xét hàng chờ theo chính sách"]
    K -->|Có| M["Chốt thay đổi, ghi lần đăng ký và cập nhật suất"]
    M --> N["Lưu căn cứ, tổng trước sau và trả kết quả"]
```

Sơ đồ mô tả nhánh thêm/đổi đăng ký. Yêu cầu hủy để giảm tải khi đang vượt trần phải đi theo quy trình khắc phục ở mục lỗi thường gặp, không bị buộc đạt trần trước khi được hủy. Nếu dữ liệu thay đổi trong lúc chốt, đánh giá lại từ trạng thái mới; không tái sử dụng kết quả tạm tính.

### 8.3. Khi có thay đổi sau đăng ký

Các sự kiện cần rà soát có thể gồm hiệu chỉnh quyết định cảnh báo, thu hồi ngoại lệ, thay đổi học phần/lớp theo phương án được duyệt hoặc đính chính dữ liệu đăng ký.

Rà soát cần lưu cả kết quả trước và sau, sinh viên nào bị ảnh hưởng và căn cứ xử lý. Một lần kiểm tra mới không được ghi đè làm mất quyết định đã dùng tại thời điểm đăng ký ban đầu.

Thay đổi chính sách cũng phải tuân thủ phạm vi hiệu lực đã công bố. Không áp một phiên bản mới cho đăng ký cũ chỉ vì hệ thống vừa cập nhật cấu hình.

## 9. Giải thích kết quả và lưu bằng chứng nghiệp vụ

Thông báo “Không đủ điều kiện” quá chung để sinh viên biết phải làm gì. Kết quả vượt trần nên trình bày được một phép tính ngắn, ví dụ:

> HK1-2027: bạn đang có 9 tín chỉ tính vào giới hạn. Lớp D01 thêm 4 tín chỉ, tổng dự kiến là 13. Mức tối đa đang áp dụng là 12 tín chỉ theo cảnh báo mức 1 và chính sách CS-A/KL-2027.1. Đăng ký chưa được xác nhận. Bạn có thể điều chỉnh khối lượng hoặc gửi đề nghị ngoại lệ theo quy trình của cơ sở.

Không thông báo rằng “được đăng ký tối đa 3 tín chỉ nữa” như một bảo đảm có lớp phù hợp. Một lớp 4 tín chỉ vẫn không vừa hạn mức, dù chỉ thiếu 1 tín chỉ; cũng không được chia nhỏ tín chỉ của một lớp trừ khi cấu trúc đào tạo thực sự cho phép.

Hồ sơ kiểm tra cần đủ để giải thích lại quyết định:

| Nhóm bằng chứng | Nội dung cần giữ |
|---|---|
| Đối tượng | Sinh viên, hồ sơ đào tạo, cơ sở quản lý, chương trình, kỳ mục tiêu. |
| Căn cứ cảnh báo | Mã quyết định, mức, kỳ áp dụng, phiên bản hoặc quyết định hiệu chỉnh. |
| Căn cứ chính sách | Mã và phiên bản chính sách, phạm vi áp dụng, điều khoản giới hạn và cách cộng. |
| Khối lượng | Các mã lần đăng ký được cộng, số tín chỉ từng lần, tổng trước và trạng thái dự kiến sau thay đổi. |
| Ngoại lệ | Quyết định dùng để thay trần, phạm vi, thời hạn và người phê duyệt. |
| Kết quả | Trần áp dụng, tổng dự kiến, phần vượt nếu có, thời điểm kiểm tra và kết quả chốt thực tế. |

Chỉ những người có nhiệm vụ học vụ phù hợp mới cần xem chi tiết cảnh báo. Khi vận hành lớp học phần, không công khai danh sách sinh viên bị cảnh báo chỉ để giải thích vì sao một số người không đăng ký được.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách phân tích đúng |
|---|---|---|
| Gán trần cố định cho nhãn “có cảnh báo” | Bỏ qua mức, đối tượng, kỳ áp dụng và chính sách chuyển tiếp. | Sai: mọi cảnh báo đều 12. Đúng: tra phạm vi và mức theo CS-A/KL-2027.1; mức 2 của kỳ này là 9, không phải 12. |
| Không có bản ghi cảnh báo nên coi là bình thường | Cho đăng ký vượt mức khi dữ liệu chưa hoàn tất. | Tách kết luận không cảnh báo với chưa xác định; thiếu kết luận thì trả “chưa đủ căn cứ”, không tự gán trần 18. |
| Cộng tín chỉ tích lũy vào khối lượng đăng ký | Chặn sinh viên vì kết quả của các kỳ trước. | Chỉ cộng lần đăng ký thuộc kỳ; ví dụ 40 tín chỉ đã tích lũy và 9 đang đăng ký không tạo L = 49. CN-T-01 không tạo lần đăng ký mới. |
| Bỏ học lại hoặc học cải thiện ra khỏi tổng | Làm nhẹ sai khối lượng thực học của kỳ. | Giữ 4 tín chỉ của E02 trong L = 9; không giảm L còn 5 chỉ vì B02 là học lại. |
| Đếm số lần thi hoặc số lần bấm đăng ký | Nhân khối lượng một cách giả tạo. | Lần thi lại B không cộng thêm 4; gửi lặp YC-D01 trả cùng E05 nếu đã thành công, không tạo E06 trùng. |
| Hàng chờ được kiểm tra một lần rồi xác nhận thẳng | Có thể vượt trần sau khi sinh viên thêm lớp khác. | Trước khi xác nhận E04 tính lại tổng mới nhất; sau E05 là 13 + 3 = 16 nên chặn dù E04 từng đạt ở tổng 9 + 3 = 12. |
| Mỗi đợt học được dùng toàn bộ trần riêng | Vượt trần toàn kỳ khi cộng các đợt. | Nếu trần toàn kỳ là 12, đợt 1 đã 8 và đợt 2 muốn 6 thì xét tổng 14, không xét riêng 6 ≤ 12. |
| Từ chối mọi thay đổi khi tổng hiện tại đã vượt trần | Có thể chặn cả việc hủy giúp giảm tải. | Phân loại yêu cầu giảm tải; từ 11 với trần 9, hủy hợp lệ 3 đưa về 8 phải được xét theo quy trình khắc phục, không chặn do trạng thái ban đầu. |
| Đổi chính sách làm thay đổi ngược lịch sử | Không giải trình được vì sao đăng ký từng được chấp thuận. | Lưu phiên bản đã dùng trong từng quyết định, tạo đánh giá lại riêng khi có hiệu chỉnh; không ghi đè trần 12 trước đây bằng 9 mới. |

Đặc biệt, khi sinh viên đang có 11 tín chỉ nhưng trần mới hợp lệ là 9, yêu cầu hủy 3 tín chỉ đưa tổng về 8 là một hành động khắc phục. Không nên bị chặn chỉ vì trạng thái trước yêu cầu đang vi phạm.

## Bài thực hành

### Dữ liệu chung của sáu bài độc lập

Vẫn dùng chính sách CS-A/KL-2027.1. Một sinh viên khác là **SV031** có cảnh báo mức 2 áp dụng cho HK1-2027, không có ngoại lệ. Trần là 9 tín chỉ.

Đăng ký hiện tại gồm:

- G01: lớp học phần M, 3 tín chỉ, đã xác nhận.
- G02: lớp học phần N, 4 tín chỉ, học lại, đã xác nhận.
- G03: lớp học phần P, 2 tín chỉ, chờ lớp.

Mỗi bài sau bắt đầu lại từ dữ liệu trên; không lấy tổng hoặc trạng thái của bài trước. Với các bài chỉ hỏi về trần, giả định những điều kiện đăng ký khác đã đạt trừ khi đề nêu khác.

1. **Phân loại lần thi:** SV031 có thêm một lần thi lại N nhưng không đăng ký học mới. Liệt kê các lần đăng ký tính vào L, tính L sau và nêu một dữ kiện phải kiểm tra riêng trước khi cho thi.
2. **Tính tải từ danh sách chờ:** G03 có chỗ và được đề nghị xác nhận. Lập phép tính tổng hiện tại, tổng sau và kết luận đạt/không đạt trần; nêu trạng thái G03 nếu chốt thành công.
3. **Thêm vượt ngưỡng:** SV031 muốn thêm lớp Q, 3 tín chỉ, chưa có ngoại lệ. Viết thông báo từ chối gồm phép tính, trần, phần vượt và trạng thái yêu cầu; không dùng câu chung “không đủ điều kiện”.
4. **Thay thế có điều kiện:** Phương án thay G01 bằng Q, 3 tín chỉ, yêu cầu hủy và thêm cùng có hiệu lực. Q còn một suất. Tính L sau và viết hai kết quả cho trường hợp lấy được suất hoặc người khác lấy suất trước; phương án phải giữ G01 nếu không chốt được Q.
5. **Rút muộn và tranh hạn mức:** G01 đã rút muộn theo điều khoản không giải phóng trần. Đồng thời, có yêu cầu xác nhận G03, 2 tín chỉ, và yêu cầu thêm Q2, 1 tín chỉ, từ hai phiên. Tính L sau rút; lập kết quả cho mỗi thứ tự chốt và chỉ ra vì sao không được chốt cả hai. Giả định các lớp còn chỗ, các điều kiện khác đều đạt, không có giữ hạn mức trước.
6. **Thiết kế đánh giá lại:** Có quyết định hiệu chỉnh hợp lệ đổi SV031 sang cảnh báo mức 1 cho cùng HK1-2027. G03 vẫn chờ, còn một suất nhưng chưa chốt. Hồ sơ thuộc chương trình giả định CS-A/CNTT-K2025/v1; P đòi hoàn thành T, và quyết định công nhận CN-T-031 đã được phiên bản này chấp nhận tương đương T; lịch P không trùng G01–G02. Thiết kế bảng quyết định gồm trần/tổng mới, căn cứ phải lưu, các kiểm tra tại lúc chốt và kết quả nếu suất cuối bị người khác lấy trước. Nêu có tự động xác nhận G03 không và CN-T-031 có làm tăng tải đăng ký kỳ này không.

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành</summary>

1. L vẫn là 7 từ G01 = 3 và G02 = 4; G03 vẫn chờ. Lần thi lại N không tạo thêm lần đăng ký học nên không nhân 4 tín chỉ lần nữa. Phải kiểm tra riêng điều kiện dự thi theo chính sách, chẳng hạn quyền thi lại N và thời hạn đăng ký thi; đủ trần học không chứng minh đủ điều kiện thi.
2. Tổng hiện tại là 3 + 4 = 7; G02 học lại vẫn được cộng, G03 đang chờ chưa được cộng. Xác nhận G03 làm tổng thành 7 + 2 = 9, đúng trần nên đạt kiểm tra khối lượng; nếu các điều kiện khác vẫn đạt lúc chốt thì G03 thành đã xác nhận.
3. Mẫu: “HK1-2027: bạn đang có 7 tín chỉ tính vào giới hạn, Q thêm 3 nên tổng dự kiến là 10, vượt 1 so với trần 9 theo cảnh báo mức 2 và CS-A/KL-2027.1. Yêu cầu chưa được xác nhận; hãy điều chỉnh khối lượng hoặc thực hiện quy trình ngoại lệ nếu được phép.” Không lấy hàng chờ G03 vào phép cộng vì chưa xác nhận.
4. Nếu lấy được suất, hủy G01 và thêm Q cùng có hiệu lực: 7 − 3 + 3 = 7, đạt trần; G01 chuyển hủy có hiệu lực và Q được xác nhận. Nếu mất suất trước khi chốt, cả phương án không hoàn tất: giữ G01, chưa xác nhận Q, L vẫn 7. Hai nhánh cùng tổng nhưng khác thành phần đăng ký; vì thế chỉ lưu con số 7 không đủ chứng minh phương án thành công.
5. Sau rút muộn L vẫn 7 vì G01 còn chiếm 3 và G02 chiếm 4. Nếu G03 chốt trước: L = 9, Q2 sau đó dự kiến 10 nên bị chặn. Nếu Q2 chốt trước: L = 8, G03 sau đó dự kiến 10 nên bị chặn. Không có thứ tự nào cho phép cả hai ở trần 9; xác nhận G03 riêng lẻ vẫn cho tổng 9, không phải 6. Rút muộn khác hủy có hiệu lực trong đợt điều chỉnh.
6. Bảng quyết định mẫu:

   | Tình huống | Phép tính, điều kiện | Kết quả và căn cứ |
   |---|---|---|
   | Nhận quyết định hiệu chỉnh | C từ 9 thành 12; L vẫn 7; G03 nếu chốt tạo 9 | Kiểm tra quyết định đúng sinh viên, hồ sơ, kỳ, cơ sở và hiệu lực, lưu quyết định cũ/mới cùng CS-A/KL-2027.1. Chưa tự xác nhận G03. |
   | Đến bước chốt và còn suất | 7 + 2 = 9 ≤ 12, CN-T-031 đúng K2025/v1, lịch không trùng; thời hạn và ý định đăng ký còn hiệu lực | Xác nhận G03 khi mọi điều kiện vẫn đạt; L = 9. Lưu phiên bản chương trình, căn cứ công nhận, tổng và trạng thái trước/sau. |
   | Người khác lấy suất trước | Khối lượng vẫn đạt nhưng suất còn 0 | Không chốt G03, L vẫn 7; xử lý hàng chờ theo quy định. Không coi tăng trần là quyền ưu tiên suất cuối. |

   CN-T-031 đáp ứng tiên quyết vì được đúng chương trình chấp nhận; không làm tăng tải đăng ký HK1-2027 vì không tạo lần đăng ký học mới. Hiệu chỉnh trần chỉ mở khả năng xét lại, không thay thế yêu cầu đăng ký và kiểm tra tại lúc xác nhận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phải xác định “kỳ áp dụng” của cảnh báo, thay vì lấy quyết định mới nhất theo ngày ban hành?
2. Trần thay thế 14 trong EX-07 khác gì với việc cấp thêm 14 tín chỉ hoặc dành sẵn một suất D01?
3. Không có bản ghi cảnh báo và có kết luận hợp lệ không bị cảnh báo có cùng ý nghĩa không? Vì sao?
4. Tín chỉ tích lũy, khối lượng đăng ký và khối lượng của một lần thi khác nhau ở điểm nào?
5. Vì sao chương trình của khóa 2025 vẫn liên quan khi đăng ký lớp mở năm 2027? Một đơn phúc khảo đang chờ có thể thay kết quả tiên quyết không?
6. Nếu chính sách mới hoặc quyết định hiệu chỉnh làm trần thấp hơn tổng đã xác nhận, vì sao không tự xóa một lớp cho đủ trần?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Ngày ban hành không chứng minh phạm vi áp dụng. Quyết định mới nhất có thể dành cho kỳ khác; phải chọn quyết định còn hiệu lực cho đúng hồ sơ/kỳ và xét việc thay thế, thu hồi, hiệu chỉnh để suy ra trần đúng.
2. EX-07 thay C = 12 bằng C = 14 trong phạm vi được duyệt, không tạo trần 26 và không tạo đăng ký. Suất lớp là điều kiện độc lập, phải còn khi chốt; ngoại lệ không cấp quyền ưu tiên nếu quyết định không quy định điều đó.
3. Không. Thiếu bản ghi có thể là dữ liệu chưa hoàn tất, nên chưa đủ căn cứ chọn trần. Kết luận không cảnh báo hợp lệ mới cho phép dùng nhóm không cảnh báo theo chính sách đúng kỳ.
4. Tín chỉ tích lũy phản ánh khối lượng được công nhận hoàn thành; khối lượng đăng ký phản ánh các lần đăng ký chiếm tải trong kỳ. Lần thi là cơ hội đánh giá, không tự tạo khối lượng học mới; vì vậy học lại có thể chiếm tải mà chưa tăng tích lũy, còn thi lại đơn thuần không cộng tải học.
5. Chương trình áp dụng cho khóa/hồ sơ xác định khối lượng và tiên quyết, không nhất thiết là chương trình mới nhất theo năm mở lớp. Đơn phúc khảo đang chờ không phải kết quả hiệu lực; phải chờ kết quả và căn cứ được chấp nhận theo chương trình trước khi thay đánh giá tiên quyết.
6. Đăng ký đã chốt có căn cứ lịch sử và quyền lợi cần xử lý theo điều khoản chuyển tiếp/thu hồi của cơ sở. Tạo hồ sơ rà soát, giữ quyết định trước/sau và chọn phương án đúng thẩm quyền; xóa tùy tiện vừa mất bằng chứng vừa có thể hủy sai học phần cần thiết.

</details>

## Checklist nghiệm thu

- [ ] Xác định được cơ sở, hồ sơ, chương trình của khóa, kỳ mục tiêu và phiên bản chính sách cho từng kết quả kiểm tra.
- [ ] Tách được kết luận không cảnh báo, cảnh báo có hiệu lực và chưa đủ căn cứ; thiếu dữ liệu không tự gán trần 18.
- [ ] Mỗi lần đăng ký có khối lượng và trạng thái tính tải rõ; học lại được cộng, lần thi và tín chỉ công nhận không bị cộng như đăng ký mới.
- [ ] Tính được L trước và L sau toàn bộ phương án; hủy chưa có hiệu lực không giải phóng hạn mức, rút muộn đúng điều khoản vẫn chiếm tải.
- [ ] Ngoại lệ xác định rõ trần thay thế, sinh viên, hồ sơ, kỳ, chính sách, thời hạn và thẩm quyền; không cộng nhầm trần hoặc dùng ngoài phạm vi.
- [ ] Kiểm tra tiên quyết theo chương trình của khóa, kể cả công nhận tín chỉ và kết quả sau phúc khảo đã có hiệu lực; không dùng đơn đang chờ thay kết quả.
- [ ] Kiểm tra lịch học, thời hạn và suất lớp riêng với trần; hai sinh viên tranh suất cuối không cùng được xác nhận vào một suất.
- [ ] Hàng chờ được xét lại trên tổng mới nhất lúc có chỗ; hai yêu cầu cùng sinh viên không cùng sử dụng một phần hạn mức còn lại.
- [ ] Phương án đổi có kết quả thành công/thất bại nhất quán; gửi lại cùng yêu cầu không tạo thêm lần đăng ký và không cộng tải lần hai.
- [ ] Hiệu chỉnh làm giảm trần được chuyển rà soát theo căn cứ chuyển tiếp; vẫn xét được hủy giảm tải, không xóa lớp ngẫu nhiên.
- [ ] Kết quả lưu đủ phép tính, quyết định và phiên bản trước/sau; thông báo nêu rõ đã/chưa xác nhận mà không công khai cảnh báo cho người không có nhiệm vụ.

## Kết luận nghiệp vụ

Giới hạn khối lượng của sinh viên có cảnh báo là quyết định có căn cứ theo **cơ sở đào tạo, phiên bản chính sách, tình trạng học vụ và kỳ áp dụng**. Phép cộng chỉ có ý nghĩa khi đã xác định đúng lần đăng ký nào chiếm khối lượng.

Ba điểm cần giữ xuyên suốt là: tính trên trạng thái sau thay đổi, kiểm tra lại khi chốt và bảo toàn căn cứ lịch sử. Nhờ đó, cơ sở vừa kiểm soát được tải học, vừa tránh chặn nhầm kế hoạch học lại hoặc điều chỉnh cần thiết để sinh viên tiếp tục tiến tới tốt nghiệp.

## Tài liệu tham khảo

Các nguồn sau dùng để tra cứu khung khái niệm và xây dựng quy định tại cơ sở, không phải căn cứ cho các trần 18/12/9 hoặc quy tắc rút muộn giả định trong bài. Khi triển khai phải kiểm tra hiệu lực văn bản, văn bản sửa đổi và quy chế của đúng cơ sở, chương trình, khóa, kỳ áp dụng.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra các nội dung về tổ chức đăng ký học tập, xử lý kết quả học tập, cảnh báo và trách nhiệm ban hành quy định cụ thể của cơ sở; đối chiếu bản có hiệu lực trong [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
2. **Bộ Giáo dục và Đào tạo — Thông tư 17/2021/TT-BGDĐT về chuẩn chương trình đào tạo, xây dựng, thẩm định và ban hành chương trình đào tạo các trình độ của giáo dục đại học.** Tra khối lượng học tập, cấu trúc chương trình và căn cứ quản lý chương trình, tránh đồng nhất tín chỉ chương trình với trần đăng ký kỳ; tìm văn bản chính thức tại [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
3. **European Commission — ECTS Users’ Guide (2015).** Tra khái niệm tín chỉ, khối lượng học tập, tích lũy và công nhận tín chỉ; dùng để phân biệt công nhận kết quả với đăng ký học mới, không áp ngưỡng ECTS thay quy chế của CS-A. Tra ấn phẩm chính thức tại [European Education Area](https://education.ec.europa.eu/).
