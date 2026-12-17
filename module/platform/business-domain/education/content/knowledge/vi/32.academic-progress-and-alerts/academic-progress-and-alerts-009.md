# Chấm dứt cảnh báo khi kết quả đã được điều chỉnh

> **Trọng tâm bài học:** Từ một kết quả được điều chỉnh có hiệu lực, xác định đúng cảnh báo cần xét lại, tính lại đầy đủ căn cứ và lập quyết định kết thúc theo thẩm quyền. **Nguyên tắc cốt lõi:** Điểm tăng không đồng nghĩa cảnh báo tự hết; phải dùng đúng phiên bản chương trình, chính sách và kết quả, đồng thời giữ lịch sử và chỉ gỡ những hạn chế thực sự liên quan.

## Mục tiêu học tập

- Phân biệt thu hồi cảnh báo do sai căn cứ với thoát cảnh báo nhờ cải thiện kết quả ở kỳ sau.
- Xác định đúng học phần, lớp học phần, kỳ học, lần đăng ký và lần thi chịu tác động của một điều chỉnh.
- Tính lại GPA kỳ, GPA tích lũy và tín chỉ không đạt mà không đếm trùng tín chỉ hoặc lấy nhầm điểm thi làm điểm học phần.
- Thiết kế hồ sơ đánh giá lại có nguồn điều chỉnh, phiên bản chính sách, thẩm quyền và ngày hiệu lực kiểm chứng được.
- Kiểm chứng các nhánh còn nguyên nhân, thiếu dữ liệu, phiên bản lỗi thời và đồng bộ lặp trước khi kết thúc cảnh báo.
- Giới hạn tác động sang đăng ký, học lại và công nhận tín chỉ theo chương trình áp dụng cho khóa, không tự phục hồi mọi quyền học tập.

## 1. Mục tiêu và phạm vi

Một cảnh báo học tập có thể được phát hành từ điểm chưa được sửa sau phúc khảo, kết quả thi bị nhập nhầm hoặc quyết định công nhận tín chỉ chưa được phản ánh đầy đủ. Khi dữ liệu thay đổi, cơ sở đào tạo cần xác định cảnh báo nào không còn căn cứ, cảnh báo nào vẫn đúng và quyền lợi nào của người học cần được xem xét lại.

Bài này tập trung vào nghiệp vụ **kết thúc hiệu lực cảnh báo sau điều chỉnh kết quả** trong miền quản lý đào tạo. Đầu ra không chỉ là bỏ biểu tượng cảnh báo trên màn hình, mà phải có:

- Kết luận được tính lại từ kết quả có thẩm quyền.
- Quyết định kết thúc hoặc giữ cảnh báo, với căn cứ và thời điểm rõ ràng.
- Lịch sử đủ để giải thích vì sao người học từng được cảnh báo.
- Trạng thái nhất quán giữa hồ sơ học tập, cố vấn, đăng ký học phần và các quy trình liên quan.

**Các tên cơ sở, chương trình, mã chính sách và ngưỡng dưới đây đều là dữ liệu giả định phục vụ học tập.** Không dùng chúng như quy định chung cho mọi trường. Khi phân tích hệ thống thật, phải đối chiếu chính sách có hiệu lực của đúng cơ sở đào tạo, chương trình áp dụng cho khóa và thẩm quyền sửa kết quả.

## 2. Kết thúc hiệu lực không đồng nghĩa xóa lịch sử

Cần tách ba tình huống dễ bị gộp chung:

| Tình huống | Ý nghĩa nghiệp vụ | Cách ghi nhận phù hợp |
|---|---|---|
| Kết quả gốc bị ghi sai, sau sửa thì điều kiện cảnh báo tại thời điểm xét không còn đúng | Cảnh báo đã phát hành dựa trên căn cứ không chính xác | Thu hồi hoặc vô hiệu hóa cảnh báo theo quy định của cơ sở; giữ bản ghi phát hành cũ |
| Người học cải thiện kết quả bằng học lại hoặc một kỳ học sau | Cảnh báo trước đó có thể hoàn toàn hợp lệ; người học đáp ứng điều kiện thoát cảnh báo từ một mốc mới | Kết thúc hiệu lực từ mốc chính sách cho phép; không tự đổi lịch sử kỳ trước |
| Kết quả thay đổi nhưng vẫn còn một điều kiện cảnh báo | Căn cứ được cập nhật, song chưa đủ điều kiện kết thúc | Giữ cảnh báo đang hiệu lực, cập nhật lần đánh giá và lý do còn lại |

Trong bài này, “chấm dứt cảnh báo” là khái niệm tổng quát cho việc kết thúc hiệu lực. Tên quyết định chính thức như “thu hồi”, “hủy kết quả xét” hay “kết thúc cảnh báo” phải lấy từ cơ sở đào tạo.

Không dùng một trường boolean duy nhất để diễn đạt mọi tình huống. Hồ sơ cần phân biệt **trạng thái hiệu lực hiện tại**, **lý do kết thúc** và **kết luận của từng lần xét**. Một cảnh báo đã thu hồi vẫn phải được truy vết trong lịch sử có kiểm soát, nhưng không được tiếp tục hiện như cảnh báo đang có hiệu lực.

## 3. Xác định đúng đối tượng được điều chỉnh

### 3.1. Không sửa nhầm cấp dữ liệu

| Khái niệm | Vai trò trong bài toán | Sai lầm cần tránh |
|---|---|---|
| Học phần | Đơn vị kiến thức và số tín chỉ trong chương trình | Cho rằng sửa một kết quả đồng nghĩa đổi toàn bộ định nghĩa học phần |
| Lớp học phần | Lần tổ chức giảng dạy học phần ở kỳ học cụ thể | Sửa điểm chung cho cả lớp khi chỉ một người học được phúc khảo |
| Kỳ học | Phạm vi thời gian dùng để tổng hợp kết quả và xét cảnh báo | Gán kết quả học lại kỳ sau vào kỳ cũ mà không có căn cứ chính sách |
| Lần đăng ký | Quan hệ của một người học với một lớp học phần; học lại tạo lần đăng ký khác | Ghi đè lần học trước, làm mất lịch sử và áp sai quy tắc chọn điểm |
| Lần thi | Một lần đánh giá trong phạm vi lần đăng ký tương ứng | Cộng điểm các lần thi hoặc lấy điểm mới nhất mặc định |
| Kết quả học phần được công bố | Kết quả được xác định từ các thành phần và lần thi theo quy tắc | Dùng điểm thi đã sửa như thể đó luôn là điểm học phần cuối cùng |
| Quyết định công nhận tín chỉ | Căn cứ công nhận việc hoàn thành, có thể có cách tính GPA riêng | Tự quy đổi “được công nhận” thành một điểm số rồi đưa vào GPA |

Ví dụ, phúc khảo lần thi EX-02 thuộc lần đăng ký REG-125 có thể làm thay đổi điểm thi, nhưng chưa chắc làm thay đổi điểm học phần. Phải tính lại thành phần, trọng số, điều kiện bắt buộc và quy tắc làm tròn theo chính sách. Chỉ khi kết quả học phần có hiệu lực thay đổi mới xác định ảnh hưởng đến chỉ số cảnh báo.

### 3.2. Khóa định danh tối thiểu

Một yêu cầu đánh giá lại cần xác định được:

- Cơ sở đào tạo, người học, chương trình và khóa tuyển sinh.
- Phiên bản chương trình áp dụng cho người học.
- Kỳ được xét cảnh báo và mã lần xét ban đầu.
- Mã cảnh báo, hoặc tập cảnh báo có thể chịu ảnh hưởng.
- Lần đăng ký, lần thi hoặc quyết định công nhận tín chỉ liên quan.
- Phiên bản kết quả cũ, phiên bản mới và quyết định cho phép điều chỉnh.
- Chính sách cảnh báo cùng quy tắc tính chỉ số đã áp dụng.

Không chỉ truyền “mã sinh viên + điểm mới”. Thông tin đó không đủ để phân biệt hai chương trình học song song, hai lần học cùng học phần hoặc một kết quả bị hủy rồi công bố lại.

## 4. Những thay đổi nào được đưa vào đánh giá lại?

Nguồn phát sinh có thể là sửa sai điểm, phúc khảo đã phê duyệt, hủy kết quả không hợp lệ, sửa ánh xạ học phần tương đương hoặc điều chỉnh quyết định công nhận tín chỉ. Không phải sự kiện nào cũng làm giảm mức cảnh báo.

| Sự kiện | Có đủ căn cứ chấm dứt ngay không? | Bước tiếp theo |
|---|---|---|
| Người học nộp đơn phúc khảo | Không | Theo dõi hồ sơ; chỉ tạm dừng biện pháp nếu có quy định riêng |
| Giảng viên lưu điểm sửa ở bản nháp | Không | Chờ xác nhận, phê duyệt và hiệu lực theo quy trình |
| Kết quả điều chỉnh được công bố có hiệu lực | Chưa chắc | Xác định phạm vi ảnh hưởng và tính lại |
| Một học phần được công nhận hoàn thành | Chưa chắc | Kiểm tra cách tính tín chỉ, điểm trung bình và nợ học phần |
| Điểm tăng nhưng vẫn dưới ngưỡng thoát cảnh báo | Không | Giữ cảnh báo nếu các điều kiện khác không thay đổi |
| Điểm điều chỉnh bị hủy sau đó | Không được dùng kết luận cũ một cách máy móc | Đánh giá lại từ phiên bản có hiệu lực mới nhất |

Điểm sửa ở bản nháp không được làm biến mất cảnh báo đã công bố. Ngược lại, kết quả hợp lệ cũng không được bỏ qua chỉ vì hệ thống cảnh báo chỉ chạy một lần cuối kỳ. Cần có cơ chế đưa thay đổi đã có hiệu lực vào một đợt đánh giá lại, tự động hoặc theo yêu cầu được phân quyền.

## 5. Hợp đồng chính sách phải rõ trước khi tính lại

Đối với mỗi cơ sở đào tạo và chương trình, cần làm rõ ít nhất những câu hỏi sau:

1. **Xét lại kỳ nào?** Chỉ kỳ phát sinh điều chỉnh, hay cả các kỳ sau có chỉ số tích lũy hoặc số lần cảnh báo liên tiếp bị ảnh hưởng?
2. **Dùng phiên bản nào?** Chính sách của kỳ được xét, chính sách tại ngày công bố điều chỉnh, hay một quy định chuyển tiếp cụ thể?
3. **Khi nào kết thúc hiệu lực?** Từ ngày quyết định mới, từ kỳ xét lại hay hồi tố về ngày cảnh báo ban đầu?
4. **Điều kiện thoát là gì?** Tất cả nguyên nhân phải hết hay còn yêu cầu cố vấn xác nhận, hoàn thành kế hoạch hỗ trợ hoặc số kỳ cải thiện liên tiếp?
5. **Ai có quyền phê duyệt?** Bộ phận học vụ, hội đồng hay thẩm quyền khác? Có trường hợp hệ thống được tự kết thúc không?
6. **Ảnh hưởng tiếp theo ra sao?** Có tính lại số lần cảnh báo, điều kiện đăng ký, điều kiện tiếp tục học hoặc xét tốt nghiệp không?
7. **Hồ sơ cũ có đang khiếu nại hay đã có quyết định khác không?** Nếu có, phải xử lý quan hệ giữa các quyết định thay vì chỉ cập nhật chỉ số.

Không mặc định áp dụng chính sách mới nhất khi xét lại một kỳ cũ. Đồng thời, không mặc định chính sách cũ luôn được giữ nguyên: một quyết định chuyển tiếp có thể yêu cầu cách áp dụng khác. Hồ sơ đánh giá lại phải lưu phiên bản thực sự được dùng và căn cứ chọn phiên bản đó.

### 5.1. Dữ liệu cần đóng dấu phiên bản

Một “ảnh chụp căn cứ” cho mỗi lần xét nên gồm:

| Nhóm | Nội dung cần truy được |
|---|---|
| Phạm vi | Người học, cơ sở, chương trình, khóa, kỳ xét |
| Quy tắc | Mã và phiên bản chính sách; chương trình áp dụng; quy tắc chọn điểm học lại và công nhận tín chỉ |
| Dữ liệu | Các phiên bản kết quả được tính; ngày chốt; nguồn điều chỉnh |
| Chỉ số | Điểm trung bình kỳ, tích lũy, tín chỉ không đạt và các chỉ số chính sách yêu cầu |
| Kết luận | Mỗi điều kiện đúng/sai/chưa xác định; mức cảnh báo; điều kiện kết thúc |
| Quyết định | Người hoặc bộ phận có thẩm quyền, ngày quyết định, ngày hiệu lực, lý do và tham chiếu |

“Chưa xác định” phải tách khỏi “không vi phạm”. Ví dụ, thiếu kết quả cuối cùng của một lần đăng ký có thể khiến đợt xét chưa đủ căn cứ, chứ không phải bằng chứng để thoát cảnh báo.

## 6. Luồng nghiệp vụ chấm dứt cảnh báo

### Bước 1. Tiếp nhận căn cứ đã có hiệu lực

Kiểm tra quyết định điều chỉnh có đúng đối tượng, đúng thẩm quyền và chưa bị thay thế hay thu hồi. Xác nhận kết quả học phần mới đã được công bố theo quy trình.

Nếu một yêu cầu chỉ sửa dữ liệu hiển thị mà không thay đổi kết quả dùng để xét cảnh báo, ghi nhận “không ảnh hưởng” cùng căn cứ. Không tạo quyết định kết thúc chỉ vì có sự kiện sửa dữ liệu.

### Bước 2. Xác định các lần xét bị ảnh hưởng

Từ kết quả điều chỉnh, lần theo kỳ học và các chỉ số liên quan. Sửa điểm kỳ 1 có thể ảnh hưởng GPA tích lũy của kỳ 2 và số kỳ cảnh báo liên tiếp. Điều đó không có nghĩa mọi kỳ đều phải được sửa: phạm vi phải dựa trên cách chỉ số được sử dụng và quy định xét lại.

Nếu có học lại, xét đúng quy tắc chọn điểm của chương trình áp dụng cho khóa. Kết quả học lại ở kỳ mới có thể làm thay đổi tích lũy từ kỳ mới nhưng không thay đổi GPA kỳ cũ.

### Bước 3. Tính lại từ tập dữ liệu nhất quán

Dùng cùng một phiên bản dữ liệu đã chốt cho cả phép tổng hợp lẫn quyết định. Không ghép GPA đã cập nhật với số tín chỉ không đạt từ bộ nhớ đệm cũ.

Tính lại toàn bộ điều kiện liên quan, không chỉ lý do được người học nêu trong đơn. Khi một lý do hết nhưng lý do khác còn, chưa được kết thúc toàn bộ cảnh báo.

### Bước 4. So sánh kết luận cũ và mới

Kết quả có thể là:

- Không còn điều kiện cảnh báo và đã đủ điều kiện kết thúc.
- Vẫn còn ít nhất một điều kiện cảnh báo.
- Cần thay đổi mức hoặc loại cảnh báo theo chính sách.
- Chưa đủ dữ liệu hoặc còn xung đột quyết định, cần xử lý bổ sung.

Bản so sánh phải cho biết chỉ số nào thay đổi, nguyên nhân nào được gỡ và nguyên nhân nào còn. Tránh thông báo chung “điểm đã sửa” mà không trả lời trạng thái cảnh báo.

### Bước 5. Ban hành và áp dụng quyết định

Nếu chính sách yêu cầu phê duyệt, kết luận tính toán chỉ là đề xuất. Cảnh báo vẫn hiệu lực cho đến mốc quyết định quy định, trừ cơ chế tạm dừng riêng.

Khi quyết định được ban hành, lưu quan hệ “quyết định mới thay thế hoặc kết thúc quyết định cũ”, lý do và thời điểm hiệu lực. Không xóa quyết định ban đầu.

### Bước 6. Cập nhật các nơi sử dụng kết luận

Đồng bộ trạng thái cho hồ sơ người học, màn hình cố vấn, báo cáo và các ràng buộc đang dựa vào cảnh báo. Mỗi nơi phải biết mình đã nhận phiên bản quyết định nào.

Nếu xử lý một phần thất bại, quyết định học vụ không được biến mất. Ghi trạng thái đồng bộ chưa xong, gửi lại đúng phiên bản và đưa chênh lệch vào đối soát.

### Bước 7. Thông báo và lưu dấu

Thông báo cho người học và bên phụ trách theo quyền truy cập. Nội dung nên nêu:

- Cảnh báo và kỳ xét nào đã được kết thúc, hoặc vì sao vẫn còn hiệu lực.
- Quyết định và ngày hiệu lực.
- Quyền đăng ký hoặc nghĩa vụ nào thực sự đã thay đổi.
- Những thủ tục liên quan còn cần giải quyết.

Không công bố chi tiết điểm và phúc khảo cho người không có nhiệm vụ. Báo cáo tổng hợp cần tránh biến danh sách cảnh báo lịch sử thành danh sách cảnh báo đang hiệu lực.

## 7. Mô hình trạng thái và ma trận quyết định

### 7.1. Hai tiến trình liên quan nhưng không trộn làm một

Một cách mô hình hóa phù hợp là giữ riêng trạng thái cảnh báo và trạng thái hồ sơ đánh giá lại:

```mermaid
flowchart TD
    A["Tiếp nhận hồ sơ đánh giá lại"] --> B{"Căn cứ đã có hiệu lực và đủ dữ liệu?"}
    B -->|Chưa| C["Cần bổ sung; cảnh báo chưa kết thúc"]
    C -->|Có căn cứ bổ sung| B
    B -->|Có| D["Tính lại tất cả điều kiện đúng phiên bản"]
    D --> E{"Còn nguyên nhân cảnh báo?"}
    E -->|Có| F["Giữ cảnh báo và ghi lý do còn lại"]
    E -->|Không| G["Chờ phê duyệt đề xuất kết thúc"]
    G --> H{"Phiên bản căn cứ còn hợp lệ?"}
    H -->|Đã thay đổi| D
    H -->|Còn hợp lệ và được duyệt| I["Ban hành quyết định có ngày hiệu lực"]
    I --> J["Kết thúc cảnh báo theo quyết định"]
    J --> K["Đối soát hạn chế liên quan và thông báo"]
    F --> L["Lưu lần xét và thông báo kết luận"]
```

Trong sơ đồ, trạng thái hồ sơ đi từ tiếp nhận qua tính lại, chờ phê duyệt đến đã quyết định, hoặc cần bổ sung. Trạng thái cảnh báo chỉ chuyển từ đang hiệu lực sang đã kết thúc theo quyết định; lý do phải ghi rõ là thu hồi do sai căn cứ, đủ điều kiện thoát hay lý do hợp lệ khác. Hai tiến trình liên kết nhưng không dùng chung một trường trạng thái.

Mô hình này chỉ minh họa; tên trạng thái phải theo chính sách cơ sở. Điểm quan trọng là “đang đánh giá lại” không tự mang nghĩa “cảnh báo đã hết hiệu lực”.

Khi một điều chỉnh tiếp theo xuất hiện sau khi cảnh báo đã kết thúc, tạo lần đánh giá mới liên kết với lịch sử cũ. Việc có khôi phục quyết định cũ hay phát hành cảnh báo mới phải theo quy định, không lặng lẽ sửa bản ghi đã chốt.

### 7.2. Ma trận cho một cảnh báo có nhiều nguyên nhân

| Kết quả điều chỉnh đã có hiệu lực | Còn nguyên nhân cảnh báo? | Đủ điều kiện/thẩm quyền kết thúc? | Kết luận xử lý |
|---|---|---|---|
| Không | Chưa cần xét lại chính thức | Không | Không kết thúc; ghi nhận hồ sơ đang chờ |
| Có | Có | Không áp dụng | Giữ cảnh báo; cập nhật căn cứ và lý do còn lại |
| Có | Không | Chưa đủ | Đề xuất kết thúc hoặc chờ bổ sung/phê duyệt |
| Có | Không | Đủ | Kết thúc theo đúng ngày hiệu lực |
| Có | Chưa xác định | Chưa đủ | Không kết luận thoát cảnh báo; xử lý dữ liệu thiếu |

Nếu có nhiều cảnh báo khác phạm vi, chẳng hạn một cảnh báo kết quả học tập và một cảnh báo tiến độ hoàn thành chương trình, phải đánh giá từng cảnh báo. Điểm tăng làm hết cảnh báo GPA không đương nhiên giải quyết tình trạng thiếu tín chỉ bắt buộc.

## 8. Sản phẩm mẫu: phúc khảo làm thay đổi căn cứ cảnh báo

### 8.1. Dữ kiện của cơ sở giả định

Cơ sở đào tạo An Phú có chương trình Quản trị đào tạo áp dụng cho khóa K2025, phiên bản CT-K2025-v1. Kỳ được xét là HK1-2026. Chính sách giả định HV-K2025-v2 quy định cảnh báo nếu **ít nhất một** trong ba điều kiện đúng:

- GPA kỳ nhỏ hơn 1,20.
- GPA tích lũy nhỏ hơn 1,50.
- Số tín chỉ không đạt trong kỳ lớn hơn hoặc bằng 6.

Chính sách này quy định dùng kết quả có hiệu lực của đúng kỳ; sửa sai sau phúc khảo được đánh giá lại với cùng phiên bản chính sách. Không còn điều kiện vi phạm thì bộ phận học vụ được đề xuất thu hồi; quyết định phải do người có thẩm quyền phê duyệt. Trong ví dụ, quyết định thu hồi có hiệu lực hồi tố về ngày cảnh báo ban đầu. Đây là lựa chọn riêng của tình huống, không phải mặc định cho hệ thống thật.

Để tính GPA trong ví dụ:

- Tất cả tín chỉ trong các mẫu số bên dưới đều thuộc diện tính GPA.
- Học phần không đạt vẫn nằm trong mẫu số GPA và có điểm hệ 4 bằng 0.
- So sánh ngưỡng bằng giá trị chưa làm tròn; số hiển thị chỉ để đọc.
- Không có học lại, tín chỉ được công nhận hoặc kết quả còn chờ trong tập dữ liệu này.

### 8.2. Trước điều chỉnh

Người học SV-042 có:

| Chỉ số | Giá trị trước điều chỉnh |
|---|---:|
| Tín chỉ tính GPA kỳ | 15 |
| Tổng tích điểm kỳ, tức tổng tín chỉ × điểm hệ 4 | 16,5 |
| GPA kỳ | 16,5 / 15 = 1,10 |
| Tín chỉ tính GPA tích lũy, đã bao gồm 15 tín chỉ kỳ này | 48 |
| Tổng tích điểm tích lũy | 71,1 |
| GPA tích lũy | 71,1 / 48 = 1,48125 |
| Tín chỉ không đạt trong kỳ | 6 |

Cảnh báo CB-042-HK1 được phát hành với cả ba nguyên nhân: GPA kỳ thấp, GPA tích lũy thấp và số tín chỉ không đạt chạm ngưỡng.

Học phần EDU203 có 3 tín chỉ, được tổ chức ở lớp học phần EDU203-HK1-A. Kết quả của SV-042 thuộc lần đăng ký REG-125, có hồ sơ phúc khảo của lần thi EX-02. Quyết định phúc khảo đã có hiệu lực; sau khi tính lại theo cấu trúc đánh giá, **điểm học phần hệ 4** đổi từ 0 lên 2,5. Không lấy riêng điểm thô của EX-02 để thế vào GPA.

### 8.3. Sau điều chỉnh

Chênh lệch tích điểm của EDU203:

```text
3 tín chỉ × (2,5 - 0) = 7,5 tích điểm
```

| Chỉ số | Cách tính mới | Kết quả |
|---|---|---:|
| Tổng tích điểm kỳ | 16,5 + 7,5 | 24,0 |
| GPA kỳ | 24,0 / 15 | 1,60 |
| Tổng tích điểm tích lũy | 71,1 + 7,5 | 78,6 |
| GPA tích lũy | 78,6 / 48 | 1,6375 |
| Tín chỉ không đạt trong kỳ | 6 - 3 | 3 |

Mẫu số không giảm 3: học phần từ không đạt sang đạt vẫn là học phần tính GPA. Mẫu số cũng không tăng 3: 48 tín chỉ tích lũy đã bao gồm học phần này.

Kết luận đánh giá lại:

| Điều kiện | Trước | Sau |
|---|---|---|
| GPA kỳ < 1,20 | Đúng | Sai |
| GPA tích lũy < 1,50 | Đúng | Sai |
| Tín chỉ không đạt ≥ 6 | Đúng | Sai |

Cả ba nguyên nhân đều hết. Hồ sơ đủ căn cứ **đề xuất thu hồi** CB-042-HK1; chỉ sau phê duyệt mới cập nhật cảnh báo là đã kết thúc theo ngày hiệu lực quy định. Bản ghi phát hành ban đầu, các chỉ số cũ và quyết định phúc khảo vẫn được lưu.

### 8.4. Tự kiểm tra bằng biến thể độc lập

Giữ nguyên dữ kiện trước điều chỉnh nhưng giả sử điểm học phần chỉ đổi từ 0 lên 1,0 và 1,0 được coi là đạt trong chính sách giả định. Đây là biến thể độc lập, không cộng tiếp vào kết quả 2,5 ở trên.

- Tích điểm tăng: 3 × 1,0 = 3,0.
- GPA kỳ: (16,5 + 3,0) / 15 = 1,30.
- GPA tích lũy: (71,1 + 3,0) / 48 = 1,54375.
- Tín chỉ không đạt: 3.

Ba nguyên nhân cũng hết. Tuy nhiên, kết luận vẫn phải qua cùng quy trình phê duyệt; không được bỏ bước vì mức tăng điểm nhỏ hoặc lớn.

Một biến thể độc lập khác giữ các tổng tích điểm và mẫu số ban đầu, nhưng kỳ này có 9 tín chỉ không đạt thay vì 6. Sau khi EDU203 đổi từ 0 lên 2,5, hai GPA vẫn lần lượt là 1,60 và 1,6375, còn số tín chỉ không đạt là 9 - 3 = 6. Cảnh báo vẫn còn nguyên nhân tín chỉ không đạt. Đây là bộ dữ kiện riêng, không cộng thêm vào hai trường hợp trước; tăng điểm chưa đủ để mặc định kết thúc cảnh báo.

### 8.5. Hồ sơ đầu ra hoàn chỉnh của nhánh chính

Quay lại nhánh chính ở mục 8.3, không dùng số liệu của hai biến thể. Quy ước T0 là ngày cảnh báo ban đầu, T1 là ngày quyết định phúc khảo PK-042-01 có hiệu lực và công bố kết quả R7 thay R6, T2 là ngày người có thẩm quyền phê duyệt thu hồi; T0 < T1 < T2. R7 không bị thay thế trước T2. Các mốc tương đối này phục vụ tình huống, khi triển khai phải lưu ngày giờ thực và căn cứ xác định chúng.

| Trường hồ sơ | Giá trị đã hoàn thành |
|---|---|
| Mã lần đánh giá lại | DG-042-02; liên kết lần xét gốc của CB-042-HK1 |
| Phạm vi | An Phú; SV-042; Quản trị đào tạo; K2025; HK1-2026 |
| Chương trình và chính sách | CT-K2025-v1; HV-K2025-v2; xét lại cùng chính sách do sửa sai kết quả |
| Nguồn điều chỉnh | PK-042-01; EDU203; EDU203-HK1-A; REG-125; EX-02; R6 → R7 có hiệu lực tại T1 |
| Kết quả học phần | 3 tín chỉ; điểm hệ 4 từ 0 lên 2,5 sau khi tính lại cấu trúc đánh giá |
| Chỉ số trước | GPA kỳ 1,10; GPA tích lũy 1,48125; tín chỉ không đạt 6 |
| Chỉ số sau | GPA kỳ 1,60; GPA tích lũy 1,6375; tín chỉ không đạt 3; mẫu số kỳ 15 và tích lũy 48 không đổi |
| Đánh giá từng điều kiện | GPA kỳ < 1,20: sai; GPA tích lũy < 1,50: sai; tín chỉ không đạt ≥ 6: sai |
| Trước T2 | Hồ sơ chờ phê duyệt; chưa thông báo như đã thu hồi cảnh báo |
| Quyết định tại T2 | QD-TH-042-01 do người được cơ sở giao thẩm quyền phê duyệt; thu hồi CB-042-HK1 do căn cứ đã được sửa |
| Hiệu lực và lịch sử | Hiệu lực hồi tố từ T0 theo chính sách ví dụ; lưu riêng ngày ban hành T2, bản cảnh báo ban đầu và ảnh chụp căn cứ R6/R7 |
| Tác động quyền học tập | Gỡ đúng hạn chế có nguồn CB-042-HK1; không gỡ khóa học phí hay tự tạo đăng ký, hoàn phí, cấp bằng |
| Đồng bộ và thông báo | Hồ sơ người học, cố vấn và báo cáo xác nhận cùng QD-TH-042-01; thông báo một kết luận thu hồi và những thủ tục đăng ký còn phải kiểm tra |
| Hồ sơ liên quan | Liệt kê các quyết định phát sinh từ CB-042-HK1 để xem xét riêng; không coi chúng đã tự bị hủy |

Ba lựa chọn thiết kế cần giải thích được:

1. **Lưu nguyên nhân theo từng điều kiện:** Có thể chứng minh cả ba điều kiện đã hết, tránh suy từ riêng GPA kỳ sang toàn bộ cảnh báo; biến thể còn 6 tín chỉ không đạt sẽ cho kết luận giữ cảnh báo.
2. **Tách đề xuất, quyết định và hiệu lực:** Tại T1 mới đủ căn cứ đề xuất; T2 mới có quyết định. Giữ T0 riêng giúp thực hiện hồi tố mà không sửa giả ngày ban hành hoặc xóa lịch sử xử lý.
3. **Ràng buộc quyết định với R7 và đúng phạm vi:** Ngăn phê duyệt trên dữ liệu đã cũ, nhầm chương trình hay nhân bản khi PK-042-01 được gửi lặp. Đồng bộ lại sử dụng QD-TH-042-01, không ban hành thêm quyết định thu hồi.

Tiêu chí chấp nhận cho sản phẩm mẫu:

| Given — Điều kiện ban đầu | When — Sự kiện | Then — Kết quả nghiệm thu |
|---|---|---|
| PK-042-01 có hiệu lực, kết quả R7 đầy đủ | Tính DG-042-02 | Thu được đúng ba chỉ số sau ở trên và đề xuất thu hồi; cảnh báo chưa được thể hiện là đã thu hồi trước phê duyệt |
| R7 không đổi, đề xuất đủ căn cứ và đúng người duyệt | Ban hành QD-TH-042-01 tại T2 | Cảnh báo kết thúc với hiệu lực T0, giữ ngày ban hành T2 và toàn bộ căn cứ trước/sau |
| R8 có hiệu lực thay R7 trước T2 | Thử phê duyệt đề xuất từ R7 | Chặn đề xuất lỗi thời và tính lại từ R8; chưa phát hành thông báo kết thúc |
| Quyết định đã áp dụng nhưng màn hình cố vấn chưa nhận | Gửi lại QD-TH-042-01 | Cố vấn nhận đúng phiên bản; không có quyết định thu hồi thứ hai hay thông báo nghiệp vụ trùng |

## 9. Tác động liên thông cần xử lý có giới hạn

### 9.1. Đăng ký học phần và điều kiện tiên quyết

Kết quả sửa có thể giúp người học đạt điều kiện tiên quyết theo CT-K2025-v1, hoặc làm mất một hạn chế đăng ký do cảnh báo. Hai việc này cần được kiểm tra riêng.

Kết thúc cảnh báo **không tự tạo một lần đăng ký mới**. Nếu người học nộp lại yêu cầu đăng ký:

- Kiểm tra học phần tiên quyết bằng chương trình áp dụng cho khóa.
- Kiểm tra trùng lịch giữa các lớp học phần còn hiệu lực.
- Kiểm tra giới hạn tín chỉ và các điều kiện đang áp dụng khác.
- Xử lý suất cuối bằng cơ chế chống vượt sức chứa.
- Tôn trọng thứ tự danh sách chờ và chính sách ưu tiên của cơ sở.

Không “bù” quyền lợi bằng cách giành suất đã xác nhận của người khác hoặc nhảy qua danh sách chờ khi chưa có căn cứ được phép. Nếu thời hạn đăng ký đã đóng, chuyển đúng quy trình ngoại lệ thay vì tự lùi ngày đăng ký.

### 9.2. Học lại và công nhận tín chỉ

Điểm học lại có thể thay thế, kết hợp hoặc chỉ được dùng ở một số chỉ số theo chính sách. Không ghi đè lần đăng ký cũ để khiến cảnh báo kỳ trước tự biến mất.

Công nhận tín chỉ có thể giải quyết nợ học phần nhưng không tham gia GPA. Vì vậy, có thể chấm dứt một cảnh báo tiến độ mà vẫn giữ cảnh báo GPA. Cần lưu cả học phần nguồn, học phần đích, quyết định công nhận và phiên bản chương trình liên quan.

### 9.3. Các quyết định đã phát sinh tiếp theo

Nếu cảnh báo cũ đã góp phần vào quyết định buộc thôi học, hạn chế học tập, học bổng hoặc xét tốt nghiệp, phải đưa hồ sơ đó vào danh sách cần xem xét. Thu hồi cảnh báo không tự hủy mọi quyết định đã ban hành.

Tương tự, không tự hoàn học phí, khôi phục đăng ký bị hủy hoặc cấp bằng chỉ vì một cảnh báo đã kết thúc. Mỗi nghiệp vụ có căn cứ, thẩm quyền và trạng thái riêng. Hồ sơ điều chỉnh phải chỉ rõ việc nào đã giải quyết, việc nào đang chờ xử lý tiếp.

## 10. Tính nhất quán khi có nhiều thay đổi

### 10.1. Không kết thúc từ một phiên bản đã lỗi thời

Giả sử đánh giá lại được tính từ kết quả phiên bản R7. Trước khi phê duyệt, xuất hiện R8 có hiệu lực và ảnh hưởng đến cùng chỉ số. Quyết định dựa trên R7 phải được kiểm tra lại hoặc chuyển về tính lại; không được tiếp tục áp dụng như thể dữ liệu chưa thay đổi.

Các mốc thời gian cần tách rõ:

- Ngày kết quả có hiệu lực học vụ.
- Ngày hệ thống tiếp nhận kết quả.
- Ngày đánh giá lại.
- Ngày ban hành quyết định.
- Ngày kết thúc hiệu lực cảnh báo.

Một quyết định hồi tố có ngày hiệu lực sớm hơn ngày ban hành vẫn phải giữ được cả hai ngày. Không chỉnh ngày ban hành cũ để che việc xử lý muộn.

### 10.2. Gửi lặp, đến sai thứ tự và xử lý lại

Cùng một quyết định phúc khảo có thể được gửi nhiều lần. Hệ thống phải nhận biết mã quyết định và phiên bản đã xử lý, không tạo nhiều hồ sơ thu hồi hoặc gửi thông báo kết thúc lặp.

Nếu bản điều chỉnh cũ đến sau bản mới, kiểm tra quan hệ phiên bản và thẩm quyền; không dùng thời gian nhận sự kiện làm tiêu chí duy nhất để chọn kết quả.

Nếu cần xử lý lại do lỗi đồng bộ, dùng lại quyết định đã ban hành. Không ban hành quyết định mới chỉ vì một màn hình chưa nhận được trạng thái.

### 10.3. Đối soát sau cập nhật

Các kiểm tra hữu ích gồm:

- Cảnh báo đã kết thúc nhưng còn khóa đăng ký do đúng cảnh báo đó.
- Cảnh báo còn hiệu lực dù đã có quyết định kết thúc.
- GPA hiển thị không cùng phiên bản với GPA dùng trong quyết định.
- Lịch sử thiếu liên kết tới kết quả điều chỉnh.
- Số lần cảnh báo liên tiếp của các kỳ sau chưa được đánh giá lại dù bị ảnh hưởng.
- Báo cáo đang đếm cảnh báo đã thu hồi như cảnh báo hiệu lực.

Đối soát phát hiện sai lệch để xử lý, không tự suy ra một quyết định học vụ khi chưa có đủ căn cứ.

## 11. Tiêu chí nghiệm thu theo nghiệp vụ

| Ca kiểm tra | Kết quả cần quan sát |
|---|---|
| Đơn phúc khảo mới được tiếp nhận | Không kết thúc cảnh báo; trạng thái xử lý đơn được theo dõi riêng |
| Điểm sửa đã công bố nhưng vẫn còn một nguyên nhân | Cảnh báo còn hiệu lực; lý do được cập nhật đúng |
| Tất cả nguyên nhân hết nhưng chưa được duyệt | Có đề xuất, chưa thể hiện như quyết định kết thúc đã có hiệu lực |
| Quyết định kết thúc đã duyệt | Hiệu lực và lịch sử đúng; chỉ các hạn chế có căn cứ liên quan được gỡ |
| Điểm đúng bằng ngưỡng GPA 1,20 hoặc 1,50 trong ví dụ | Không vi phạm điều kiện “nhỏ hơn” tương ứng; vẫn kiểm tra điều kiện khác |
| Tín chỉ không đạt đúng bằng 6 trong ví dụ | Vẫn vi phạm điều kiện “lớn hơn hoặc bằng 6” |
| Giá trị GPA làm tròn hiển thị bằng ngưỡng nhưng giá trị thực thấp hơn | So sánh theo quy tắc đã chốt, không theo số hiển thị |
| Sự kiện điều chỉnh được gửi hai lần | Một kết quả xử lý cho cùng căn cứ; không nhân bản quyết định/thông báo |
| Có phiên bản điểm mới trước khi duyệt | Phát hiện dữ liệu đã đổi, tính lại hoặc chặn quyết định lỗi thời |
| Học lại ở kỳ sau | Không tự viết lại GPA kỳ cũ; áp đúng quy tắc chọn điểm và phạm vi thời gian |
| Công nhận tín chỉ không tính GPA | Cập nhật tiến độ đúng, không bịa điểm để làm GPA tăng |
| Có hai chương trình học song song | Chỉ cập nhật đúng phạm vi; đánh giá chương trình còn lại nếu thực sự chịu ảnh hưởng |
| Người học đăng ký lại sau kết thúc cảnh báo | Vẫn kiểm tra tiên quyết, trùng lịch, sức chứa, suất cuối và danh sách chờ |
| Một nơi sử dụng trạng thái chưa đồng bộ | Quyết định không bị mất; chênh lệch được ghi nhận và có thể xử lý lại |

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Vừa tiếp nhận đơn phúc khảo đã tắt cảnh báo | Nhầm yêu cầu xem xét với kết quả có hiệu lực; mở quyền học tập khi chưa đủ căn cứ | Sai: trạng thái đơn = đã nộp → cảnh báo kết thúc. Đúng: theo dõi đơn riêng, chỉ nhận quyết định và kết quả được công bố để tính lại |
| Hai GPA vượt ngưỡng nên bỏ qua tín chỉ không đạt | Chỉ kiểm tra lý do thuận lợi; còn 6 tín chỉ không đạt vẫn vi phạm HV-K2025-v2 | Lập bảng đúng/sai/chưa xác định cho từng điều kiện; chỉ đề xuất kết thúc khi tất cả nguyên nhân hết và đủ điều kiện khác |
| Tăng mẫu số tích lũy 48 thành 51 khi sửa điểm EDU203 | Đếm lần sửa như một lần học mới; làm sai GPA và quyết định | Giữ mẫu số 48, chỉ thay tích điểm thêm 7,5 vì 3 tín chỉ đã có trong tập tính; học lại là lần đăng ký khác và phải theo quy tắc riêng |
| Lấy điểm EX-02 hoặc điểm học lại mới nhất thay trực tiếp điểm học phần cũ | Nhầm lần thi với kết quả tổng hợp, hoặc trộn kỳ học; viết lại sai căn cứ cảnh báo quá khứ | Truy REG-125, tính lại cấu trúc đánh giá, chọn đúng phiên bản kết quả học phần; học lại kỳ sau không tự sửa GPA kỳ cũ |
| Dùng chính sách mới nhất và GPA đã làm tròn để xét lại kỳ cũ | Bỏ qua phiên bản, quy định chuyển tiếp và dấu so sánh; kết luận thay đổi dù dữ kiện gốc không đổi | Ghi cơ sở, kỳ, chương trình/khóa, phiên bản chính sách và căn cứ chọn; so sánh giá trị chưa làm tròn trong ví dụ, như 1,196 vẫn nhỏ hơn 1,20 |
| Xóa cảnh báo sau thu hồi hoặc đặt mọi khóa đăng ký về không | Nhầm hiệu lực hiện tại với lịch sử và quyền phát sinh; mất chứng cứ, gỡ cả khóa không liên quan | Lưu cảnh báo cũ và quyết định kết thúc; gỡ hạn chế theo đúng mã nguồn cảnh báo, giữ khóa học phí hoặc quyết định độc lập còn hiệu lực |
| Duyệt R7 dù R8 đã có hiệu lực, hoặc tạo thu hồi mới khi gửi lặp | Không kiểm tra phiên bản và mã căn cứ; quyết định lỗi thời hoặc thông báo trùng | Kiểm tra lại phiên bản ngay trước duyệt; dùng mã quyết định/phiên bản để nhận biết đã xử lý, đồng bộ lại bằng quyết định cũ |

## Bài thực hành

Các bài độc lập, không cộng dồn dữ liệu. Bài 1–3 dùng An Phú, CT-K2025-v1 và HV-K2025-v2 của sản phẩm mẫu: cảnh báo nếu GPA kỳ < 1,20 hoặc GPA tích lũy < 1,50 hoặc tín chỉ không đạt ≥ 6; sửa sai dùng cùng chính sách, đủ căn cứ vẫn cần phê duyệt. So sánh giá trị chưa làm tròn. Bài 4 bổ sung chính sách tiến độ riêng được nêu trong đề.

### Bài 1. Tính lại căn cứ sau sửa điểm

SV-081 có 12 tín chỉ tính GPA kỳ, tổng tích điểm kỳ 13,2; tích lũy 36 tín chỉ đã gồm kỳ này, tổng tích điểm tích lũy 52,2; tín chỉ không đạt trong kỳ là 6. Một học phần 3 tín chỉ thuộc đúng lần đăng ký kỳ đang xét được sửa điểm học phần có hiệu lực từ 0 lên 2,0. Không có học lại, công nhận tín chỉ hoặc kết quả còn chờ; 2,0 là đạt. Chưa có phê duyệt thu hồi.

**Đầu ra:** Bảng trước/sau của hai GPA và tín chỉ không đạt, ba phép so sánh điều kiện, đề xuất xử lý cùng trạng thái cảnh báo tại thời điểm này; giải thích mẫu số.

### Bài 2. Kiểm chứng biên làm tròn và dấu so sánh

SV-082 có kết quả điều chỉnh đã hiệu lực và dữ liệu đầy đủ: GPA kỳ chính xác 1,196, màn hình làm tròn hai chữ số thành 1,20; GPA tích lũy chính xác 1,50; tín chỉ không đạt 3. Không có điều kiện bổ sung ngoài ba điều kiện HV-K2025-v2.

**Đầu ra:** Bảng ba điều kiện đúng/sai, kết luận giữ/kết thúc và lý do. Sau đó xét một biến thể độc lập chỉ đổi GPA kỳ chính xác thành 1,20: nêu điều kiện nào thay đổi, bước phê duyệt nào vẫn phải giữ. Không dùng số hiển thị để suy ngược giá trị chính xác.

### Bài 3. Chặn quyết định từ phiên bản lỗi thời

SV-083 đang có cảnh báo CB-083. T1: hồ sơ DG-083 được tính từ R7, cả ba nguyên nhân hết và đang chờ duyệt. T2: R8 thay R7 có hiệu lực, xác định GPA kỳ 1,10; GPA tích lũy 1,70; tín chỉ không đạt 3. T3: người duyệt mở đề xuất R7. T4: thông báo của chính R8 được gửi lại lần hai với cùng mã căn cứ. Chưa có quyết định kết thúc nào được ban hành.

**Đầu ra:** Nhật ký xử lý T1–T4, phiên bản được dùng, trạng thái hồ sơ/cảnh báo và cách tránh nhân bản lần xét hoặc thông báo khi nhận lặp. Nêu nội dung cần trả lại cho người duyệt tại T3.

### Bài 4. Tách công nhận tín chỉ, cảnh báo GPA và quyền đăng ký

SV-310 ở An Phú, CT-K2025-v1 có hai cảnh báo độc lập. CB-GPA dùng HV-K2025-v2; GPA kỳ 1,50, GPA tích lũy 1,40 và tín chỉ không đạt 0. CB-TD dùng chính sách tiến độ giả định TD-K2025-v1: cảnh báo khi tín chỉ hoàn thành được tính vào chương trình < 60; đủ 60 thì được đề xuất kết thúc, cần phê duyệt. Trước điều chỉnh đã hoàn thành 57 tín chỉ.

Quyết định CN-310 có hiệu lực công nhận EDU203, 3 tín chỉ chưa có trong 57, vào đúng CT-K2025-v1; quyết định ghi rõ không tính GPA và được dùng để thỏa tiên quyết EDU203 của EDU401. Đề xuất kết thúc CB-TD sau đó được người có thẩm quyền phê duyệt. Người học muốn vào lớp EDU401-HK2-A, nhưng lớp này trùng lịch với một lớp đã xác nhận; đã đủ sức chứa, SV-310 ở vị trí 3 danh sách chờ. Cơ sở không cho học trùng lịch và không cho vượt sức chứa, không có ngoại lệ được duyệt.

**Đầu ra:** Bảng kết luận cho từng cảnh báo và yêu cầu đăng ký; chỉ rõ chỉ số nào đổi/không đổi, căn cứ chính sách và lịch sử cần giữ. Viết ít nhất ba tiêu chí Given–When–Then kiểm chứng không tạo điểm giả, không tự đăng ký và không vượt danh sách chờ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Tích điểm tăng 3 × (2,0 − 0) = 6,0. GPA kỳ từ 13,2 / 12 = 1,10 thành 19,2 / 12 = 1,60; GPA tích lũy từ 52,2 / 36 = 1,45 thành 58,2 / 36 ≈ 1,61667; tín chỉ không đạt từ 6 xuống 3. Ba điều kiện sau đều sai, đủ căn cứ đề xuất thu hồi nhưng cảnh báo chưa được coi là đã kết thúc trước phê duyệt. Giữ mẫu số 12 và 36 vì đang sửa kết quả của 3 tín chỉ đã được tính, không thêm một lần đăng ký. Số thập phân hiển thị của GPA tích lũy là xấp xỉ, phép so sánh dùng phân số 58,2 / 36.

**Bài 2.** Với 1,196: điều kiện GPA kỳ < 1,20 đúng; GPA tích lũy < 1,50 sai vì bằng ngưỡng; tín chỉ không đạt ≥ 6 sai vì chỉ có 3. Giữ cảnh báo do còn nguyên nhân GPA kỳ, dù màn hình hiện 1,20. Ở biến thể GPA kỳ chính xác 1,20, cả ba điều kiện đều sai; có thể đề xuất kết thúc nhưng vẫn phải kiểm tra thẩm quyền và phê duyệt. Dấu “<” không bao gồm trường hợp bằng ngưỡng.

**Bài 3.** T1 lưu đề xuất từ R7, cảnh báo còn hiệu lực. T2 đánh dấu căn cứ của đề xuất không còn hiện hành, mở lại bước tính và lưu R8. T3 chặn duyệt đề xuất R7, trả bảng so sánh mới: GPA kỳ 1,10 < 1,20 nên giữ CB-083; lưu lần xét và lý do không kết thúc. T4 nhận diện cùng mã căn cứ/phiên bản R8 đã xử lý và ghi nhận nhận lặp, không tạo thêm lần xét nghiệp vụ hay thông báo kết thúc. R7 và R8 vẫn nằm trong lịch sử để giải thích vì sao đề xuất ban đầu không được duyệt; không cần phát hành thu hồi vì chưa từng có quyết định kết thúc.

**Bài 4.** Tín chỉ hoàn thành tăng 57 + 3 = 60, nên điều kiện của CB-TD hết và cảnh báo tiến độ kết thúc theo quyết định đã duyệt, với ngày hiệu lực mà TD-K2025-v1 quy định. CB-GPA vẫn hiệu lực vì GPA tích lũy 1,40 < 1,50; không thêm điểm hoặc mẫu số GPA từ CN-310. Tiên quyết EDU203 của EDU401 được thỏa theo quyết định và CT-K2025-v1, nhưng yêu cầu vào EDU401-HK2-A không được xác nhận: còn trùng lịch và lớp đã đầy; giữ vị trí chờ theo quy trình, không bỏ qua hai người đứng trước. Lưu CN-310, ánh xạ học phần nguồn/đích, CT-K2025-v1, TD-K2025-v1, HV-K2025-v2, căn cứ của từng lần xét và quyết định kết thúc CB-TD.

Ba tiêu chí chấp nhận có thể là:

- Given CN-310 không tính GPA; When đánh giá lại; Then tín chỉ hoàn thành bằng 60 nhưng GPA tích lũy vẫn 1,40 và CB-GPA vẫn hiệu lực, vì công nhận không phải một điểm đạt mới.
- Given CB-TD đã kết thúc và EDU203 thỏa tiên quyết; When xin EDU401-HK2-A còn trùng lịch; Then không tạo lần đăng ký đã xác nhận, vì kết thúc cảnh báo không miễn kiểm tra lịch.
- Given lớp đầy và người học ở vị trí chờ 3; When nhận quyết định kết thúc CB-TD; Then không tăng số đã đăng ký hoặc vượt vị trí chờ, vì quyết định này không cấp thêm sức chứa hay ưu tiên ngoại lệ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã nộp phúc khảo” không đủ để chấm dứt cảnh báo?
2. Cần thông tin nào để không nhầm điểm thi, điểm học phần và điểm của lần học lại?
3. Sau điều chỉnh, hai GPA đã đạt ngưỡng nhưng vẫn còn 6 tín chỉ không đạt trong chính sách ví dụ. Cảnh báo được kết thúc không?
4. Kết quả phúc khảo có hiệu lực sau khi lớp học phần kỳ tới hết chỗ. Có được tự thêm người học vào lớp không?
5. Một cảnh báo đã bị thu hồi hồi tố. Quyết định thôi học được ban hành sau cảnh báo đó có tự mất hiệu lực không?
6. Cần lưu gì để hai năm sau giải thích được vì sao cảnh báo xuất hiện rồi được kết thúc?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đơn mới là yêu cầu xem xét, chưa thay đổi kết quả có hiệu lực. Cơ chế tạm dừng, nếu có, phải theo quy định riêng.
2. Cần định danh học phần, lớp học phần, kỳ học, lần đăng ký, lần thi, phiên bản kết quả và quy tắc xác định kết quả cuối cùng. Các khóa này tách từng lần học/thi; quy tắc tổng hợp cho biết điểm thi có thực sự làm đổi điểm học phần dùng trong GPA hay không.
3. Không. Điều kiện tín chỉ không đạt vẫn đúng; chính sách ví dụ chỉ cần một điều kiện đúng để cảnh báo.
4. Không mặc định. Phải xử lý theo sức chứa, danh sách chờ và quy trình ngoại lệ được phép, đồng thời kiểm tra các điều kiện đăng ký khác.
5. Không tự động. Quyết định liên quan phải được xem xét bằng thủ tục và thẩm quyền tương ứng, vì thu hồi một căn cứ không tự thay thế quyết định thôi học đã ban hành.
6. Lưu dữ liệu và chỉ số trước/sau, phiên bản chính sách/chương trình, nguồn điều chỉnh, các lần xét, quyết định, ngày hiệu lực và lịch sử đồng bộ. Nhờ vậy có thể tái hiện phép xét và phân biệt việc thu hồi do sửa sai với việc thoát cảnh báo từ một kỳ mới.

</details>

## Checklist nghiệm thu

- [ ] Xác định được cơ sở, người học, chương trình áp dụng cho khóa, kỳ xét và đúng mã cảnh báo; không cập nhật nhầm chương trình học song song.
- [ ] Căn cứ điều chỉnh đã được công bố có hiệu lực, đúng thẩm quyền và chưa bị thay thế; đơn phúc khảo hoặc điểm nháp không đủ điều kiện.
- [ ] Truy được học phần, lớp học phần, kỳ học, lần đăng ký và lần thi liên quan; điểm dùng trong GPA là kết quả học phần hợp lệ.
- [ ] Hồ sơ lưu phiên bản chính sách và căn cứ chọn phiên bản khi xét lại; không mặc định dùng bản mới nhất.
- [ ] Tính lại toàn bộ điều kiện từ cùng tập dữ liệu, với mẫu số và quy tắc học lại/công nhận tín chỉ đúng; không coi dữ liệu thiếu là không vi phạm.
- [ ] Kiểm thử đúng dấu so sánh ở ngưỡng, GPA chưa làm tròn và trường hợp còn một nguyên nhân cảnh báo.
- [ ] Đề xuất chưa duyệt không hiển thị như đã kết thúc; trước duyệt phát hiện được phiên bản căn cứ đã đổi.
- [ ] Quyết định giữ riêng ngày ban hành, ngày hiệu lực, lý do và liên kết cảnh báo cũ; thu hồi không xóa lịch sử.
- [ ] Chỉ gỡ hạn chế có nguồn từ cảnh báo đã kết thúc; kiểm tra lại tiên quyết theo khóa, lịch, suất cuối và danh sách chờ trước đăng ký.
- [ ] Gửi lặp, đến sai thứ tự và đồng bộ lại không nhân bản quyết định; đối soát được nơi đang dùng trạng thái cũ.
- [ ] Quyết định thôi học, học bổng, học phí hoặc xét tốt nghiệp có liên quan được đưa vào danh sách xem xét riêng, không tự hủy hay tự hoàn phí.
- [ ] Thông báo và báo cáo dùng đúng trạng thái hiệu lực, đúng quyền truy cập; thông tin điểm và phúc khảo không lộ cho người không có nhiệm vụ.

## 13. Kết luận

Một quy trình chấm dứt cảnh báo đáng tin cậy phải nối được bốn lớp: **kết quả đã có hiệu lực → phép đánh giá đúng phiên bản → quyết định đúng thẩm quyền → cập nhật quyền và nghĩa vụ đúng phạm vi**.

Điều cần bảo vệ đồng thời là quyền lợi hiện tại của người học và khả năng giải thích lịch sử. Không để cảnh báo sai tiếp tục gây hạn chế, nhưng cũng không xóa dấu vết, bỏ qua nguyên nhân còn lại hoặc tự phục hồi những quyền cần một quyết định riêng.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra cứu nội dung đánh giá kết quả học tập, xử lý kết quả học tập, công nhận kết quả và trách nhiệm ban hành quy định cụ thể của cơ sở; kiểm tra văn bản sửa đổi, thay thế và quy chế áp dụng cho đúng khóa trước khi phân tích hệ thống thật. Nguồn tra cứu chính thức: [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
2. **European Commission — ECTS Users’ Guide (2015).** Tra cứu cách ghi nhận kết quả, công nhận tín chỉ và bảng điểm để phân biệt thay đổi hoàn thành học phần với thay đổi GPA; đây là nguồn đối chiếu quản lý tín chỉ, không đặt ngưỡng cảnh báo cho An Phú hay thay quy chế Việt Nam. Nguồn chính thức: [Publications Office of the European Union](https://op.europa.eu/), tìm đúng tên tài liệu và năm.
3. **1EdTech Consortium — Comprehensive Learner Record (CLR) Standard, version 2.0.** Tra cứu cấu trúc bản ghi thành tích, kết quả và đơn vị phát hành khi thiết kế dữ liệu trao đổi sau điều chỉnh; chuẩn này hỗ trợ truy nguyên hồ sơ, không quyết định thẩm quyền thu hồi hoặc ngày hiệu lực cảnh báo. Nguồn chính thức: [1EdTech](https://www.1edtech.org/), mục tiêu chuẩn CLR.
