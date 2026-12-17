# Tổng hợp bộ hợp đồng từ báo giá và quyết định thẩm định

> Bộ hợp đồng đúng không phải là một tập PDF có tổng phí khớp báo giá: từng người, quyền lợi, giới hạn, điều kiện riêng và phiên bản tài liệu phải nối được với phương án đã được thẩm định và chấp thuận. Tổng hợp tài liệu là bước chuyển hóa căn cứ nghiệp vụ thành nội dung có thể giao, lưu và truy nguyên, không phải quyền tự sửa quyết định hay tự xác lập thời điểm bảo hiểm có hiệu lực.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt bộ tài liệu giao khách hàng, hồ sơ căn cứ nội bộ và dữ liệu quản lý hợp đồng.
- Lập ma trận nguồn cho từng trường hợp đồng, thay vì chọn tùy ý giữa báo giá và quyết định thẩm định.
- Đối chiếu phương án sau thẩm định với phản hồi đúng người, đúng phạm vi và đúng phiên bản.
- Xác định thành phần bắt buộc, có điều kiện và không được đưa vào bộ giao khách hàng theo từng sản phẩm, kênh và đối tượng.
- Đặc tả luồng dựng, kiểm tra, phê duyệt và bàn giao một bộ hợp đồng có thể truy nguyên.
- Xử lý bổ sung, yêu cầu trùng, kết quả muộn và thay đổi đồng thời mà không phát hành từ căn cứ lỗi thời.
- Giữ liên kết tới phiên bản hợp đồng và cấu trúc hạn mức để hỗ trợ giải quyết quyền lợi về sau.

## 1. Phạm vi: tổng hợp đúng nội dung, không thẩm định lại rủi ro

Bài này dành cho BA phân tích nghiệp vụ phát hành hợp đồng. Kiến thức BA nền tảng như cách viết yêu cầu, phỏng vấn và vẽ quy trình không được trình bày lại. Trọng tâm là trả lời một câu hỏi: **Từ những nguồn đã có thẩm quyền, làm thế nào tạo ra đúng bộ hợp đồng cho đúng hồ sơ?**

Đầu vào không chỉ có báo giá và một nhãn “đồng ý bảo hiểm”. Thực tế còn có hồ sơ yêu cầu, các chủ thể, phương án sau thẩm định, điều kiện riêng, chứng cứ chấp thuận, quy tắc sản phẩm, mẫu tài liệu, phí và điều kiện trước phát hành. Nếu thiếu quan hệ giữa chúng, hệ thống có thể in đẹp nhưng sai nghĩa.

### 1.1 Căn cứ đọc và giới hạn suy luận

Điều 17 Luật Kinh doanh bảo hiểm, trong văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026, xác định các nhóm nội dung chủ yếu của hợp đồng, gồm các bên, đối tượng, mức bảo vệ, quyền lợi, điều khoản, thời hạn và phí. Điều 18 đề cập hình thức văn bản và bằng chứng giao kết. Điều 19 đặt yêu cầu đối với việc thể hiện, giải thích và xác nhận hiểu điều khoản loại trừ. Đây là căn cứ để rà soát phạm vi nội dung, không phải đặc tả thuật toán tổng hợp tài liệu. [Nguồn luật chính thức](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=11).

AIA công bố những nhóm kết quả thẩm định khác nhau, trong đó có điều chỉnh phí hoặc điều kiện bảo hiểm. Thông tin này giúp đặt câu hỏi về khác biệt giữa đề nghị ban đầu và kết quả được duyệt; không dùng bài giới thiệu làm bảng quy tắc nhận rủi ro. [Nguồn AIA](https://www.aia.com.vn/vi/song-khoe/loi-khuyen/tai-chinh/tham-dinh-bao-hiem.html).

Hướng dẫn PRUOnline ngày 15/07/2025, mục 9.1.6–9.1.7, minh họa việc xem, tải và xác nhận bộ hợp đồng điện tử. Đây là ví dụ giao nhận tài liệu của một dịch vụ cụ thể, không chứng minh mọi doanh nghiệp dùng cùng cấu trúc bộ hợp đồng hoặc cùng cơ chế xác nhận. [Nguồn Prudential](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/pruonline/huong-dan-su-dung-website-pruonline.pdf#page=36).

Các mã, sản phẩm, phí, điều kiện, thời hạn, phân quyền và bản ghi dưới đây **đều là dữ kiện học tập giả lập**. Khi triển khai thật, phải đối chiếu quy tắc sản phẩm, hồ sơ pháp lý, thỏa thuận áp dụng và các phê duyệt liên quan. Không xem ví dụ là hướng dẫn pháp lý hoặc quyết định chuyên môn đối với khách hàng thật.

### 1.2 Đầu ra và điểm dừng

Đầu ra của chức năng tổng hợp nên có ba phần tách biệt:

1. Nội dung có cấu trúc đã được kiểm tra, sẵn sàng cung cấp cho tác vụ phát hành.
2. Bộ tài liệu và danh mục thành phần, thể hiện đúng nội dung đó.
3. Bản ghi căn cứ, kết quả kiểm tra và bàn giao, để người nhận biết đang tiếp nhận điều gì.

“Dựng xong”, “đã duyệt nội dung”, “đã phát hành”, “đã giao”, “đã xác nhận nhận” và “đã có hiệu lực” là các kết quả khác nhau. Không tự suy từ trạng thái kỹ thuật tạo tệp sang kết luận về giao kết hay nghĩa vụ bảo hiểm. Khi các bên có tranh chấp về hiệu lực, BA cần bảo toàn bằng chứng và chuyển người có thẩm quyền xem xét, không để nút in lại tự giải quyết.

## 2. Ba bộ thông tin không được nhập làm một

| Lớp thông tin | Mục đích | Ví dụ giả lập | Ranh giới cần giữ |
|---|---|---|---|
| Bộ giao khách hàng | Thể hiện nội dung và tài liệu được phép cung cấp cho đúng người nhận | Trang thông tin hợp đồng, quy tắc, phụ lục điều kiện riêng, tài liệu theo cấu hình sản phẩm | Không chứa toàn bộ hồ sơ y khoa, nhận xét nội bộ hoặc ý kiến tái bảo hiểm chỉ vì chúng có trong hồ sơ gốc |
| Hồ sơ căn cứ nội bộ | Chứng minh vì sao nội dung được đưa vào bộ hợp đồng | Quyết định thẩm định, ma trận quyền, báo cáo đối chiếu, bằng chứng giải thích và phản hồi | Cần truy nguyên nhưng không đồng nghĩa được gửi mọi tài liệu ra ngoài |
| Dữ liệu quản lý hợp đồng | Phục vụ thu phí, thay đổi, tái tục, quyền lợi và báo cáo | Quyền lợi theo người, phiên bản hiệu lực, mã hạn mức chung, kỳ phí | Không chỉ lưu một tệp PDF rồi yêu cầu các bộ phận tự đọc lại bằng mắt |

Một tài liệu có thể xuất hiện ở hơn một lớp nếu có căn cứ và quyền phù hợp. Tuy nhiên, quyết định này phải được cấu hình rõ. Không lấy nguyên một thư mục chứa hồ sơ thẩm định rồi nén thành “bộ hợp đồng”.

Ví dụ, bản khai được ký có thể là thành phần của hồ sơ hợp đồng theo sản phẩm. Kết luận phân tích nội bộ về mức độ rủi ro có thể chỉ là căn cứ tham chiếu. BA phải hỏi tài liệu nào được đưa vào bộ giao, dưới hình thức nào, cho ai và vì sao; không suy luận từ tên tệp.

### 2.1 Báo giá giữ vai trò gì sau thẩm định?

Báo giá ban đầu thường ghi một đề nghị và các giả định. Sau thẩm định có thể thay đổi số tiền bảo hiểm, phạm vi quyền lợi, phí hoặc điều kiện riêng. Báo giá cũ vẫn có ích để giải thích diễn biến nhưng không được âm thầm biến thành nội dung cuối cùng.

Ngược lại, không phải cứ có quyết định thẩm định mới là được lấy mọi giá trị trong đó thay cho phần khách hàng đã chọn. Quyết định có thể chỉ cho phép một phương án thay thế mà khách hàng chưa chấp thuận. Nếu nguồn chưa thống nhất, đầu ra đúng là **chặn và nêu điểm thiếu**, không phải chọn nguồn có thời gian cập nhật lớn nhất.

### 2.2 Tách danh mục thành phần khỏi tổng số tệp

Một bộ có mười tệp chưa chắc đủ hơn bộ có sáu tệp. Phải biết từng tệp có chức năng gì, phiên bản nào, áp dụng cho người hoặc quyền lợi nào, tài liệu nào thay thế tài liệu nào và thành phần nào không áp dụng.

Danh mục thành phần, gọi ngắn là **manifest**, là bản liệt kê có kiểm soát của một bộ cụ thể. Nó không nhất thiết là tài liệu pháp lý riêng gửi khách hàng; trong thiết kế dưới đây, nó là công cụ kiểm tra nội bộ và đối chiếu giao nhận.

## 3. Lập ma trận nguồn ở mức trường nghiệp vụ

Một nhãn “nguồn chính” cho toàn bộ hợp đồng là quá thô. Thông tin chủ thể, quyền lợi, phí, loại trừ và ngày hiệu lực có thể có các nguồn được phê duyệt khác nhau.

| Nhóm trường | Nguồn cần xác định | Kiểm tra tối thiểu | Khi mâu thuẫn |
|---|---|---|---|
| Bên mua | Hồ sơ định danh và tư cách đã được chốt cho lần phát hành | Đúng mã chủ thể, vai trò, bản khai và quyền đại diện | Không lấy người nộp tiền hoặc người gửi tệp thay bên mua |
| Người được bảo hiểm | Danh sách theo phương án được duyệt | Đúng người, đúng quyền lợi, đúng quan hệ | Chặn nếu quyết định không bao phủ người đang ghép |
| Người thụ hưởng | Chỉ định áp dụng cho quyền lợi và sự kiện tương ứng | Danh tính, tỷ lệ, điều kiện và xác nhận cần thiết | Không tự sao chép chỉ định từ quyền lợi khác |
| Sản phẩm và quyền lợi | Phương án cuối đã được duyệt, khách hàng chấp thuận khi cần | Mã, phiên bản, người, mức bảo vệ, thời hạn | Không trộn các dòng từ hai phương án không cùng được chấp thuận |
| Điều kiện riêng | Quyết định đúng thẩm quyền và văn bản điều kiện đã được kiểm soát | Nội dung đầy đủ, mã phiên bản, phạm vi áp dụng | Không để mẫu chung xóa hoặc nới rộng điều kiện riêng |
| Phí | Kết quả tính phí theo căn cứ được phép dùng | Cơ sở, tỷ lệ, đơn vị, kỳ phí, làm tròn và khoản tăng | Chặn nếu chỉ khớp tổng mà sai phân rã |
| Điều khoản chung | Cấu hình sản phẩm và quy định chuyển tiếp áp dụng | Phiên bản, ngôn ngữ, ngày áp dụng, mẫu được phép | Không tự lấy bản mới nhất trên danh mục công bố |
| Thời hạn và hiệu lực | Căn cứ được duyệt theo sản phẩm và hồ sơ | Phân biệt ngày tạo, ngày phát hành, ngày bắt đầu bảo vệ | Không dùng ngày dựng PDF thay ngày hiệu lực |
| Thành phần bộ giao | Quy tắc thành phần theo sản phẩm/kênh/đối tượng | Bắt buộc, có điều kiện, không áp dụng, quyền người nhận | Không coi tệp tồn tại là đủ điều kiện đưa vào bộ |

Ma trận cần chỉ rõ ai giải quyết từng loại xung đột. Chuyên viên phát hành có thể được phép sửa lỗi trình bày theo quy trình, nhưng không mặc nhiên có quyền đổi số tiền bảo hiểm hoặc kết luận rằng khách hàng đã đồng ý một loại trừ.

### 3.1 Một giá trị cần có cả nguồn lẫn ý nghĩa

Với số `300.000.000`, phải lưu được đó là:

- Số tiền bảo hiểm, giới hạn năm hay giới hạn cho một lần xảy ra sự kiện?
- Áp dụng cho ai, quyền lợi nào, đồng tiền nào và kỳ bảo hiểm nào?
- Có bị một giới hạn chung bao ngoài hoặc giới hạn phụ bên trong chi phối không?
- Được lấy từ tài liệu nào, dòng nào và phiên bản nào?

Cùng một con số nhưng sai loại giới hạn vẫn làm hợp đồng sai. Thêm đơn vị hiển thị không thay được việc mô hình hóa đúng ý nghĩa.

### 3.2 Thông tin thay đổi nhưng chưa được chốt

Nếu khách hàng gửi địa chỉ liên hệ mới khi bộ đang dựng, cần phân biệt địa chỉ liên hệ với địa điểm rủi ro. Một chỉnh sửa liên hệ có thể có quy trình xác minh riêng; đổi địa điểm tài sản được bảo hiểm có thể ảnh hưởng phương án thẩm định. Không đưa thay đổi chưa duyệt vào hợp đồng chỉ vì hệ thống CRM hiện đang hiển thị nó.

Giữ giá trị đã dùng trong ảnh chụp nguồn và ghi nhận yêu cầu thay đổi riêng. Sau khi có kết quả phù hợp, tạo lần tổng hợp mới hoặc chuyển quy trình điều chỉnh theo đúng giai đoạn. Không sửa ngầm bộ cũ rồi giữ nguyên mã phiên bản.

## 4. Chốt phương án trước khi chọn tài liệu

Trước khi gọi tác vụ dựng bộ, nên có một bản đối chiếu ít nhất bốn cột: đề nghị ban đầu, kết quả thẩm định, phương án đã trình bày và phản hồi được ghi nhận. Cột thứ năm là giá trị dự kiến đưa vào hợp đồng.

| Câu hỏi | Dấu hiệu chưa đủ căn cứ |
|---|---|
| Quyết định này xét đúng hồ sơ và bộ khai báo nào? | Có mã hồ sơ nhưng không có phiên bản, hoặc chỉ dẫn tới bản khai đã bị thay thế |
| Quyết định áp dụng cho toàn bộ hay một phần phương án? | Một dòng “chấp nhận” chung nhưng có quyền lợi vẫn đang chờ |
| Các thay đổi đã được trình bày trong một gói có thể nhận diện chưa? | Thư nói phí nhưng không thể hiện quyền lợi giảm hoặc loại trừ riêng |
| Ai đã phản hồi, với tư cách gì? | Đại lý bấm thay, người nộp tiền xác nhận hoặc một người được bảo hiểm đồng ý thay mọi người |
| Phản hồi có đúng nội dung và còn được sử dụng ở bước này không? | Chấp thuận v2 nhưng bộ dựng từ v3; phí như nhau nên bị bỏ qua khác biệt |
| Điều kiện trước phát hành đã đạt đúng căn cứ chưa? | Đã nhận tiền tổng nhưng phân bổ chưa rõ; còn yêu cầu bổ sung đang mở |

Không phải sản phẩm nào cũng yêu cầu các chữ ký giống nhau. Ma trận xác nhận cần theo đúng loại hợp đồng, vai trò và nội dung. Trong ví dụ, các điều kiện về phản hồi đã được giả định rõ để người học tập trung vào việc tổng hợp, không tự đặt thêm quy tắc pháp lý.

### 4.1 Chấp thuận cả gói và chấp thuận một phần

Nếu sản phẩm không cho tách một gói quyền lợi, phản hồi đồng ý một dòng chưa đủ để tổng hợp phần còn lại. Nếu cho tách, cần phương án được duyệt cho cách tách, giá tương ứng và bộ chứng cứ phù hợp. Không ghép các dòng “có lợi nhất” từ nhiều lần chào thành một hợp đồng chưa từng được thẩm định hoặc chấp thuận.

### 4.2 Các kết quả chặn phải có người nhận việc

Thông báo “Dữ liệu không hợp lệ” không đủ cho vận hành. Kết quả nên nêu rõ nhóm thiếu, tài liệu hoặc trường liên quan, nguồn đang có, nguồn cần xác minh, người có trách nhiệm và điều kiện kiểm tra lại. Với thông tin nhạy cảm, nội dung hiển thị cần theo quyền; không đưa lý do chuyên môn chi tiết vào thông báo gửi một người không được phép xem.

## 5. Quy tắc chọn thành phần của bộ hợp đồng

BA nên xây dựng danh mục theo tổ hợp sản phẩm, phiên bản, kênh, hình thức giao và loại đối tượng. Bảng sau là **mẫu cấu hình học tập**, không phải bộ thành phần bắt buộc chung cho mọi hợp đồng.

| Thành phần giả lập | Khi cần chọn | Nội dung phải khớp | Điều không được làm |
|---|---|---|---|
| Trang thông tin hợp đồng | Có trong bộ mẫu của sản phẩm | Các bên, người được bảo hiểm, quyền lợi, phí, thời hạn | Tự điền từ báo giá ban đầu nếu phương án cuối đã đổi |
| Quy tắc sản phẩm chính | Sản phẩm chính được đưa vào phương án cuối | Đúng mã sản phẩm và phiên bản áp dụng | Chọn bản mới nhất chỉ vì ngày tạo bộ mới hơn |
| Điều khoản bổ trợ | Có quyền lợi bổ trợ được chấp nhận | Người, mã bổ trợ, phiên bản và phụ thuộc | Đính kèm cả điều khoản của quyền lợi đã bị loại khỏi phương án |
| Phụ lục điều kiện riêng | Có điều kiện riêng được duyệt và đủ căn cứ dùng | Toàn văn, phạm vi người/quyền lợi và mã phiên bản | Chỉ hiển thị mã loại trừ mà không có nội dung cần đọc |
| Bảng minh họa hoặc tài liệu phương án | Cấu hình sản phẩm yêu cầu | Đúng phương án cuối và giả định được nêu | Chèn bản tư vấn cũ với mức bảo vệ khác |
| Bản yêu cầu và xác nhận liên quan | Quy tắc bộ giao có yêu cầu | Bản cuối hợp lệ, đúng người và nội dung | Ghép bản khai nháp hoặc phiếu thiếu trang |
| Chứng từ phí | Cấu hình quy định cách cung cấp riêng hoặc trong bộ | Đúng giao dịch, số tiền, người nộp và phân bổ | Dùng ảnh chuyển khoản làm bằng chứng phân bổ đã hoàn tất |
| Tài liệu hướng dẫn | Được kiểm soát và phù hợp kênh | Phiên bản và nội dung không mâu thuẫn | Để tài liệu hướng dẫn tự mở rộng quyền lợi của hợp đồng |

### 5.1 Thành phần không áp dụng phải có lý do

Nếu không có loại trừ riêng thì manifest có thể ghi “không áp dụng” cho phụ lục đó, theo cấu hình. Điều này khác với “không tìm thấy tệp”. Tương tự, quyền lợi bị từ chối không được mất âm thầm khỏi bản đối chiếu: phải có căn cứ cho việc không đưa vào phương án cuối và trạng thái thông báo/phản hồi tương ứng.

### 5.2 Ngôn ngữ và thứ tự tài liệu

Một bộ song ngữ cần biết tài liệu nào là bản có giá trị theo thỏa thuận áp dụng, không tự quyết định bằng cách xếp tiếng Việt trước. Thứ tự hiển thị có thể giúp người đọc nhưng không tự tạo thứ tự ưu tiên pháp lý giữa các điều khoản.

Nếu điều khoản chung và phụ lục có vẻ mâu thuẫn, phải chuyển kiểm tra nội dung theo thẩm quyền. Không viết một quy tắc kỹ thuật “tệp đính kèm sau cùng luôn thắng” để thay cho việc xác định quan hệ của tài liệu.

## 6. Tổng hợp từ dữ liệu có cấu trúc, không sửa tay bản PDF

Luồng tổng hợp nên dùng một bộ dữ liệu đầu ra có cấu trúc, sau đó kết xuất thành tài liệu. Cùng bộ dữ liệu đó hỗ trợ lưu quản lý hợp đồng và đối chiếu bản in. Thiết kế cụ thể có thể khác nhau, nhưng các quy tắc nghiệp vụ cần kiểm thử được.

Ví dụ định dạng sau chỉ minh họa quan hệ dữ liệu, không phải lệnh thực thi:

```yaml
assemblyId: ASM-1104/02
application: APP-1104/v4
acceptedPlan: PLAN-1104/v3
underwritingDecision: UW-1104/D2
sourceSnapshot: SNAP-1104/r9
productRule: FAMILY-S/v5
componentRule: PACK-RULE/v3
documentTemplate: TEMPLATE-FAMILY/v4
contractData: CONTRACT-DATA/02
manifest: MAN-1104/02
status: REVIEWED_FOR_HANDOFF
```

Mã quy tắc sản phẩm, mã mẫu tài liệu và mã bộ dữ liệu là ba khái niệm khác nhau. Sửa font chữ của mẫu không tự thay quyền lợi; đổi quyền lợi cũng không thể chỉ cập nhật một dòng trong mẫu.

### 6.1 Kiểm tra theo ba tầng

1. **Đủ nguồn:** Có các quyết định, phản hồi, tài liệu và cấu hình cần thiết; không có nguồn đang bị chặn hoặc thiếu phiên bản.
2. **Đúng nghĩa:** Mỗi trường, phạm vi và phép tính phù hợp với nguồn được chọn; quan hệ giữa quyền lợi không bị mất.
3. **Đúng bản thể hiện:** Nội dung đã duyệt xuất hiện đúng trên tài liệu, không bị cắt, đảo cột, đổi đơn vị hoặc mất trang.

Tệp tồn tại chỉ giúp vượt một phần của tầng thứ ba. Bản dữ liệu đúng nhưng PDF bị mất trang phụ lục vẫn không đạt; PDF đẹp nhưng lấy nhầm quyền lợi cũng không đạt.

### 6.2 Kiểm tra tổng phí phải đi cùng phân rã

Cần đối chiếu phí theo từng người, quyền lợi, khoản tăng, kỳ phí và loại tiền. Không dùng duy nhất quy tắc `tổng trên hợp đồng = tổng trên báo giá`.

Ví dụ, giảm phí cơ bản 2 triệu và tăng thêm 2 triệu có thể giữ tổng không đổi. Nếu hệ thống vẫn ghi số tiền bảo hiểm cũ, kiểm tra tổng phí vẫn đạt nhưng quyền lợi sai. Khi dùng phí đơn vị hoặc tỷ lệ, phải rõ mẫu số: phần trăm phí, phần nghìn số tiền bảo hiểm và khoản cố định không thay thế lẫn nhau.

### 6.3 Quyền xem và quyền nhận bộ

Bên mua, người được bảo hiểm và người thụ hưởng không có cùng vai trò. Việc một người có quyền nhận thông tin về một quyền lợi không tự cho phép nhận toàn bộ dữ liệu của người khác. Bản giao theo đối tượng cần có quy tắc lựa chọn hoặc che thông tin đã được kiểm soát; không tự sửa nghĩa điều khoản khi che dữ liệu.

Không cho kết quả khám, ghi chú thẩm định hoặc tỷ lệ nhượng tái xuất hiện trong bộ khách hàng chỉ vì công cụ ghép tệp có quyền đọc chúng. Quyền truy cập nội bộ và quyền tiết lộ ra ngoài phải được kiểm tra riêng.

## 7. Phiên bản và thời gian: giữ nguyên căn cứ đã dùng

Một lần dựng cần ghi rõ ít nhất:

- Phiên bản hồ sơ yêu cầu và tập tài liệu nguồn.
- Phương án đã được khách hàng chấp thuận theo điều kiện áp dụng.
- Quyết định thẩm định, phạm vi, người duyệt và quyền sử dụng ở bước phát hành.
- Kết quả tính phí, sổ phân bổ và điều kiện trước phát hành.
- Quy tắc sản phẩm, quy tắc thành phần, mẫu và ngôn ngữ.
- Mã lần dựng, mã dữ liệu hợp đồng, danh mục tài liệu và kết quả kiểm tra.

### 7.1 Sáu mốc không đồng nghĩa

| Mốc | Ý nghĩa trong phân tích | Không được suy ra |
|---|---|---|
| Ngày báo giá | Mốc đề xuất theo bộ giả định | Ngày bắt đầu bảo vệ |
| Ngày quyết định thẩm định | Mốc phê duyệt chuyên môn theo phạm vi | Mọi điều kiện trước phát hành đã đạt |
| Thời điểm phản hồi | Mốc nhận phản hồi đúng phương án | Tác vụ phát hành đã hoàn tất |
| Thời điểm dựng tài liệu | Mốc tạo một bản thể hiện | Hợp đồng đã có hiệu lực |
| Thời điểm phát hành được xác nhận | Kết quả nghiệp vụ theo quy trình áp dụng | Mọi bên đã nhận và hiểu mọi tài liệu |
| Ngày/giờ hiệu lực | Căn cứ bảo vệ theo điều khoản, thỏa thuận và hoàn cảnh áp dụng | Luôn trùng ngày giao PDF hoặc ngày in lại |

Ngày hệ thống xử lý một tài liệu muộn không tự thay ngày nghiệp vụ của tài liệu đó. Cần lưu riêng thời điểm xảy ra, thời điểm nhận và thời điểm được kiểm tra để giải thích trình tự.

### 7.2 Đóng băng không có nghĩa là bỏ qua thay đổi mới

Ảnh chụp nguồn bảo toàn những gì đã dùng. Trước khi chốt bàn giao phải kiểm tra ảnh chụp còn được phép sử dụng: không có thay đổi trọng yếu chưa xử lý, không có quyết định bị thay thế hoặc quyền bị thu hồi, và các điều kiện có thời hạn vẫn đạt.

Nếu xuất hiện bản khai mới khi đang dựng, giữ lần dựng cũ như lịch sử nhưng chặn việc dùng kết quả đó cho trạng thái hiện tại nếu cần đánh giá lại. Không xóa bản khai mới để “làm sạch hồ sơ”; cũng không tự coi bản mới đã được thẩm định.

## 8. Luồng nghiệp vụ từ bộ nguồn đến bàn giao

```mermaid
flowchart TD
    A["Chọn hồ sơ và phương án cuối"] --> B["Kiểm tra chủ thể và thẩm quyền"]
    B --> C["Chốt bộ nguồn có phiên bản"]
    C --> D["Đối chiếu quyết định và phản hồi"]
    D --> E{"Đủ căn cứ để tổng hợp?"}
    E -->|"Chưa"| F["Chặn và giao người xử lý điểm thiếu"]
    F --> C
    E -->|"Đủ"| G["Chọn thành phần và mẫu áp dụng"]
    G --> H["Tạo dữ liệu hợp đồng và tài liệu"]
    H --> I["Đối chiếu nội dung và manifest"]
    I --> J{"Kiểm tra đạt và nền còn hợp lệ?"}
    J -->|"Không"| F
    J -->|"Có"| K["Ghi bộ được duyệt và yêu cầu bàn giao"]
    K --> L["Đối soát kết quả bên nhận"]
    L --> M["Theo dõi phát hành và giao nhận riêng"]
```

Luồng có 13 nút. Đây là đề xuất kiểm soát cho chức năng tổng hợp, không buộc hệ thống dùng một hàng đợi, cơ sở dữ liệu hoặc công nghệ ký cụ thể.

| Điểm kiểm soát | Bằng chứng cần có | Người giải quyết khi chưa đạt |
|---|---|---|
| Chọn bộ nguồn | Danh sách mã và phiên bản, phạm vi sử dụng | Tiếp nhận/phát hành cùng chủ sở hữu dữ liệu |
| Đối chiếu quyết định/phản hồi | So sánh thay đổi, trạng thái xác nhận | Thẩm định và bộ phận quản lý phản hồi |
| Chọn tài liệu | Quy tắc thành phần và lý do áp dụng | Chủ sản phẩm hoặc quản trị tài liệu theo quyền |
| Kiểm tra bản dựng | Kết quả dữ liệu, tệp, trang, đơn vị và quan hệ | Người kiểm tra nội dung được giao |
| Chốt | Ảnh chụp cuối, thời điểm và quyền còn hợp lệ | Người có quyền chốt hoặc xử lý ngoại lệ |
| Bàn giao | Mã yêu cầu, đúng nội dung, kết quả/biên nhận bên nhận | Đầu mối vận hành, không mặc định đẩy sang khách hàng |

Một kiểm tra đạt ở bước trước không thay cho kiểm tra ngay tại điểm chốt. Nếu ghi thất bại đã được xác minh, chưa được công bố bộ là đã được ghi thành công. Nếu chỉ mất phản hồi, trạng thái là chưa rõ kết quả và cần đối soát trước khi gửi lại, không tự tạo một yêu cầu phát hành khác.

## 9. Ví dụ hoàn chỉnh: tổng phí không đổi nhưng bộ hợp đồng phải đổi

### 9.1 Dữ kiện giả lập và phạm vi trách nhiệm

Doanh nghiệp giả lập An Tín đang tổng hợp hồ sơ `APP-1104/v4` của sản phẩm gia đình `FAMILY-S/v5`, kênh đại lý `AG/v2`. Tất cả tên, mã, quy tắc và số liệu trong case là giả lập; các điều kiện dưới đây đã được người có thẩm quyền của kịch bản phê duyệt.

- **Lan, mã P-L:** bên mua; đồng thời là người được bảo hiểm của quyền lợi chi phí nội trú H.
- **Minh, mã P-M:** người được bảo hiểm của quyền lợi tử vong D và tai nạn A.
- **Lan:** người thụ hưởng được chỉ định 100% cho trường hợp tử vong của Minh theo quyền lợi D trong case.
- Khoản chi trả H và A theo điều khoản riêng của từng quyền lợi, không tự lấy chỉ định thụ hưởng của D áp dụng cho mọi khoản tiền.
- `AUTH/v6` xác nhận `UW-03` có quyền duyệt D2; `OPS-04` có quyền tổng hợp và chuyển bộ; `ISS-02` có quyền tiếp nhận trong phạm vi sản phẩm/kênh này.

Ngày 02/04/2027 có báo giá `Q-1104/v1`. Ngày 06/04, quyết định `UW-1104/D2` làm thay đổi quyền lợi D và bổ sung điều kiện riêng cho A. Phương án cuối là `PLAN-1104/v3`, được trình bày trong gói `OFFER-1104/v3`; không có căn cứ sử dụng v1 làm nội dung cuối.

### 9.2 Cầu nối giữa báo giá và nội dung cuối

Đơn vị phí trong bảng là đồng/năm; số tiền và giới hạn bảo hiểm là đồng Việt Nam.

| Dòng quyền lợi | Báo giá Q/v1 | Quyết định D2 và PLAN/v3 | Phí cuối |
|---|---|---|---:|
| D, Minh | Số tiền 1.200.000.000; phí cơ bản 12.000.000 | Số tiền 1.000.000.000; phí cơ bản 10.000.000, tăng 20% trên chính phí cơ bản D | 12.000.000 |
| H, Lan | Giới hạn 300.000.000/năm bảo hiểm; phí 6.000.000 | Giữ 300.000.000/năm; giới hạn phẫu thuật 100.000.000 nằm trong giới hạn năm; khấu trừ 2.000.000/sự kiện theo quy tắc H | 6.000.000 |
| A, Minh | Số tiền 200.000.000; phí 1.000.000; chưa có X-A02 | Giữ số tiền/phí; thêm điều kiện riêng X-A02/1 chỉ cho A của Minh | 1.000.000 |
| Tổng phí năm | 19.000.000 | 10.000.000 + 2.000.000 + 6.000.000 + 1.000.000 | 19.000.000 |

Khoản tăng D bằng `10.000.000 × 20% = 2.000.000`. Tổng cuối vẫn bằng tổng báo giá ban đầu, nhưng D đã giảm 200 triệu và A có điều kiện riêng. Một hệ thống chỉ đối chiếu 19 triệu sẽ bỏ sót cả hai khác biệt.

Trong case, toàn văn `X-A02/1` đã được kiểm soát là: **Quyền lợi A không chi trả đối với sự kiện xảy ra khi Minh đang tham gia thi đấu đua mô tô tại đường đua có tổ chức. Điều kiện này không áp dụng cho quyền lợi D hoặc H.** Đây là điều kiện giả lập, không phải nhận định rằng mọi sản phẩm có cùng loại trừ. Bài học không hướng dẫn đánh giá rủi ro hoặc quyết định áp dụng điều kiện đó cho người thật.

### 9.3 Các căn cứ đã có và sự cố bản dựng đầu

| Căn cứ của case | Phiên bản/kết quả đã xác định |
|---|---|
| Hồ sơ khai báo | APP-1104/v4, tập chứng cứ EV/r9; không có bổ sung mới chưa xử lý tại lần chốt nêu dưới |
| Quyết định | UW-1104/D2, duyệt 06/04; đúng ba dòng D/H/A và phạm vi X-A02/1 |
| Phương án và gói trình bày | PLAN/v3; OFFER/v3 có bảng thay đổi, X-A02/1, minh họa ILL/v3 và danh mục tài liệu OFFER-MAN/3 |
| Phản hồi Lan | ACC-L/3 ngày 07/04, đồng ý toàn bộ OFFER/v3 theo vai trò bên mua; bằng chứng giải thích EXPL-L/3 liên kết X-A02/1 |
| Xác nhận Minh | ACK-M/3 ngày 07/04 về phần liên quan người được bảo hiểm theo ma trận giả lập ROLE/v2; không dùng ACK-M/3 thay ACC-L/3 |
| Điều khoản | D-TERMS/v5, H-TERMS/v3, A-TERMS/v2; đúng cấu hình chuyển tiếp của FAMILY-S/v5 |
| Phí và phân bổ | CALC/v3 xác định 19.000.000; PAY-1104/01 và ALLOC/r5 đã xác nhận phân bổ đúng hồ sơ, đủ ba dòng; không chỉ có ảnh chuyển khoản |
| Thời gian | TIME-1104/v1 được duyệt: ngày bắt đầu bảo vệ dự kiến theo nội dung hợp đồng 10/04/2027; còn phải theo điều kiện hiệu lực của sản phẩm, không suy từ ngày dựng |
| Quy tắc bộ và mẫu | PACK-RULE/v3, TEMPLATE-FAMILY/v4; các tệp nguồn đã được kiểm soát |

Ngày 08/04, tác vụ thử `ASM-1104/01` lấy nhầm số tiền D và bảng minh họa từ v1, đồng thời thiếu X-A02/1. Tổng phí vẫn là 19 triệu. Bản đó bị kiểm tra nội dung đánh dấu không đạt, chưa được bàn giao phát hành và không được gửi khách hàng. Không xóa nó khỏi lịch sử; liên kết lỗi và bản sửa để giải thích vì sao có hai lần dựng.

### 9.4 Bộ thành phần đúng của ASM-1104/02

Bản sửa dùng cùng bộ nguồn đã được kiểm tra, không tự sửa quyết định D2 hoặc bằng chứng khách hàng. Trong case, `PACK-RULE/v3` yêu cầu các thành phần dưới đây; chứng từ phí được cấp ở luồng riêng và tham chiếu trong hồ sơ căn cứ, không mặc nhiên là một phần PDF hợp đồng.

| Mã thành phần trong MAN-1104/02 | Nội dung/phiên bản | Phạm vi | Kết quả kiểm tra của case |
|---|---|---|---|
| C01 | SCHEDULE-1104/02 | Lan bên mua; D/A Minh, H Lan; D 1 tỷ, A 200 triệu, H 300 triệu/năm | Đã đối chiếu toàn bộ trường với CONTRACT-DATA/02 và nguồn |
| C02 | D-TERMS/v5 | Quyền lợi D của Minh | Đúng phiên bản cấu hình |
| C03 | H-TERMS/v3 | Quyền lợi H của Lan | Có giới hạn phụ trong giới hạn năm và khấu trừ đúng đơn vị |
| C04 | A-TERMS/v2 | Quyền lợi A của Minh | Đúng phiên bản cấu hình |
| C05 | X-A02/1 | Chỉ A của Minh | Có đủ nội dung, không lan sang D/H |
| C06 | ILL-1104/v3 | Phương án cuối, tổng phí 19 triệu | D 1 tỷ, cơ sở phí D 10 triệu cộng tăng 2 triệu |
| C07 | APPLICATION-COPY/v4 | Phần hồ sơ được phép giao theo PACK-RULE/v3 | Đúng bản đã chốt, đúng phạm vi người nhận |
| C08 | SERVICE-GUIDE/v2 | Hướng dẫn sử dụng không thay đổi điều khoản | Đúng mẫu được phép; không tạo quyền lợi thêm |

Bản kiểm tra `CHECK-1104/02` ghi đã đủ tám thành phần theo quy tắc case, đủ trang, không có bản nháp v1 hoặc tài liệu nội bộ lẫn vào. Chữ ký/xác thực tài liệu và yêu cầu giao nhận được kiểm tra theo cấu hình kênh; mã tệp không tự chứng minh đã ký hợp lệ.

### 9.5 Bản bàn giao đã điền

Các mã bằng chứng trong bảng là dữ kiện có sẵn của tình huống, không chỉ là danh sách trường cần nhập. Chúng không đại diện cho bằng chứng của một giao dịch ngoài đời.

| Thành phần HANDOFF-1104/02 | Giá trị và kết quả đã chốt trong case |
|---|---|
| Hồ sơ/phương án | APP-1104/v4; PLAN/v3; UW/D2; OFFER/v3 |
| Ảnh chụp cuối | SNAP-1104/r9 gồm EV/r9, ROLE/v2, AUTH/v6, CALC/v3, ALLOC/r5, TIME/v1, PACK-RULE/v3, TEMPLATE/v4, các điều khoản và bằng chứng ACC-L/3, EXPL-L/3, ACK-M/3 |
| Bộ đầu ra | ASM-1104/02; CONTRACT-DATA/02; MAN-1104/02 với C01–C08; CHECK-1104/02 đạt |
| Nội dung trọng yếu | D Minh 1 tỷ; H Lan 300 triệu/năm, phẫu thuật 100 triệu trong 300 triệu, khấu trừ 2 triệu/sự kiện; A Minh 200 triệu với X-A02/1 |
| Phí và thời gian | 19.000.000/năm theo phân rã; điều kiện thời gian theo TIME/v1 và điều khoản tương ứng, không lấy thời điểm tổng hợp làm hiệu lực |
| Người lập/chuyển | OPS-04, quyền tổng hợp/chuyển còn hợp lệ theo AUTH/v6 tại 08/04/2027 14:10 |
| Kết quả chốt | Ghi ASM/02 và HANDOFF/02 thành công lúc 14:10; kiểm tra nền và quyền ngay khi ghi vẫn khớp SNAP/r9 |
| Bên nhận | ISS-02 xác nhận tiếp nhận đúng HANDOFF/02 bằng RCPT-ISS-1104/02 lúc 14:12 |
| Việc đã xong | Bộ nội dung đạt kiểm tra và trách nhiệm thực hiện bước phát hành đã chuyển cho ISS-02 |
| Việc chưa được suy ra | Chưa có kết quả tác vụ phát hành, chưa có chứng cứ giao bộ cho Lan; không được báo hợp đồng đã phát hành hoặc Lan đã nhận chỉ từ RCPT-ISS |
| Lần dựng cũ | ASM/01 bị chặn, liên kết lỗi ERR-1104/01 và bản thay thế ASM/02; không còn là bộ được phép chuyển |

Ở lần chốt 14:10, `SNAP-1104/r9` còn liên kết rõ APP/v4, PLAN/v3, UW/D2, OFFER/v3 và OFFER-MAN/3; danh tính P-L/P-M cùng chỉ định Lan 100% cho D; EV/r9 và toàn bộ các căn cứ trong bảng. Phần đầu ra được kiểm tra là đúng `CONTRACT-DATA/02`, tám thành phần C01–C08 của `MAN-1104/02` và `CHECK-1104/02`, không chỉ mã ASM/02. Nếu một tệp bị thay sau kiểm tra dù tên tệp, số thành phần và tổng phí không đổi, kết quả đạt cũ không bao phủ nội dung mới; phải giữ bản đã kiểm tra, xác định lần dựng phù hợp và kiểm tra lại trước chuyển. Quyền chuyển của OPS-04 và quyền tiếp nhận của ISS-02 cũng được xác nhận đúng phạm vi tại hành động tương ứng, không suy từ quyền duyệt D2 của UW-03.

Một biên nhận nội bộ chỉ xác nhận nội dung và trách nhiệm mà nó thực sự bao phủ. Nó không tự xác nhận việc giao cho khách hàng hoặc thời điểm phát sinh nghĩa vụ bảo hiểm.

### 9.6 Ba quyết định thiết kế và lý do

1. **Đối chiếu ở mức dòng quyền lợi thay vì tổng phí.** Vì tổng 19 triệu không đổi dù D và A thay đổi. Cổng kiểm tra phải bắt được khác biệt người, số tiền, loại giới hạn và điều kiện riêng.
2. **Dùng manifest bất biến cho mỗi lần dựng.** Vì cần biết bản đã kiểm tra và bản bên nhận tiếp nhận có cùng tám thành phần hay không. In lại cùng nội dung không được âm thầm lấy một mẫu điều khoản khác.
3. **Tách bộ giao khỏi hồ sơ căn cứ và kết quả phát hành.** Vì quyết định nội bộ giúp truy nguyên nhưng không phải mọi chi tiết đều được phép tiết lộ; việc nhận tác vụ cũng chưa tạo ra kết quả phát hành.

### 9.7 Các biến thể ngoại lệ độc lập

Những biến thể sau không cộng dồn vào case đã hoàn tất bàn giao:

- **ACC-L/2 thay vì ACC-L/3:** chỉ có phản hồi cho bộ cũ. Chặn, xác minh/chốt phản hồi đúng gói; không lấy cùng số phí làm lý do bỏ qua.
- **APP/v5 đến trước 14:10:** giữ ASM/02 là lịch sử đã dựng, đánh giá ảnh hưởng và không công bố bộ r9 là đã xét v5. Không tự đổi quyết định D2.
- **Mẫu mới công bố nhưng chưa áp dụng cho FAMILY-S/v5:** không thay TEMPLATE/v4 chỉ vì mẫu kia mới hơn; chuyển chủ quản kiểm tra nếu quy tắc chưa rõ.
- **C05 bị đổi nội dung sau CHECK/02 nhưng vẫn giữ tên và đủ tám tệp:** chặn chuyển từ kết quả kiểm tra cũ; không công bố manifest đã duyệt bao phủ tệp bị thay và không ghi đè lịch sử để làm chúng có vẻ khớp.
- **Ghi ASM/02 thất bại đã xác minh:** chưa đánh dấu đã ghi/chuyển. Sau khi khắc phục phải kiểm tra lại căn cứ và quyền, thử lại có kiểm soát.
- **Mất phản hồi từ ISS-02:** giữ trạng thái chưa rõ kết quả, đối soát cùng mã/nội dung; không gửi một bộ khác như một hợp đồng mới.
- **Chỉ phát hiện lỗi sau khi đã có kết quả phát hành:** bảo toàn bộ đã phát hành, khoanh phạm vi, chuyển xử lý sửa đổi/khắc phục theo quyền; không ghi đè tệp cũ và giả định chưa tồn tại nghĩa vụ.

## 10. Kiểm tra bản thể hiện mà không làm sai nội dung

Kết quả dữ liệu đúng chưa đủ nếu bản giao bị sai ở bước kết xuất. BA không cần biến bài học thành hướng dẫn kỹ thuật in PDF, nhưng phải nêu tiêu chí nghiệm thu rõ:

- Không cắt tên người, số định danh hoặc phần mô tả phạm vi điều kiện riêng.
- Không đổi 1.000.000.000 thành 1.000.000 do định dạng hoặc rơi một nhóm số.
- Không làm mất đơn vị “mỗi sự kiện”, “mỗi năm bảo hiểm” hoặc điều kiện “nằm trong”.
- Không ghép tiêu đề của Minh với bảng quyền lợi của Lan do đảo thứ tự trang.
- Không để bản xem trước có phụ lục nhưng bản tải xuống thiếu phụ lục.
- Không dùng hình ảnh hoặc mã QR trỏ tới bản điều khoản có thể thay đổi mà không có cách xác định phiên bản đã giao.
- Không công bố trạng thái ký/xác thực thành công chỉ vì có hình chữ ký trên trang.
- Có thể truy nguyên bản xem, bản tải và bản được giao về cùng nội dung đã được chốt.

Kiểm tra hiển thị cần bao phủ tên dài, ký tự tiếng Việt, bảng nhiều dòng, bộ có nhiều người và trang chuyển đoạn. Lỗi trình bày có thể làm thay đổi nghĩa phạm vi, không phải chỉ là vấn đề thẩm mỹ.

Nếu cần bản có che dữ liệu cho một người nhận, phải quản lý nó như một bản thể hiện có phạm vi rõ. Không dùng cách che khiến phụ lục không còn biết áp dụng cho người nào hoặc quyền lợi nào.

## 11. Bổ sung, yêu cầu trùng và thay đổi đồng thời

### 11.1 Bổ sung không đồng nghĩa bộ mới đã được duyệt

Tệp bổ sung có thể chỉ làm rõ tài liệu hiện hữu, thay thế một bản sai hoặc thay đổi nội dung ảnh hưởng thẩm định. Phải xác định đúng loại, người cung cấp, chủ thể liên quan, hồ sơ và phiên bản được cập nhật. Nhận đủ byte không đồng nghĩa nhận đủ căn cứ nghiệp vụ.

Ví dụ, một bản định danh rõ nét hơn có thể không đổi người; một bản khai cho biết nghề nghiệp mới có thể cần đánh giá ảnh hưởng. Không gắn mọi bổ sung thành phụ lục hợp đồng hoặc tự gửi toàn bộ tài liệu đó cho khách hàng.

### 11.2 Cùng yêu cầu gửi lại không phải một hợp đồng mới

Khóa nhận diện tác vụ cần gắn với ý định nghiệp vụ và nội dung, không chỉ thời điểm bấm nút. Với cùng hồ sơ, phương án và lần phát hành, gửi lại sau lỗi mạng phải đối soát trước. Nếu nội dung thật sự đổi, dùng phiên bản/lần yêu cầu phù hợp và quan hệ thay thế; không tái sử dụng mã cũ cho nội dung khác.

Ba hành động cần tách:

| Hành động | Có thể thay nội dung quyền lợi? | Cách truy nguyên cần có |
|---|---|---|
| Tải hoặc in lại đúng bộ đã phát hành | Không tự thay | Cùng bộ nội dung; bản thể hiện/giao lại có mã hoặc lịch sử riêng |
| Dựng lại bản chưa chốt sau sửa nguồn | Có thể thay nếu nguồn đã được xử lý đúng | Lần dựng mới, nguồn mới, quan hệ thay thế và kiểm tra lại |
| Điều chỉnh sau phát hành | Chỉ theo căn cứ và thẩm quyền áp dụng | Quy trình điều chỉnh, lịch sử hiệu lực, tài liệu cũ và mới, thông báo phù hợp |

### 11.3 Hai người cùng xử lý

Người A kiểm tra r9, người B chốt thay đổi r10 trước khi A bàn giao. Kết quả đạt của A chỉ nói về r9. Cổng ghi cần phát hiện nền đã đổi và không để A công bố bộ r10 đã được kiểm tra bằng kết quả r9.

Đây là yêu cầu về tính nhất quán nghiệp vụ, không quy định phải dùng khóa kỹ thuật cụ thể. Tiêu chí thành công là không xuất hiện một hợp đồng được tổng hợp từ quyết định cũ, phản hồi mới và phí của phương án thứ ba.

### 11.4 Một bộ không được thành công một phần mà không ai biết

Nếu trang thông tin đã tạo nhưng phụ lục chưa tạo hoặc dữ liệu quản lý hợp đồng chưa nhận, hệ thống cần trạng thái chưa hoàn tất cùng người chịu trách nhiệm. Không đánh dấu toàn bộ đã bàn giao vì một tệp chính đã ghi được.

Khi thử lại, cần tránh tạo thêm số hợp đồng, nghĩa vụ phí hoặc giữ năng lực lần nữa. Nếu không rõ bước nào đã thành công, đối soát theo mã ý định và nội dung trước khi thực hiện lại. Không tự xóa dữ liệu đã có giá trị nghiệp vụ để dễ chạy lại.

## 12. Liên kết bộ hợp đồng với giải quyết quyền lợi về sau

Tài liệu được tổng hợp đúng giúp người xử lý quyền lợi chọn được phiên bản hợp đồng tại ngày xảy ra sự kiện. Ngày tiếp nhận hồ sơ bồi thường hoặc ngày in lại bộ không tự quyết định phạm vi bảo vệ.

Với giới hạn, cần giữ rõ quan hệ giữa:

- Người và quyền lợi được bảo hiểm.
- Phạm vi sự kiện, loại trừ, khấu trừ hoặc đồng chi trả áp dụng theo sản phẩm.
- Giới hạn một lần, giới hạn phụ và hạn mức chung.
- Kỳ bảo hiểm hoặc kỳ hạn mức; không tự coi năm dương lịch là năm bảo hiểm.
- Số đã trả, số đang giữ và các khoản được giải phóng theo đúng sổ có thẩm quyền.

### 12.1 Tình huống hạn mức độc lập

Đây là bài minh họa riêng, không cộng vào case APP-1104. Hợp đồng giả lập `POL-H/1` của người được bảo hiểm Hà có giới hạn chi phí 300 triệu cho kỳ đang xét, khấu trừ 2 triệu/sự kiện. Toàn bộ chi phí dưới đây đủ điều kiện theo điều khoản giả lập; không có đồng chi trả hoặc giới hạn phụ khác.

Tại ảnh chụp L5, các hồ sơ khác đã trả 170 triệu và đang giữ 30 triệu, hai nhóm khoản tiền không chồng lấn. Hồ sơ C1 cho sự kiện 15/09 có chi phí đủ điều kiện 82 triệu. Số tính theo sự kiện là `82 − 2 = 80` triệu; phần còn khả dụng là `300 − 170 − 30 = 100` triệu. Có thể giữ 80 triệu cho C1 nếu cổng kiểm tra sổ hiện tại và các điều kiện còn lại đều đạt.

Sau đó C1 đã được trả 80 triệu và phần giữ của chính nó được giải phóng tương ứng; sổ đang có tổng đã trả 250 triệu, còn giữ của hồ sơ khác 30 triệu. Khách hàng bổ sung thêm 10 triệu chi phí **của cùng sự kiện C1**, nâng tổng chi phí lên 92 triệu. Mức theo sự kiện mới là `92 − 2 = 90` triệu; đã trả C1 là 80 triệu, nên phần đề nghị tăng là 10 triệu, không phải 90 triệu nữa. Khả dụng khi đó là 20 triệu, đủ để xem xét phần tăng 10 triệu nếu các kiểm tra khác đạt.

Tệp C1 gửi lại không tạo một hồ sơ hay lần khấu trừ mới. Nếu hồ sơ C2 cùng kỳ đến đồng thời, hai hồ sơ không được cùng sử dụng một ảnh chụp số dư cũ để vượt 300 triệu. Hệ thống giải quyết quyền lợi cần kiểm tra/cập nhật sổ theo cơ chế bảo đảm nhất quán; manifest bộ hợp đồng không thay cho sổ hạn mức động này.

Giả sử từ 01/10 có phiên bản tăng H lên 400 triệu, sự kiện 15/09 vẫn phải được đối chiếu với phiên bản hiệu lực của nó, không lấy 400 triệu chỉ vì hồ sơ được bổ sung trong tháng 10. Nếu có quy định hoặc thỏa thuận đặc biệt cần xem xét, phải có căn cứ tương ứng, không suy từ thao tác tổng hợp tài liệu.

## 13. Quy tắc nghiệp vụ và tiêu chí nghiệm thu mẫu

Các quy tắc dưới đây dùng cho chức năng giả lập trong bài; khi áp dụng dự án thật cần cấu hình và phê duyệt phù hợp.

| Mã | Given — dữ kiện đã có | When — thao tác | Then — đầu ra kiểm chứng được |
|---|---|---|---|
| AC01 | Q/v1 ghi D 1,2 tỷ; D2 và PLAN/v3 ghi D 1 tỷ | Dựng bộ từ phương án cuối | SCHEDULE và minh họa thể hiện 1 tỷ; lưu nguồn D2/PLAN/v3 |
| AC02 | Tổng phí v1 và v3 đều 19 triệu nhưng phân rã khác | Kiểm tra bản dựng v1 ghép vào bộ cuối | Không cho qua chỉ nhờ khớp tổng; chỉ rõ sai D và điều kiện A |
| AC03 | Chỉ có ACC-L/2, trong khi bộ cần OFFER/v3 | Kiểm tra căn cứ phản hồi | Chặn và nêu phiên bản chưa khớp; không tự gán phản hồi cũ sang v3 |
| AC04 | X-A02/1 chỉ áp dụng A của Minh | Dựng phụ lục và dữ liệu quyền lợi | Không lan sang D của Minh hoặc H của Lan; toàn văn đúng bản đã duyệt |
| AC05 | PACK-RULE/v3 yêu cầu C01–C08 | Kiểm tra bộ thiếu C05 | Kết quả không đạt, dù trang thông tin ghi mã loại trừ |
| AC06 | Mẫu mới chưa được cấu hình áp dụng cho sản phẩm đang xét | Chọn mẫu | Giữ mẫu có căn cứ; không tự lấy bản mới nhất |
| AC07 | APP/v5 đến sau kiểm tra r9 nhưng trước ghi bàn giao | Chốt bộ | Phát hiện đổi nền; không công bố r9 đã kiểm tra v5; chuyển đánh giá ảnh hưởng |
| AC08 | Cùng yêu cầu ASM/02 được gửi lại sau mất phản hồi | Tiếp nhận lần lặp | Đối soát cùng mã/nội dung, không tạo hợp đồng hoặc giữ nguồn lực mới chỉ do lặp |
| AC09 | Ghi bộ thất bại đã được xác minh | Xem trạng thái hoặc thử lại | Chưa ghi thành công; không có biên nhận giả; kiểm tra lại nền và quyền trước lần tiếp theo |
| AC10 | RCPT-ISS xác nhận tiếp nhận nhưng chưa có kết quả phát hành | Hiển thị tiến độ | Đã bàn giao cho phát hành, chưa kết luận đã phát hành/giao khách hàng |
| AC11 | Người nhận chỉ có quyền với một phần tài liệu | Chuẩn bị bộ giao | Chọn đúng phạm vi được phép; không tiết lộ hồ sơ nội bộ hoặc dữ liệu người khác |
| AC12 | Một bộ đã phát hành được in lại | Tạo bản thể hiện mới | Không tự dùng điều khoản/quyền lợi mới; giữ liên kết tới nội dung cũ |
| AC13 | CHECK/02 đạt cho C05 là X-A02/1 nhưng tệp hiện tại đã bị thay nội dung; mã/tổng số tệp vẫn như cũ | Ghi bàn giao ASM/02 | Phát hiện bản thể hiện không còn khớp bộ đã kiểm tra; chặn, bảo toàn lịch sử và yêu cầu kiểm tra đúng lần dựng, không cho qua nhờ đủ tám tệp |

Các kiểm thử số tiền nên dùng cả trường hợp tổng không đổi và tổng thay đổi, cả người có nhiều vai trò và nhiều người có tên gần giống. Chỉ kiểm thử một người, một quyền lợi và một tệp sẽ bỏ sót phần lớn rủi ro ghép bộ.

## 14. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách sửa trong đặc tả |
|---|---|---|
| Dùng báo giá mới nhất thay phương án đã chốt | Có thể đưa vào quyền lợi khách hàng chưa được duyệt hoặc chưa đồng ý | Chọn bộ nguồn theo quan hệ phiên bản và phạm vi, không theo thời gian đơn thuần |
| Cho rằng quyết định luôn ghi đè mọi nguồn | Ghép phương án điều kiện chưa được chấp thuận | Kiểm tra riêng duyệt nội bộ, trình bày và phản hồi |
| Chỉ so tổng phí | Không thấy giảm mức bảo vệ hoặc đổi căn cứ tính | Đối chiếu từng dòng, công thức, người và quyền lợi |
| Gộp bên mua với người được bảo hiểm | Sai chủ thể trên hợp đồng và quyền phản hồi | Dùng mã vai trò và quan hệ có thời điểm |
| Sao chép người thụ hưởng D sang H/A | Sai người có quyền nhận khoản chi trả | Xác định theo quyền lợi, sự kiện và điều khoản tương ứng |
| Phụ lục chỉ có mã điều kiện | Khách hàng và bộ phận sau không biết nội dung thực | Đính kèm đúng toàn văn có phiên bản theo cấu hình |
| Mất cụm “nằm trong giới hạn năm” | Cộng sai giới hạn phụ như một hạn mức độc lập | Mô hình hóa quan hệ bao hàm và kiểm tra trên cả dữ liệu/tài liệu |
| Lấy điều khoản mới công bố cho mọi lần dựng | Áp dụng sai phiên bản sản phẩm/chuyển tiếp | Chọn theo căn cứ áp dụng của hồ sơ |
| Ghép tất cả tệp nội bộ vào bộ giao | Tiết lộ thông tin không đúng phạm vi | Phân loại thành phần và quyền nhận trước ghép |
| Sửa trực tiếp PDF để nhanh | Dữ liệu quản lý hợp đồng khác nội dung giao | Sửa nguồn theo quyền và dựng phiên bản mới có đối chiếu |
| Đánh dấu thành công khi thiếu một phụ lục | Bộ nhận không giống bộ đã duyệt | Chốt theo manifest và trạng thái từng thành phần |
| Thử lại bằng mã phát hành mới sau lỗi mạng | Tạo hợp đồng hoặc giữ nguồn lực trùng | Đối soát ý định và kết quả hiện hữu trước khi thử lại |
| In lại làm thay đổi nội dung cũ | Mất bằng chứng của phiên bản đã giao | Giữ nội dung bất biến, theo dõi bản thể hiện/giao lại |
| Dùng ngày nhận hồ sơ quyền lợi chọn phiên bản | Sai phạm vi hoặc hạn mức | Truy nguyên hợp đồng hiệu lực tại ngày sự kiện và sổ hạn mức đúng kỳ |

## 15. Bài thực hành

Mỗi bài dưới đây độc lập. Không cộng số liệu giữa các bài hoặc sử dụng mặc định từ ví dụ APP-1104 nếu đề không nhắc lại.

### Bài 1. Phân vai và chọn nguồn cho ba trường

**Dữ kiện:** Hồ sơ `EX-A/v2` có bên mua là tổ chức T. Người được bảo hiểm là Mai, mã P-M; người thụ hưởng cho trường hợp tử vong của Mai là Bình, tỷ lệ 100%. Kế toán Hòa nộp phí cho T nhưng không có quyền thay đổi hợp đồng. Báo giá Q1 ghi quyền lợi D 800 triệu; quyết định U2 duyệt 600 triệu; phương án P2 thể hiện 600 triệu và T đã chấp thuận P2 bằng người đại diện đúng quyền. Tất cả căn cứ còn hợp lệ. Không có quyền lợi nào khác.

**Đầu ra:** Xác định bên mua, người được bảo hiểm, người thụ hưởng và số tiền đưa vào trang thông tin. Nêu ba phép kiểm tra nguồn cần lưu; chỉ ra hai vai trò không được gán cho Hòa chỉ từ việc nộp tiền.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

Bên mua là T, người được bảo hiểm là Mai/P-M, người thụ hưởng tử vong là Bình 100%, số tiền D là 600 triệu. Hòa không trở thành bên mua hoặc người đại diện có quyền phản hồi chỉ từ giao dịch nộp phí; cũng không có căn cứ chỉ định Hòa thụ hưởng.

Ba kiểm tra cốt lõi: định danh và tư cách đại diện của T trong EX-A/v2; U2 áp dụng đúng Mai/quyền lợi D/phương án P2; phản hồi của T liên kết đúng P2 và quyền ký còn hợp lệ. Cần lưu nguồn, phiên bản và phạm vi của từng giá trị, không chỉ tên tài liệu.

</details>

### Bài 2. Tổng phí bằng nhau có chứng minh bộ đúng không?

**Dữ kiện:** Sản phẩm giả lập X có hai quyền lợi cho cùng người N. Báo giá Q1: D 1,5 tỷ với phí 15 triệu/năm, H 200 triệu/năm với phí 5 triệu/năm. Quyết định U2: D giảm còn 1,2 tỷ, phí cơ bản D 12 triệu, tăng 25% trên phí cơ bản D; H giữ nguyên 200 triệu và 5 triệu. Phương án P2 đúng U2 đã được chấp thuận; các nguồn còn hợp lệ. Bản dựng B đang ghi D 1,5 tỷ, H 200 triệu, tổng phí 20 triệu và không có phân rã khoản tăng.

**Đầu ra:** Tính phân rã phí đúng; kết luận B có đạt không; viết hai tiêu chí Given–When–Then để phát hiện lỗi dù tổng phí không đổi.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

Tăng phí D là `12 × 25% = 3` triệu; phí D sau tăng là 15 triệu; tổng với H là 20 triệu/năm. B không đạt vì ghi D 1,5 tỷ thay 1,2 tỷ và thiếu căn cứ phân rã phù hợp. Không sửa con số D trực tiếp trên PDF rồi để dữ liệu gốc khác đi.

- Given U2/P2 chốt D 1,2 tỷ và bản B ghi 1,5 tỷ; when kiểm tra nội dung; then chặn và chỉ rõ trường, giá trị dự kiến, nguồn U2/P2.
- Given Q1 và P2 cùng tổng 20 triệu nhưng D đổi cơ sở phí; when đối chiếu phí; then kiểm tra riêng cơ bản 12, tăng 3, H 5 và số tiền D, không cho qua nhờ tổng bằng nhau.

</details>

### Bài 3. Lập manifest mà không gửi hồ sơ nội bộ

**Dữ kiện:** Theo quy tắc `PR/v4`, bộ giao cho bên mua Y phải có trang thông tin S, điều khoản D/v3, điều khoản H/v2 và phụ lục X/v1 nếu phương án có X. Phương án đã được chấp thuận có X/v1, áp dụng riêng H của người được bảo hiểm A. Kho nguồn có thêm D/v4 vừa công bố nhưng PR/v4 chưa cho áp dụng; minh họa nháp I0; báo cáo khám MED-A và ý kiến nhận tái RE-INT, cả hai được phân loại chỉ dùng nội bộ. Tất cả tài liệu bắt buộc đúng phiên bản đều có sẵn và được phép giao cho Y. Không có yêu cầu đưa minh họa vào bộ này.

**Đầu ra:** Lập danh mục bộ giao và danh sách không đưa vào, kèm lý do; nêu cách xử lý nếu chỉ có mã X mà không có toàn văn X/v1.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

Bộ giao gồm S, D/v3, H/v2, X/v1. X chỉ gắn H của A và cần giữ nguyên nội dung đã được kiểm soát. D/v4 không dùng vì chưa thuộc cấu hình áp dụng; I0 là nháp, không phải thành phần được yêu cầu; MED-A và RE-INT không đưa vào do phạm vi nội bộ. Không gửi thêm chỉ để “đầy đủ hồ sơ”.

Nếu thiếu toàn văn X/v1, chặn bộ, ghi thiếu thành phần và giao đầu mối có quyền cung cấp bản đúng. Một mã trên trang thông tin không thay toàn văn cần giao. Không tự soạn lại X bằng cách đọc ghi chú thẩm định hoặc sao chép X của hồ sơ khác.

</details>

### Bài 4. Kết quả kiểm tra tốt nhưng nền đã thay đổi

**Dữ kiện:** `ASM-E/1` dựng từ APP/v3, quyết định D3, phương án P3 và phản hồi C3. Kiểm tra lúc 09:00 đạt, theo ảnh chụp r7. Lúc 09:02 hệ thống nhận APP/v4 có thay đổi nghề nghiệp; quy tắc case yêu cầu đánh giá ảnh hưởng trước khi tiếp tục. Lúc 09:03 người tổng hợp muốn ghi bàn giao từ r7. Chưa có quyết định cho APP/v4, chưa có tác vụ phát hành nào được xác nhận. Biến thể B độc lập: không có APP/v4, mọi nguồn vẫn r7 nhưng yêu cầu bàn giao đã gửi và chỉ mất phản hồi từ bên nhận.

**Đầu ra:** Nêu hành động trong tình huống chính và biến thể B; viết một tiêu chí chống công bố sai phiên bản và một tiêu chí chống phát hành trùng. Không tự đặt kết quả đánh giá nghề nghiệp.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

Tình huống chính: giữ ASM-E/1 như lịch sử, phát hiện nền đổi, chặn chốt hiện tại và chuyển đánh giá ảnh hưởng APP/v4. D3 không tự trở thành quyết định đã xét nghề nghiệp mới. Chưa có căn cứ tự hủy hợp đồng vì đề chưa xác nhận phát hành hay hiệu lực.

Biến thể B: trạng thái chưa rõ kết quả bàn giao. Đối soát cùng mã và nội dung, không tạo một ý định phát hành mới chỉ vì không nhận được phản hồi.

- Given kiểm tra đạt r7 nhưng APP/v4 đang chờ đánh giá; when ghi bàn giao lúc 09:03; then không dùng kết quả r7 để công bố đã kiểm tra v4.
- Given cùng ý định và bộ r7 đã gửi, chưa rõ bên nhận ghi thành công; when thử lại; then đối soát kết quả hiện hữu và chống tạo hợp đồng/tác vụ trùng, không coi mất phản hồi là đã thất bại chắc chắn.

</details>

### Bài 5. Thiết kế chuỗi truy nguyên từ bộ hợp đồng đến hạn mức

**Dữ kiện độc lập:** Hợp đồng giả lập `POL-Z/v1` cho người được bảo hiểm Z có hiệu lực đối với sự kiện 20/08/2027. Bên mua là Z; người thụ hưởng quyền lợi tử vong là R, nhưng bài này chỉ xét chi phí nội trú của Z, được trả cho Z theo điều khoản giả lập. H giới hạn 200 triệu/năm bảo hiểm, khấu trừ 5 triệu/sự kiện; không có đồng chi trả hoặc giới hạn phụ khác. Nguồn đã chốt là PLAN-Z/2, D-Z/2 và CONS-Z/2. Bộ cần S-Z/1 và TERMS-H/2, dữ liệu hợp đồng và hai tài liệu phải cùng thể hiện các điều kiện trên.

Tại sổ L6, các sự kiện khác đã trả 120 triệu và giữ 30 triệu; hai số không chồng lấn. Hồ sơ C-Z có chi phí đủ điều kiện 45 triệu cho sự kiện 20/08; chưa giữ/trả cho chính hồ sơ này. Phiên bản v2 tăng H lên 300 triệu, chỉ áp dụng từ 01/09/2027; không có thỏa thuận hồi tố. C-Z được tiếp nhận ngày 05/09. Tất cả điều kiện khác đã đủ để tính trong mô hình đơn giản của đề.

Các biến thể sau độc lập với nhau và với việc chốt ở L6:

- B: trước khi giữ cho C-Z, một hồ sơ khác được giữ thêm 20 triệu, tạo L7; không thay điều khoản.
- C: trong lúc dựng bộ ban đầu, CONS-Z/3 cho phương án khác đến, nhưng chưa có quyết định tương ứng; quy tắc yêu cầu đánh giá lại trước chốt.
- D: yêu cầu ghi bàn giao bộ đã gửi nhưng không có phản hồi xác nhận; chưa rõ đã ghi thành công hay chưa.
- E: người lập OPS-Z có quyền tổng hợp và chuyển bộ theo AUTH-Z/2. Trước lần ghi bàn giao, AUTH-Z/3 thu hồi riêng quyền chuyển của OPS-Z; nguồn nội dung không đổi, chưa có yêu cầu gửi hoặc kết quả ghi bàn giao nào của lần này. Quy tắc case yêu cầu người chuyển có quyền hợp lệ ngay lúc ghi.

C/D/E là các ca tổng hợp bộ ban đầu trước phát hành, độc lập với ca tính chi phí của POL-Z/v1 đã có hiệu lực. Không lấy một trục trặc bàn giao giả lập để tự hủy hợp đồng hoặc bác quyền lợi của sự kiện 20/08.

**Đầu ra:** Lập bảng quyết định cho tình huống gốc và B/C/D/E; tính đúng số theo sự kiện và khả dụng; đề xuất tối thiểu sáu trường truy nguyên nối bộ tài liệu với quyền lợi; viết năm GWT. Không tự chứng minh rằng đã phát hành, đã giữ tiền hoặc đã bàn giao khi đề chỉ cung cấp dữ kiện đủ điều kiện đề xuất.

<details>
<summary>Gợi ý tự đối chiếu bài 5</summary>

Sự kiện 20/08 dùng v1, không dùng v2 chỉ vì hồ sơ nhận ngày 05/09. Mức theo sự kiện là `45 − 5 = 40` triệu. Khả dụng L6 là `200 − 120 − 30 = 50` triệu. Có thể đề xuất giữ 40 triệu nếu kiểm tra/cập nhật sổ thành công; đề chưa cho kết quả ghi nên không báo đã giữ.

| Nhánh độc lập | Kết luận và hành động |
|---|---|
| Gốc, L6 | Dùng v1 và TERMS-H/2; tính 40 triệu theo sự kiện, khả dụng 50; đề xuất giữ 40 với điều kiện chốt đúng sổ và quyền |
| B, L7 | Phần giữ khác tăng thành 50, khả dụng còn 30; đối chiếu lại và chỉ đề xuất tối đa 30 theo mô hình đề, không dùng kết quả 40 từ L6 như đã ghi xong |
| C, nguồn phản hồi thay đổi | Không trộn D-Z/2 với phương án khác của CONS-Z/3; giữ lịch sử và chặn chốt để đánh giá/đồng bộ căn cứ |
| D, kết quả ghi chưa rõ | Đối soát cùng mã ý định và bộ nội dung; không dựng bằng mã mới rồi tuyên bố bộ trước chưa tồn tại |
| E, quyền chuyển bị thu hồi | Không cho OPS-Z ghi/chuyển bộ bằng quyền cũ; chuyển người có quyền phù hợp và kiểm tra lại tại lần chốt mới. Không suy rằng quyền duyệt nội dung đã mất hoặc hợp đồng đang xét quyền lợi bị hủy |

Các trường truy nguyên có thể gồm: mã hợp đồng/phiên bản hiệu lực; mã người được bảo hiểm và quyền lợi H; kỳ hạn mức; TERMS-H/2; PLAN-Z/2/D-Z/2/CONS-Z/2; mã lần dựng và manifest; dấu nhận diện bộ dữ liệu; ngày sự kiện; mã hồ sơ/sự kiện; sổ L6 hoặc L7; mã ý định giữ và kết quả thực tế; khấu trừ với đơn vị sự kiện. Không thay người nhận chi phí bằng R chỉ vì R là thụ hưởng tử vong.

Năm GWT phù hợp:

1. Given sự kiện 20/08 và v2 chỉ áp dụng từ 01/09; when chọn phiên bản; then dùng v1 và lưu căn cứ thời gian.
2. Given kiểm tra trên L6 nhưng L7 đã giữ thêm 20 trước chốt; when giữ cho C-Z; then kiểm tra lại, không ghi 40 từ L6 vượt khả dụng 30 của L7.
3. Given phản hồi cho phương án khác nhưng chưa có quyết định tương ứng; when chốt bộ; then chặn, nêu cặp nguồn chưa khớp và không công bố nó là bộ đã được duyệt.
4. Given yêu cầu bàn giao cùng nội dung đã gửi nhưng mất phản hồi; when thử lại; then đối soát và tránh tạo ý định trùng, lưu trạng thái chưa rõ cho tới khi có kết quả kiểm chứng được.
5. Given AUTH-Z/3 đã thu hồi quyền chuyển của OPS-Z trước lần ghi chưa gửi; when OPS-Z chốt bàn giao; then chặn hành động đó, không tạo biên nhận thành công, chuyển người đủ quyền và kiểm tra lại nguồn/quyền; không tự hủy quyết định nội dung hoặc POL-Z/v1.

Một bản bàn giao đề xuất phải ghi rõ phần nào đã kiểm tra và phần nào chưa có bằng chứng. Không tự đặt mã biên nhận thành công để lấp chỗ thiếu của đề.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao “tổng phí khớp” chưa đủ để kết luận bộ hợp đồng đúng?
2. Một quyết định thẩm định có điều kiện khác gì một phương án đã được khách hàng chấp thuận?
3. Có nên lấy phiên bản điều khoản mới nhất tại ngày dựng tài liệu không?
4. Manifest giúp kiểm soát điều gì và không thay được những gì?
5. Khi nào người nộp phí có thể được ghi thành bên mua hoặc người có quyền phản hồi?
6. Vì sao phải tách “ghi thất bại đã xác minh” với “mất phản hồi chưa rõ kết quả”?
7. In lại hợp đồng có được tự áp dụng quyền lợi hoặc mẫu điều khoản mới không?
8. Hồ sơ bổ sung chi phí cùng sự kiện có tự tạo một lần khấu trừ và một hạn mức mới không?

<details>
<summary>Gợi ý tự đối chiếu câu hỏi</summary>

1. Tổng có thể không đổi trong khi số tiền, phạm vi, khoản tăng hoặc người được bảo hiểm đổi. Cần đối chiếu từng dòng và nguồn.
2. Quyết định là kết quả chuyên môn theo quyền/phạm vi. Phương án được chấp thuận còn cần đúng nội dung trình bày, người phản hồi và các điều kiện áp dụng; không tự suy từ một nhãn duyệt.
3. Không. Phải theo cấu hình và căn cứ áp dụng của sản phẩm/hồ sơ, gồm quy định chuyển tiếp nếu có; ngày công bố mới hơn không tự thay phiên bản cần dùng.
4. Manifest nhận diện thành phần của bộ cụ thể và hỗ trợ so khớp bản kiểm tra/giao nhận. Nó không chứng minh nội dung đúng, chữ ký hợp lệ, hợp đồng có hiệu lực hoặc hạn mức còn đủ nếu chưa có kiểm tra tương ứng.
5. Chỉ khi có căn cứ xác định đúng tư cách và thẩm quyền, không dựa riêng vào việc chuyển tiền. Một người có thể mang nhiều vai trò nhưng phải được xác minh từng vai trò.
6. Trường hợp đầu biết chưa ghi thành công; trường hợp sau có thể đã ghi rồi. Xử lý như nhau dễ gây báo sai hoặc tạo trùng khi thử lại.
7. Không tự áp dụng. Giữ liên kết tới nội dung đã phát hành; thay đổi nội dung phải theo quy trình và căn cứ thích hợp, không che bằng thao tác in lại.
8. Không. Phải nối đúng sự kiện/hồ sơ, kiểm tra phần đã giữ/trả và tính phần tăng theo quy tắc sản phẩm; gửi trùng không tạo quyền lợi mới.

</details>

## 17. Checklist nghiệm thu đặc tả

- [ ] Phân biệt bộ giao khách hàng, hồ sơ căn cứ nội bộ và dữ liệu quản lý hợp đồng.
- [ ] Có nguồn và phiên bản cho từng nhóm trường trọng yếu.
- [ ] Bên mua, người được bảo hiểm và người thụ hưởng được xác định theo đúng vai trò.
- [ ] Không lấy người nộp tiền hoặc người gửi tệp thay người có quyền quyết định.
- [ ] Quyết định thẩm định xét đúng phương án, người và tập chứng cứ.
- [ ] Phản hồi được gắn với đúng gói nội dung và tư cách cần thiết.
- [ ] Khác biệt với báo giá ban đầu được thể hiện và xử lý rõ.
- [ ] Phí được đối chiếu theo cơ sở, khoản tăng, đơn vị, kỳ và từng quyền lợi.
- [ ] Điều kiện riêng có toàn văn, phạm vi và phiên bản phù hợp.
- [ ] Giới hạn năm, giới hạn phụ và khấu trừ giữ đúng ý nghĩa, đơn vị và quan hệ.
- [ ] Quy tắc thành phần chọn đúng sản phẩm, kênh, đối tượng và hình thức giao.
- [ ] Không tự lấy điều khoản hoặc mẫu mới nhất khi chưa có căn cứ áp dụng.
- [ ] Manifest nhận diện đúng tập tài liệu đã kiểm tra và được chuyển.
- [ ] Kiểm tra hiển thị phát hiện thiếu trang, cắt chữ, đảo người và đổi đơn vị.
- [ ] Cổng chốt kiểm tra lại phiên bản, thời hạn và quyền còn được sử dụng.
- [ ] Bổ sung, gửi trùng và thay đổi đồng thời không tạo bộ pha trộn nguồn.
- [ ] Ghi thất bại, mất phản hồi, thử lại và thành công từng phần có cách xử lý riêng.
- [ ] Trạng thái tổng hợp, phát hành, giao nhận và hiệu lực không bị gộp nhầm.
- [ ] In lại và sửa sau phát hành bảo toàn nội dung/lịch sử đã có.
- [ ] Dữ liệu quyền lợi nối được với phiên bản ngày sự kiện và sổ hạn mức đúng kỳ.

Điểm cần nhớ: một bộ hợp đồng có chất lượng phải trả lời được **nội dung gì, từ nguồn nào, đúng phiên bản nào, ai có quyền chốt và kết quả thực tế đã đến đâu**. Nếu chưa trả lời được một câu, hãy thể hiện khoảng trống và người xử lý thay vì lấp bằng giá trị mặc định.

## 18. Tài liệu tham khảo và phạm vi sử dụng

1. [Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026, Luật Kinh doanh bảo hiểm, nguồn Chính phủ](https://vanban.chinhphu.vn/?classid=0&docid=217203&pageid=27160). Đối chiếu Điều 17–19; không coi đây là thuật toán dựng bộ.
2. [AIA Việt Nam: Thẩm định bảo hiểm và các kết quả thẩm định](https://www.aia.com.vn/vi/song-khoe/loi-khuyen/tai-chinh/tham-dinh-bao-hiem.html). Chỉ dùng phần mô tả kết quả làm bối cảnh; không dùng làm quy tắc quyết định cho sản phẩm khác.
3. [Prudential: Hướng dẫn PRUOnline, cập nhật 15/07/2025](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/pruonline/huong-dan-su-dung-website-pruonline.pdf). Xem mục 9.1.6–9.1.7, trang 36–38, cho ví dụ xem/tải/xác nhận bộ điện tử; quy trình nội bộ trong bài là mô hình giả lập riêng.
