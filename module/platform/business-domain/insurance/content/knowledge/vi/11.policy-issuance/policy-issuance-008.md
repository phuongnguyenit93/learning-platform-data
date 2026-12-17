# Thời gian cân nhắc và yêu cầu hủy trong thời gian cân nhắc

> Thời gian cân nhắc phải được xác định từ căn cứ nhận hợp đồng phù hợp, không mặc định chạy từ ngày phát hành hoặc ngày đại lý tải tài liệu. Một yêu cầu được thực hiện đúng hạn cần được giữ nguyên dấu vết thời gian, dù việc xác minh bổ sung, quyết định xử lý và chuyển tiền hoàn diễn ra sau đó.

## Mục tiêu học tập

- Phân biệt hủy trong thời gian cân nhắc với rút hồ sơ trước phát hành, chấm dứt trước hạn và hủy vì nguyên nhân khác.
- Xác định đúng bên có quyền yêu cầu, người được bảo hiểm, người thụ hưởng và người nhận tiền hoàn.
- Đặc tả bằng chứng nhận hợp đồng, bộ quy tắc tính hạn và cách xử lý thời điểm tiếp nhận còn tranh chấp.
- Tách yêu cầu, hồ sơ bổ sung, kết luận hủy, nghĩa vụ hoàn tiền và kết quả thanh toán thành những đối tượng riêng.
- Kiểm chứng số phí được hoàn, từng khoản khấu trừ có căn cứ và việc chống hoàn tiền trùng.
- Thiết kế nhánh có sự kiện bảo hiểm, yêu cầu quyền lợi, nhiều hợp đồng hoặc thay đổi dữ liệu trong lúc xử lý.
- Viết tiêu chí nghiệm thu có thể đối chiếu với nguồn, phiên bản, thẩm quyền và kết quả thực tế.

## 1. Phạm vi: quyền cân nhắc khác với một nút “hủy hợp đồng”

Bài học tập trung vào phân tích nghiệp vụ từ sau khi phát hành, giao nhận hợp đồng đến tiếp nhận và xử lý yêu cầu từ chối tiếp tục tham gia trong thời gian cân nhắc. Không thiết kế một cơ chế hủy áp dụng chung cho mọi sản phẩm.

### 1.1 Căn cứ pháp lý cần đọc đúng phạm vi

Điều 35 Luật Kinh doanh bảo hiểm trong Văn bản hợp nhất 31/VBHN-VPQH nằm ở mục hợp đồng nhân thọ, sức khỏe. Với hợp đồng thuộc phạm vi điều này và có thời hạn trên một năm, bên mua được cân nhắc trong 21 ngày từ khi nhận hợp đồng. Khi thực hiện quyền từ chối tiếp tục tham gia, hợp đồng bị hủy; phí đã đóng được hoàn sau chi phí hợp lý nếu có và được thỏa thuận; doanh nghiệp không phải chi trả sự kiện bảo hiểm theo hậu quả nêu tại điều này. Không diễn giải thành mọi hợp đồng đều có 21 ngày, hoặc mọi sự kiện trong khoảng cân nhắc đều bị từ chối dù khách hàng không hủy. [Nguồn luật, Điều 35, trang 20](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=20).

Đối với dự án thực tế, pháp chế/nghiệp vụ sản phẩm phải xác nhận phạm vi áp dụng, điều khoản được giao, quy tắc thời hạn và hậu quả của từng loại yêu cầu. BA không tự thêm điều kiện làm mất quyền khách hàng bằng cách sao chép một màn hình hoặc biểu mẫu cũ.

### 1.2 Nguồn luật, điều khoản và cấu hình không thay nhau

Trang sản phẩm PRU-ĐẦU TƯ VỮNG TIẾN của Prudential có mô tả riêng về căn cứ ký nhận tài liệu giấy, xác nhận hủy và chi phí khám/xét nghiệm trong phần hỏi đáp thời hạn cân nhắc. Đây là ví dụ sản phẩm cụ thể, không phải quy tắc cho mọi kênh điện tử, mọi hợp đồng hay mọi khoản phí. Khi triển khai phải đối chiếu chính bộ điều khoản và phiên bản áp dụng cho hợp đồng. [Hỏi đáp sản phẩm](https://www.prudential.com.vn/vi/san-pham-bao-hiem/dau-tu/san-pham-bao-hiem-lien-ket-don-vi-pru-dau-tu-vung-tien/).

Phần còn lại của bài là thiết kế nghiệp vụ và tình huống giả lập. Mã hợp đồng, người, hạn chốt, chi phí, ma trận quyền và mốc xử lý đều dùng để học, không đại diện chính sách một doanh nghiệp. Thời hạn giải quyết nội bộ trong ví dụ không được trình bày như thời hạn pháp luật.

### 1.3 Phân loại yêu cầu trước khi chọn luồng

| Khách hàng đang muốn làm gì? | Cần phân loại | Không được tự suy ra |
|---|---|---|
| Không tiếp tục hồ sơ chưa phát hành | Rút yêu cầu tham gia | Đã tồn tại quyền hủy sau giao nhận |
| Từ chối tiếp tục tham gia theo cơ chế cân nhắc áp dụng | Hủy trong thời gian cân nhắc | Là chấm dứt trước hạn để nhận giá trị hoàn lại |
| Kết thúc hợp đồng ngoài cơ chế cân nhắc | Chấm dứt trước hạn theo căn cứ phù hợp | Được hoàn toàn bộ phí đã nộp |
| Chỉ muốn sửa thông tin hoặc đổi phương án | Yêu cầu thay đổi | Đã chọn hủy toàn bộ hợp đồng |
| Khiếu nại việc không được giao đúng tài liệu | Tranh chấp giao nhận/căn cứ tính hạn | Chắc chắn đã quá hạn vì ngày phát hành đã lâu |
| Nêu vi phạm nghĩa vụ cung cấp thông tin | Luồng xem xét căn cứ hủy/khắc phục khác | Chỉ còn lựa chọn hủy trong thời gian cân nhắc |

Một yêu cầu không thuộc cửa sổ cân nhắc không có nghĩa mọi quyền khác đã mất. Màn hình cần chuyển đúng nghiệp vụ, nêu căn cứ và giữ quyền khiếu nại thay vì chỉ hiển thị “hết hạn”.

## 2. Đúng người và đúng tư cách trước khi xử lý

Trong ví dụ hợp đồng cá nhân, Lan là bên mua, Minh là người được bảo hiểm, Bảo là người thụ hưởng, Dung là người tư vấn. Những vai trò này có thể trùng ở hợp đồng khác, nhưng không được gộp trong mô hình.

| Vai trò | Điều cần kiểm tra trong yêu cầu cân nhắc | Lỗi phải tránh |
|---|---|---|
| Bên mua bảo hiểm | Đúng hợp đồng, danh tính, ý chí và phạm vi yêu cầu | Dùng thông tin người được bảo hiểm để thay người ký yêu cầu |
| Người được bảo hiểm | Liên kết đúng quyền lợi, dữ liệu và yêu cầu đang có | Coi người được bảo hiểm luôn có quyền hủy thay bên mua |
| Người thụ hưởng | Quan hệ với quyền lợi; phạm vi được biết thông tin | Chuyển tiền hoàn phí cho người thụ hưởng chỉ vì có tên trên hợp đồng |
| Người đại diện | Căn cứ, thời hạn và phạm vi đại diện | Một giấy nộp hộ bị dùng như quyền quyết định và nhận tiền |
| Người tư vấn/đại lý | Vai trò tiếp nhận, chuyển và giải thích | Biến việc giữ yêu cầu ở kênh đại lý thành thời gian khách hàng chưa yêu cầu |
| Người thực hiện giao dịch hoàn | Quyền thao tác, hạn mức, kiểm tra người nhận | Quyền duyệt hủy tự động trở thành quyền ký lệnh ngân hàng |

Hợp đồng nhóm, bên mua là tổ chức, chuyển giao bên mua, đại diện theo pháp luật hoặc người yêu cầu đã thay đổi tình trạng pháp lý cần nhánh xác minh riêng. Không suy từ một giấy chứng nhận cá nhân rằng người giữ chứng nhận có toàn bộ quyền của bên mua hợp đồng gốc.

Cũng cần tách **quyền yêu cầu hủy** khỏi **quyền nhận tiền**. Người từng chuyển tiền có thể không phải bên có quyền nhận khoản hoàn; người thụ hưởng quyền lợi tử vong cũng không đương nhiên là người nhận hoàn phí. Căn cứ hoàn phải được nghiệp vụ xác định, kiểm tra tài khoản và ghi rõ trong quyết định, không dựa vào ô tài khoản được nhập gần nhất.

## 3. Năm đồng hồ và một căn cứ nhận hợp đồng

### 3.1 Không dùng ngày dễ lấy nhất để tính hạn

Cần lưu tối thiểu:

1. Thời điểm phát hành và tạo bộ tài liệu.
2. Thời điểm gửi, giao hoặc công bố tài liệu qua từng kênh.
3. Ngày/thời điểm nhận hợp đồng được chấp nhận làm căn cứ cùng bằng chứng.
4. Thời điểm khách hàng thể hiện yêu cầu và thời điểm kênh có thẩm quyền tiếp nhận.
5. Thời điểm xử lý nội bộ: bổ sung, quyết định, ghi hủy, lập lệnh hoàn, xác nhận hoàn.

Một dấu thời gian không thể thay cả năm. Đặc biệt, ngày nhân viên mở hồ sơ không được ghi đè ngày yêu cầu đã vào kênh tiếp nhận.

### 3.2 Bằng chứng cần liên kết với nội dung đã giao

Một bản ghi giao nhận đủ dùng cho nghiệp vụ cần trả lời:

- Hợp đồng nào, người nhận nào, nhận với tư cách gì?
- Bộ tài liệu và phiên bản nào đã được giao?
- Kênh nào, thời điểm nào, nguồn thời gian nào?
- Bằng chứng thô ở đâu và ai đã kết luận nó đủ làm căn cứ?
- Có tài liệu thiếu, người nhận khác hoặc kết quả đối soát chưa xong không?
- Kết luận có bị thay thế bằng một kết luận giao nhận khác không?

“Đã gửi email” là một sự kiện kỹ thuật; “đã nhận hợp đồng theo căn cứ áp dụng” là kết luận cần chứng cứ và quy tắc. Ngược lại, không được mặc định việc chưa ký một biểu mẫu nội bộ có nghĩa khách hàng chưa hề nhận được hợp đồng nếu đã có căn cứ hợp lệ khác.

### 3.3 Nhiều lần giao và nhiều bản tài liệu

Các tình huống phải phân biệt:

- Gửi lại nguyên bộ hợp đồng vì khách hàng cần thêm một bản.
- Cấp lại bản giấy hoặc tải lại tệp không thay nội dung hợp đồng.
- Giao bổ sung tài liệu mà lần giao trước còn thiếu.
- Phát hiện bộ đã giao sai người hoặc sai quyền lợi.
- Phát hành bản sửa có thay đổi nội dung và được chấp thuận theo quy trình riêng.

Không tự mở lại cửa sổ cân nhắc mỗi lần tải PDF; cũng không tự giữ mốc cũ khi phát hiện căn cứ nhận bộ hợp đồng vốn sai. Cần lưu quan hệ giữa các lần giao, phân loại thay đổi và chuyển người có thẩm quyền kết luận ảnh hưởng đến mốc tính hạn.

Một mốc nhận bị điều chỉnh phải có bản ghi cũ, bản thay thế, lý do, nguồn, người duyệt và danh sách yêu cầu bị ảnh hưởng. Việc sửa mốc không được âm thầm biến một yêu cầu đã được tiếp nhận đúng hạn thành yêu cầu quá hạn.

## 4. Hợp đồng quy tắc của phép tính thời hạn

BA nên đặc tả một bộ cấu hình có phiên bản được pháp chế/nghiệp vụ phê duyệt, thay vì viết cứng `ngày phát hành + 21`.

| Thành phần | Câu hỏi bắt buộc phải chốt |
|---|---|
| Phạm vi | Loại hợp đồng, thời hạn, sản phẩm, kênh và điều khoản nào áp dụng? |
| Mốc bắt đầu | Căn cứ nhận nào được dùng, ai có quyền kết luận? |
| Cách đếm | Theo ngày hay thời điểm; cách xác định ngày đầu/ngày cuối ra sao? |
| Múi giờ | Dấu thời gian gốc và múi giờ xét hạn là gì? |
| Ngày cuối đặc biệt | Ngày nghỉ, sự cố kênh, trở ngại hoặc tranh chấp xử lý theo căn cứ nào? |
| Sự kiện thể hiện quyền | Hành động, nội dung, chủ thể và kênh nào đủ để ghi nhận yêu cầu? |
| Thiếu chứng từ | Phần nào xác minh sau; phần nào khiến chưa xác định được yêu cầu của đúng người? |
| Thay căn cứ nhận | Ai quyết định, kết quả cũ được bảo toàn và đánh giá lại thế nào? |
| Cách hiển thị | Hiển thị ngày dự kiến, ngày đã xác định hay đang chờ xác minh? |
| Quy tắc chuyển tiếp | Hợp đồng cũ có dùng cấu hình mới không; tại sao? |

Trong các bài tập có tính ngày, đề bài cung cấp sẵn một mốc chốt đã được xác định trong bộ quy tắc giả lập. Người học không cần và không được tự suy một cách đếm có tính pháp lý cho mọi hợp đồng.

Một bộ đếm trên màn hình chỉ có giá trị khi biết nguồn và trạng thái xác minh của mốc nhận. Nếu còn tranh chấp ngày nhận, có thể hiển thị hai kịch bản để xử lý, nhưng không tự lấy kịch bản ngắn hơn để từ chối yêu cầu.

### 4.1 Đúng hạn khác với đầy đủ để quyết định hoặc thanh toán

Ví dụ kênh được chấp nhận đã nhận ý chí hủy rõ ràng của đúng bên mua lúc 23:58 ngày cuối, nhưng sáng hôm sau mới tạo công việc cho nhân viên. Không dùng thời điểm sáng hôm sau để làm lại phép xét hạn.

Nếu bộ chứng từ còn thiếu xác minh tài khoản hoàn, cần giữ riêng:

- Kết quả đã xác định về chủ thể, ý chí, phạm vi và thời điểm thực hiện quyền.
- Yêu cầu bổ sung tài khoản hoặc bằng chứng cần để xử lý tiếp.
- Kết luận chuyên môn/pháp lý còn mở và người có trách nhiệm.

Không đặt một rào cản kỹ thuật rằng phải đủ tài khoản ngân hàng, mẫu biểu và chữ ký kiểm soát nội bộ trước thời hạn thì mới được lưu dấu yêu cầu. Trường hợp ban đầu chưa xác định được người yêu cầu hoặc nội dung có thực sự là yêu cầu hủy, cần lập vấn đề để người có thẩm quyền đánh giá; không tự hứa mọi tin nhắn mơ hồ đều đủ điều kiện.

## 5. Mô hình nghiệp vụ tối thiểu

### 5.1 Tách đối tượng để giữ nguyên ý nghĩa

| Đối tượng | Nội dung chính | Quan hệ cần giữ |
|---|---|---|
| Cửa sổ cân nhắc | Phạm vi, mốc nhận, hạn chốt, phiên bản quy tắc | Một kết luận tính hạn dựa trên bộ căn cứ xác định |
| Lần giao nhận | Người nhận, tài liệu, thời gian, chứng cứ | Nhiều lần giao có thể liên quan một bộ hợp đồng |
| Yêu cầu cân nhắc | Ý chí, người yêu cầu, hợp đồng, phạm vi, thời gian | Một ý định có thể được gửi nhiều lần |
| Lần tiếp nhận | Kênh, dấu thời gian, mã gửi và tệp | Không mặc định là một yêu cầu mới |
| Mục bổ sung | Điều cần làm rõ, người phụ trách, phản hồi | Liên kết đúng yêu cầu và phiên bản chứng cứ |
| Kết luận xử lý | Căn cứ, kết quả, người duyệt, phạm vi, hậu quả | Không suy từ trạng thái công việc |
| Bảng tính hoàn | Phí nguồn, khoản được trừ, khoản không trừ, số hoàn | Phiên bản tiền và quyết định cụ thể |
| Nghĩa vụ hoàn | Số tiền được duyệt, người nhận, hạn xử lý áp dụng | Có thể chưa được thanh toán |
| Lệnh hoàn | Mã ý định trả tiền, lệnh, trạng thái gửi và đối soát | Nhiều phản hồi không tạo nhiều nghĩa vụ |
| Kết quả hoàn | Thành công, thất bại xác định hoặc chưa rõ | Chỉ kết luận đã trả khi có bằng chứng phù hợp |

Không dùng số chứng nhận làm khóa duy nhất nếu hợp đồng có nhiều chứng nhận. Không gộp các hợp đồng cùng bên mua vào một yêu cầu chỉ vì cùng tên hoặc số điện thoại.

### 5.2 Bản ghi xét hạn nên chứa gì?

Một bản ghi kiểm tra đề xuất gồm:

- `contractId`, phiên bản hợp đồng và bộ tài liệu liên quan.
- `policyholderId`, chủ thể thực hiện và căn cứ đại diện nếu có.
- Mã lần giao nhận, mã chứng cứ và kết luận nhận được chấp nhận.
- Phiên bản quy tắc, mốc bắt đầu, hạn cuối và múi giờ.
- Mã lần tiếp nhận yêu cầu, thời gian gốc, thời gian kênh nhận và thời gian nội bộ nhập.
- Kết quả: trong hạn, ngoài hạn theo căn cứ xác định hoặc chưa đủ căn cứ.
- Giải thích có thể đọc được và các vấn đề còn chờ.
- Người kiểm tra, quyền áp dụng và lần sửa/thay thế trước đó.

Đây là dữ liệu phân tích đề xuất, không phải bắt buộc dùng đúng tên trường hoặc một kiến trúc kỹ thuật cụ thể.

## 6. Tách trạng thái hủy khỏi trạng thái hoàn tiền

### 6.1 Bốn trục trạng thái

| Trục | Ví dụ trạng thái | Vì sao cần tách? |
|---|---|---|
| Căn cứ cân nhắc | Chưa xác minh / đã xác định / đang tranh chấp | Không biết hạn khác với chắc chắn quá hạn |
| Yêu cầu | Đã tiếp nhận / đang làm rõ / đã có kết luận / đã đóng xử lý | Tiếp nhận không phải phê duyệt |
| Tình trạng hợp đồng | Trạng thái được xác định theo quyết định và căn cứ áp dụng | Không đổi chỉ vì tạo yêu cầu hỗ trợ |
| Hoàn phí | Chưa tính / đã duyệt / chờ trả / chưa rõ kết quả / đã trả / trả thất bại | Đã hủy không đồng nghĩa tiền đã đến người nhận |

Có thể thêm trục thông báo và bàn giao nếu hệ thống có nhiều bộ phận. Một thông báo được gửi thành công không chứng minh người nhận đã nhận tiền.

### 6.2 Không thiết kế trạng thái gây hiểu nhầm

“Đã xử lý” có thể nghĩa là nhân viên đã đọc yêu cầu, đã có kết luận, đã ghi biến động hợp đồng hoặc đã thanh toán. Cần đặt tên theo kết quả cụ thể.

Ví dụ phù hợp:

- “Đã tiếp nhận yêu cầu, đang xác minh căn cứ nhận hợp đồng”.
- “Đã xác định yêu cầu trong hạn, chờ kết luận xử lý”.
- “Đã ghi kết quả hủy theo quyết định, khoản hoàn chờ đối soát”.
- “Ngân hàng chưa trả kết quả cuối, đang tra soát lệnh hoàn R01”.

Ví dụ không phù hợp: “Hủy thành công” ngay khi khách hàng bấm gửi; “Hoàn tất” khi nhân viên mới gửi lệnh ngân hàng; “Đang hiệu lực” không kèm thông tin có quyết định hủy đã được xác lập nhưng chưa đồng bộ sang cổng khách hàng.

## 7. Luồng xử lý từ tiếp nhận đến đóng nghĩa vụ

```mermaid
flowchart TD
    A["Nhận yêu cầu và giữ dấu thời gian gốc"] --> B["Nhận diện đúng hợp đồng và chủ thể"]
    B --> C["Đối chiếu lần giao nhận và bộ quy tắc"]
    C --> D{"Đủ căn cứ về quyền và thời hạn?"}
    D -->|"Chưa"| E["Làm rõ có mục tiêu, bảo toàn lần tiếp nhận"]
    E --> C
    D -->|"Có"| F["Kiểm tra phạm vi hủy và tình trạng liên quan"]
    F --> G["Lập kết luận cùng bảng tính hoàn có căn cứ"]
    G --> H["Người có quyền duyệt đúng bộ phiên bản"]
    H --> I["Ghi biến động hợp đồng và nghĩa vụ hoàn"]
    I --> J["Chuyển thông báo và lệnh hoàn đúng người"]
    J --> K{"Đã trả đủ, đúng và có bằng chứng?"}
    K -->|"Chưa"| L["Đối soát hoặc thử lại không trả trùng"]
    L --> K
    K -->|"Có"| M["Đối chiếu, lưu bằng chứng và đóng nghĩa vụ"]
```

Nhánh ngoài hạn hoặc không thuộc cơ chế áp dụng đi đến kết luận có giải thích và tuyến xử lý thích hợp; không đi thẳng từ phép tính tự động đến xóa dữ liệu hợp đồng. Nhánh còn sự kiện bảo hiểm hoặc tranh chấp phải có người chịu trách nhiệm giải quyết mâu thuẫn trước các hành động có hậu quả không thể đảo bằng một nhãn trạng thái.

Cần nghiệm thu cả chuyển trách nhiệm: người gửi đã lập bản bàn giao, hệ thống đã ghi, bên nhận đã nhận và tác vụ tài chính đã thực hiện là bốn bằng chứng khác nhau.

## 8. Hoàn phí: từ tổng đã đóng đến khoản thực sự phải trả

### 8.1 Không lấy giá trị tài khoản thay tổng phí mà không có căn cứ

Bảng tính cần chỉ ra đúng nguồn tiền của hợp đồng, từng sản phẩm và từng khoản điều chỉnh. Với sản phẩm có cấu trúc tài khoản, phí đóng thêm hoặc nhiều quyền lợi, phải lấy phương pháp đúng điều khoản áp dụng; không tự chọn một công thức chỉ vì hệ thống đã có sẵn số dư.

Một mô hình kiểm soát giả lập có thể viết:

**Số còn phải hoàn = Phí thuộc phạm vi được hoàn − Khoản khấu trừ được chấp nhận có căn cứ − Khoản đã hoàn cho cùng nghĩa vụ.**

Công thức chỉ mô tả cách đối chiếu sau khi nghiệp vụ xác định các thành phần. Không cho phép nhân viên tự coi mọi chi phí vận hành là khoản được trừ, không mặc định phí sản phẩm bổ trợ, thuế, lãi hay biến động đầu tư đều được xử lý giống nhau.

### 8.2 Mỗi khoản trừ cần có đường truy nguyên

Một dòng khấu trừ nên thể hiện:

- Căn cứ trong bộ điều khoản và phiên bản áp dụng.
- Loại chi phí, chứng từ, đối tượng và hợp đồng liên quan.
- Số thực tế, phần được phép tính vào lần hoàn này và người xác nhận.
- Kiểm tra khoản đó đã bị trừ hoặc hoàn trước đây chưa.
- Kết quả được tính hoặc bị loại, kèm lý do.

Chứng từ khám của người khác, chi phí bị hủy, chi phí đã được nhà cung cấp ghi giảm hoặc khoản không có căn cứ không thể tự đi vào phép trừ. Trường hợp chưa xác minh xong phải để trạng thái mở, không điền một khoản ước tính như số được duyệt.

### 8.3 Đúng người, đúng lệnh và đúng kết quả

Kiểm tra người hưởng khoản hoàn độc lập với người đã nộp phí và người thụ hưởng bảo hiểm. Nếu hoàn về tài khoản khác nguồn nộp, cần căn cứ và thẩm quyền cụ thể, không cho phép đổi bằng một cuộc gọi chưa xác thực.

Bản gửi ngân hàng cần nối với một nghĩa vụ và một ý định trả tiền. Phản hồi lặp hoặc người dùng bấm lại không tạo nghĩa vụ mới. Nếu ngân hàng chưa trả kết quả cuối, phải đối soát lệnh cũ trước khi phát sinh hành động có thể trả tiền thêm. Thất bại chắc chắn trước khi ghi lệnh khác với gửi rồi bị mất phản hồi.

## 9. Ví dụ hoàn chỉnh: yêu cầu sát hạn, tài khoản bổ sung sau và một lần mất phản hồi

Toàn bộ dữ kiện mục này là giả lập. Sản phẩm cá nhân `NH-FL/v3`, kỳ hạn 20 năm, có điều khoản cân nhắc đã được pháp chế/nghiệp vụ phê duyệt cho case. Không áp dụng các mốc dưới đây cho sản phẩm khác.

### 9.1 Dữ kiện nền và bộ quy tắc đã chốt

| Thành phần | Dữ kiện case |
|---|---|
| Hợp đồng | `POL-FL1108`, bên mua Lan `PH-L`, người được bảo hiểm Minh `IN-M`, người thụ hưởng Bảo `BEN-B` |
| Bộ đã phát hành | `PACK-1108/v1`, ngày 01/06/2027; chưa có bản thay đổi nội dung |
| Căn cứ nhận | `RECEIPT-1108/01`: Lan nhận đúng bộ v1 ngày 03/06/2027, được `OPS-08` xác minh ngày 04/06 |
| Cấu hình giả lập | `FL-RULE/v3`, múi giờ Asia/Ho_Chi_Minh; trong case đã xác định hạn cuối là 24/06/2027 23:59:59; không có điều chỉnh ngày cuối |
| Phạm vi | Yêu cầu hủy toàn bộ gói chính và bổ trợ đi cùng; không có hợp đồng khác trong phạm vi |
| Quy tắc tiếp nhận của case | Cổng xác thực nhận yêu cầu rõ ý chí, đúng bên mua và đúng hợp đồng là bằng chứng thực hiện yêu cầu; xác minh tài khoản hoàn có thể bổ sung sau |
| Phí nguồn | Chính 24.000.000 đồng, bổ trợ 3.000.000 đồng; đã công nhận thu và phân bổ đúng hợp đồng, tổng 27.000.000 đồng |
| Chi phí | Chứng từ khám `MED-COST/1` 650.000 đồng được kiểm chứng và được phép trừ theo điều khoản giả lập; khoản xử lý hành chính 350.000 đồng không có căn cứ trừ |
| Dữ liệu liên quan | `CLAIM-CHECK/r3` không có yêu cầu quyền lợi hoặc thông tin sự kiện đang mở trong phạm vi kiểm tra của case |
| Quyền xử lý | `OPS-08` xác minh; `SUP-08` duyệt kết luận; `FIN-08` ghi nghĩa vụ và chuyển chi; `PAY-08` ký lệnh, mỗi quyền được xác nhận theo ma trận `AUTH-FL/v2` |

Phạm vi kiểm tra sự kiện được ghi rõ, không coi một ảnh chụp “không có hồ sơ” là cam kết rằng không thể có sự kiện được thông báo về sau.

### 9.2 Diễn biến đã xảy ra

| Thời điểm, cùng múi giờ +07:00 | Bằng chứng và kết quả |
|---|---|
| 24/06, 23:58:40 | Lan đăng nhập cổng xác thực, chọn đúng hợp đồng và xác nhận hủy cả gói; cổng nhận `REQ-FL/01`, mã gửi `SUB-0081`, lưu nội dung và thời gian gốc |
| 25/06, 08:10 | Nhân viên nhận công việc từ hàng đợi; không đổi thời điểm tiếp nhận thành 08:10 |
| 25/06, 09:00 | `OPS-08` chốt `TIME-CHECK/1`: yêu cầu đã vào kênh của case trước hạn 79 giây; tài khoản hoàn còn cần đối chiếu |
| 25/06, 10:30 | `SUP-08` duyệt `DEC-FL/01` trên đúng căn cứ; case quy định kết quả hủy được xác lập tại mốc này theo kết luận đã duyệt, không gán mốc này thành quy tắc chung của luật |
| 25/06, 10:31 | Ghi biến động hợp đồng `CANCEL-1108/01` và nghĩa vụ hoàn chờ xác minh đích nhận; thông báo kết luận đã gửi cho Lan, chưa thông báo tiền đã trả |
| 27/06, 10:00 | Lan bổ sung chứng cứ tài khoản của mình; `BANK-VERIFY/1` xác nhận đích nhận phù hợp quyết định; đây là bổ sung vào REQ-FL/01, không phải yêu cầu hủy mới |
| 27/06, 11:00 | `FIN-08` lập bảng hoàn `REF-CALC/1`, kiểm tra không có hoàn trước hoặc lệnh khác; `PAY-08` duyệt ý định chi `REF-INTENT/01` 26.350.000 đồng |
| 27/06, 11:05 | Gửi lệnh `BANK-ORDER/01`; đường truyền mất phản hồi sau khi gửi, kết quả chưa rõ; không phát sinh ý định hoàn thứ hai |
| 28/06, 09:15 | Tra soát trả thông tin đang xử lý đúng BANK-ORDER/01; giữ trạng thái chưa có kết quả cuối |
| 29/06, 14:00 | Nhận xác nhận ngân hàng `BANK-FINAL/01` ghi thành công 26.350.000 đồng đến đích được duyệt; đối chiếu đúng một nghĩa vụ, đóng khoản hoàn và thông báo kết quả thực tế |

Khoảng 79 giây được tính từ 23:58:40 đến 23:59:59. Không đổi thành “ngày nhân viên nhận việc” hoặc “ngày đủ chứng từ”.

### 9.3 Bảng tính hoàn đã điền

| Dòng | Số tiền đồng | Xử lý và căn cứ |
|---|---:|---|
| Phí chính thuộc phạm vi | 24.000.000 | Có giao dịch công nhận thu, phân bổ và thuộc quyết định hủy |
| Phí bổ trợ thuộc phạm vi | 3.000.000 | Gói giả lập quy định hoàn cùng phạm vi; không suy cho mọi sản phẩm |
| Tổng phí được xét hoàn | 27.000.000 | Không cộng giao dịch thông báo trùng |
| Chi phí khám được trừ | 650.000 | MED-COST/1 và điều khoản v3 được xác nhận |
| Phí hành chính đề xuất | 350.000 | Không có căn cứ, không đưa vào phép trừ |
| Đã hoàn trước cùng nghĩa vụ | 0 | Đối soát tại ảnh chụp trước lập lệnh |
| Nghĩa vụ hoàn được duyệt | 26.350.000 | 27.000.000 − 650.000 − 0 |
| Số đã hoàn có bằng chứng cuối ngày 29/06 | 26.350.000 | BANK-FINAL/01 |
| Nghĩa vụ còn lại sau đối chiếu | 0 | Không coi mất phản hồi ngày 27/06 là một lần trả thêm |

Kết quả sai thường gặp là 26.000.000 đồng do trừ cả phí hành chính chưa có căn cứ, hoặc 52.700.000 đồng do gửi hai lệnh cho cùng nghĩa vụ. Cả hai đều sai dù công thức trừ của từng màn hình có vẻ đúng.

### 9.4 Ba quyết định thiết kế và lý do

1. **Giữ thời điểm thực hiện yêu cầu tách khỏi ngày đủ hồ sơ chi trả.** Nếu chỉ có `completedAt`, hệ thống có thể làm mất việc khách hàng đã thực hiện quyền trước hạn; nếu chỉ có `receivedAt`, lại không biết tài khoản hoàn đã được xác minh hay chưa. Thiết kế hai lớp cho phép bảo toàn quyền và kiểm soát tiền đồng thời.
2. **Khóa phép tính theo phạm vi và chứng từ, không theo tổng tiền dễ lấy.** Tổng thu 27 triệu chỉ là đầu vào. Dòng 650 nghìn được dùng nhờ có căn cứ, dòng 350 nghìn bị loại vì thiếu căn cứ. Một trường “tổng chi phí” không giải thích được khác biệt này.
3. **Quản lý nghĩa vụ hoàn tách khỏi lệnh và phản hồi ngân hàng.** Mất phản hồi là trạng thái chưa rõ của một lệnh, không phải giấy phép trả lần nữa. Cơ chế đối soát giữ quyền nhận đủ tiền của Lan mà không tạo hai lần thanh toán.

### 9.5 Bản bàn giao đã hoàn chỉnh

| Thành phần `HANDOFF-FL1108/01` | Giá trị đã xác định tại 27/06, 11:02 |
|---|---|
| Ý định và phạm vi | REQ-FL/01, hủy toàn bộ POL-FL1108 và gói được xác định trong DEC-FL/01 |
| Chủ thể | Lan PH-L; Minh IN-M là người được bảo hiểm, Bảo BEN-B không phải đích hoàn |
| Căn cứ thời hạn | RECEIPT-1108/01, FL-RULE/v3, TIME-CHECK/1; yêu cầu trong hạn theo case |
| Trạng thái hợp đồng | CANCEL-1108/01 đã ghi theo DEC-FL/01, mốc đã duyệt 25/06 10:30 |
| Nghĩa vụ tài chính | REF-CALC/1, hoàn 26.350.000 đồng; không có hoàn trước, không có nghĩa vụ trùng |
| Đích nhận | Tài khoản Lan đã xác minh bằng BANK-VERIFY/1; số tài khoản được che khi hiển thị ngoài bộ phận chi trả |
| Bộ căn cứ kiểm tra | `SNAP-FL1108/r7` liên kết POL-FL1108, PACK-1108/v1, RECEIPT-1108/01, FL-RULE/v3, REQ-FL/01 và SUB-0081, TIME-CHECK/1, DEC-FL/01, CANCEL-1108/01, MED-COST/1, BANK-VERIFY/1, REF-CALC/1, REF-INTENT/01, CLAIM-CHECK/r3 và AUTH-FL/v2; các giao dịch thu/phân bổ, số đã hoàn và trạng thái lệnh được đối chiếu trong bảng hoàn, không chỉ kiểm tra tổng 26.350.000 |
| Quyền và chốt | FIN-08 lập/chuyển, PAY-08 tiếp nhận/ký lệnh đúng phạm vi AUTH-FL/v2; ngay lúc ghi, nền r7 và các quyền còn hợp lệ, bản bàn giao ghi thành công |
| Bên nhận | PAY-08 xác nhận đã nhận bằng `ACK-PAY/01`; chưa có BANK-ORDER/01 ở mốc 11:02 |
| Việc còn mở | Thực hiện lệnh hoàn và đối chiếu kết quả; không ghi “đã trả” ở bản bàn giao này |
| Kết quả bổ sung sau bàn giao | BANK-FINAL/01 ngày 29/06 cho phép đóng nghĩa vụ, được nối lại lịch sử, không sửa hồi tố nội dung bàn giao 27/06 |

Nếu một chứng từ chi phí hoặc đích nhận thay đổi giữa kiểm tra và ghi, phải dừng sử dụng kết quả r7, đánh giá lại phần ảnh hưởng và giữ lịch sử. Không đổi bộ căn cứ dưới cùng một mã như thể bên ký đã duyệt nội dung mới. Riêng kết luận xác minh đích nhận bị thu hồi vẫn làm cổng chi chưa đạt dù tên và số tài khoản không đổi; điều đó không tự sửa thời điểm thực hiện yêu cầu, hủy kết luận trong hạn hoặc xóa nghĩa vụ hoàn đã được xác lập. Bằng chứng mới và quyền ký lệnh cần được kiểm tra tại hành động tiếp theo, không kế thừa từ riêng ACK-PAY/01.

### 9.6 Ngoại lệ cần quyết định riêng

- **Chỉ có Dung gửi lời nhắn:** tiếp nhận và chuyển đúng người xác minh thẩm quyền/ý chí; không tự coi là yêu cầu của Lan hoặc tự bỏ qua mốc Dung đã tiếp nhận theo phạm vi đại lý được giao.
- **Ngày nhận đang tranh chấp:** giữ các nguồn, tính kịch bản và chuyển người có quyền xác định; không tự lấy 01/06 phát hành làm mốc thay thế.
- **Xuất hiện thông tin sự kiện bảo hiểm:** gắn vấn đề liên hồ sơ cho nghiệp vụ/pháp chế; không dùng nút hủy để tự đóng hồ sơ quyền lợi hoặc tự hứa vừa hoàn phí vừa trả quyền lợi.
- **Lan gửi lại SUB-0081:** gắn lần nhận vào REQ-FL/01, không nhân đôi nghĩa vụ hoàn và không dời thời điểm ban đầu.
- **Lan đổi ý sau khi đã có kết quả hủy:** ghi một yêu cầu riêng để người có quyền đánh giá, không tự đảo CANCEL-1108/01 hoặc coi hợp đồng phục hồi ngay.
- **Ngân hàng báo thất bại cuối:** nghĩa vụ chưa trả vẫn còn; lập bước khắc phục có kiểm soát, không đánh dấu khách hàng đã nhận tiền.
- **BANK-VERIFY/1 bị thu hồi trước khi ký lệnh:** giữ yêu cầu trong hạn và nghĩa vụ hoàn, dừng chuyển chi theo đích chưa còn căn cứ; chuyển xác minh lại, không tự đổi tài khoản hoặc nói đã thanh toán.

## 10. Quy tắc nghiệp vụ và tiêu chí nghiệm thu mẫu

Các quy tắc dưới đây là yêu cầu thiết kế của tình huống giả lập, không thay thế việc phê duyệt điều khoản thực tế.

| Mã | Given — dữ kiện | When — thao tác | Then — kết quả cần đối chiếu |
|---|---|---|---|
| AC01 | Có ngày phát hành nhưng chưa xác định căn cứ nhận | Mở cửa sổ cân nhắc | Hiển thị thiếu căn cứ nhận, không tự tính từ ngày phát hành |
| AC02 | Cổng nhận đúng yêu cầu của Lan trước hạn, nhân viên đọc sau hạn | Xét thời gian | Dùng SUB-0081 và nguồn thời gian đã xác định, bảo toàn thời điểm 23:58:40 |
| AC03 | Tài khoản hoàn bổ sung 27/06 cho REQ-FL/01 | Nhận chứng từ | Bổ sung vào ý định cũ, không thay ngày yêu cầu hoặc tự kết luận quá hạn |
| AC04 | BEN-B là người thụ hưởng, không phải đích hoàn trong quyết định | Tạo lệnh hoàn | Chặn lựa chọn BEN-B chỉ từ vai trò thụ hưởng; yêu cầu căn cứ phù hợp |
| AC05 | Có chi phí khám 650.000 được phép và phí hành chính 350.000 không có căn cứ | Tính hoàn | Kết quả 26.350.000, dòng không được trừ vẫn có lý do loại |
| AC06 | Một lần gửi lặp cùng ý định và nội dung | Tiếp nhận lại | Giữ nhiều lần nhận nhưng một yêu cầu và một nghĩa vụ hoàn |
| AC07 | Ngân hàng chưa trả kết quả cuối cho BANK-ORDER/01 | Nhân viên bấm trả lại | Đối soát lệnh cũ; không tự tạo khoản trả thêm |
| AC08 | Có kết quả hủy đã ghi, chưa có bằng chứng hoàn tiền cuối | Hiển thị tiến độ | Phân biệt trạng thái hợp đồng và hoàn phí đang chờ |
| AC09 | Có thông tin sự kiện mới liên quan thời kỳ đang xét | Chốt hành động tiếp theo | Mở nhánh phối hợp có thẩm quyền, không tự đóng yêu cầu quyền lợi chỉ bằng trạng thái hủy |
| AC10 | Dữ liệu nguồn hoặc quyền chuyển thay đổi sau kiểm tra r7 | Ghi bàn giao | Không công bố r7 như kết quả của nền mới; lưu lý do và kiểm tra lại |
| AC11 | BANK-FINAL/01 xác nhận đúng số/đích/ý định | Đối chiếu | Ghi một khoản đã trả 26.350.000, nghĩa vụ còn 0, phản hồi lặp không trả thêm |
| AC12 | Kết quả ghi/gửi chưa rõ do mất phản hồi | Thử lại | Tra trạng thái bằng đúng mã trước; phân biệt với thất bại đã xác nhận, không tạo biên nhận giả |
| AC13 | BANK-VERIFY/1 bị thu hồi trước ký lệnh, dù số tài khoản chưa đổi | Chốt chuyển chi | Chặn chi theo kết luận đích nhận cũ và yêu cầu xác minh có thẩm quyền; giữ lịch sử yêu cầu trong hạn, kết luận hủy và nghĩa vụ hoàn, không tự đổi đích hoặc xóa khoản phải trả |

## 11. Bổ sung, yêu cầu trùng và xử lý đồng thời

### 11.1 Bổ sung không phải lúc nào cũng là thay ý chí

Bổ sung tài khoản, bằng chứng nhận hợp đồng hoặc bản xác thực người ký có thể hoàn thiện yêu cầu hiện hữu. Yêu cầu chỉ hủy một sản phẩm thay vì cả gói, thay người nhận tiền hoặc rút lại ý chí lại có thể ảnh hưởng phạm vi và cần đánh giá riêng.

Mỗi lần bổ sung cần mã mục, tài liệu thay thế cho cái gì, người cung cấp, thời gian nhận, kết luận kiểm tra và người có quyền đánh giá. “Đã có tệp” không đồng nghĩa “đã đủ để kết luận”. Không xóa bản chứng cứ trước đó vì khách hàng gửi bản rõ hơn.

### 11.2 Bốn kiểu trùng khác nhau

1. **Trùng lần truyền:** cùng mã gửi được hệ thống gửi lại.
2. **Trùng tài liệu:** cùng tệp hoặc cùng chứng cứ được tải lên nhiều lần.
3. **Trùng ý định:** khách hàng gửi qua cổng và tại quầy cho cùng yêu cầu.
4. **Hai ý định khác nhau:** hủy hợp đồng A và hỏi sửa hợp đồng B của cùng một bên mua.

Chỉ ba loại đầu có thể quy về một ý định sau khi kiểm chứng. Không gộp hợp đồng khác hoặc phạm vi khác chỉ vì cùng tên, cùng tài khoản hay cùng ngày.

### 11.3 Hai người cùng xử lý một nghĩa vụ hoàn

Nếu FIN-A và FIN-B cùng đọc “chưa trả”, cả hai không được cùng biến toàn bộ số hoàn thành lệnh mới. Nghiệp vụ cần một kết quả được chốt trên đúng nền: một nghĩa vụ, phần đã trả, phần đang chờ và phần còn được phép chi.

Khi nhận thêm thông tin ghi giảm thu phí, yêu cầu đổi đích hoàn hoặc kết quả sự kiện, kiểm tra ảnh hưởng đến những lệnh chưa thực hiện. Không tự thu hồi tiền đã trả hoặc sửa hợp đồng đã có kết quả chỉ vì một bản ghi mới xuất hiện; chuyển đúng người có quyền cùng phương án đối soát.

## 12. Liên kết với sự kiện bảo hiểm, phiên bản hiệu lực và hạn mức

### 12.1 Không dùng thời gian cân nhắc như một loại loại trừ mặc định

Trong lúc có yêu cầu hủy và thông tin sự kiện, hệ thống cần tập hợp căn cứ để người có thẩm quyền xác định hậu quả phù hợp. Phải biết yêu cầu hủy có hợp lệ không, phạm vi nào, quyết định nào đã được xác lập và thời điểm nào áp dụng. Không tự chọn vừa hoàn phí vừa trả quyền lợi, cũng không coi chỉ cần mở yêu cầu hỗ trợ là mọi bảo vệ đã mất.

Cần lưu **thời gian hiệu lực nghiệp vụ** và **thời gian hệ thống ghi nhận** riêng. Một quyết định được nhập hôm nay nhưng có căn cứ áp dụng cho khoảng thời gian khác phải giữ được cả hai; không sửa lùi dấu thời gian nhập để làm mất bằng chứng.

### 12.2 Tình huống độc lập về hồ sơ quyền lợi

Tình huống này **không phải POL-FL1108**, không có yêu cầu hủy và không cộng tiền với case hoàn phí. Hợp đồng sức khỏe giả lập `POL-U` có:

- Sự kiện E1 ngày 10/05; phiên bản V1 còn hiệu lực ngày này, hạn mức chung 30 triệu đồng, khấu trừ 3 triệu cho E1.
- V2 từ 01/06 nâng hạn mức lên 50 triệu, không có điều khoản áp dụng lại cho E1.
- Sổ V1 đã trả 11 triệu, đang giữ hợp lệ cho sự kiện khác 9 triệu; khoản giữ này chưa nằm trong 11 triệu.
- E1 có chi phí đủ điều kiện 15 triệu, chưa có giữ chỗ và chưa trả trước; quy tắc mẫu trừ khấu trừ rồi mới chặn theo phần hạn mức còn.

Kết quả phân tích: dùng V1 theo ngày sự kiện, không dùng V2 vì ngày nộp hồ sơ muộn hơn. E1 sau khấu trừ là 12 triệu; hạn mức khả dụng tại ảnh chụp là `30 − 11 − 9 = 10` triệu, nên mức có thể ghi giữ mới tối đa 10 triệu nếu các kiểm tra còn lại đạt. Đây là kết quả giữ trong ví dụ, chưa phải bằng chứng đã trả.

Nếu cùng ý định E1 được gửi lại, không giữ thêm 10 triệu. Nếu E2 khác đòi giữ 7 triệu đồng đồng thời, hai quyết định phải kiểm tra trên sổ đã cập nhật; sau khi E1 giữ 10 thì phần khả dụng là 0, không cho E2 sử dụng lại con số 10 cũ. Khi có giải phóng khoản giữ, phải nêu lý do và cập nhật sổ theo sự kiện; không “đặt lại” hạn mức chỉ vì đã in chứng nhận mới.

Mục đích của liên kết này là tránh nhầm **nghĩa vụ hoàn phí** với **hạn mức chi trả quyền lợi**. Hai sổ có ý nghĩa, đơn vị nghiệp vụ và căn cứ khác nhau; không trừ khoản hoàn phí vào hạn mức sức khỏe để cho ra một con số tiện xử lý.

## 13. Màn hình, thông báo và đối soát vận hành

Màn hình tiếp nhận nên cho thấy tên nghiệp vụ, hợp đồng, vai trò người yêu cầu, phạm vi, dấu thời gian và vấn đề còn thiếu. Không bắt khách hàng chọn lý do giữ chân mới được gửi yêu cầu nếu đó không phải điều kiện thực hiện quyền áp dụng.

Màn hình nhân viên cần có:

- Căn cứ nhận và đường dẫn bằng chứng theo quyền truy cập.
- Kết quả tính hạn có giải thích, phiên bản quy tắc và trạng thái tranh chấp nếu có.
- Các hợp đồng/phạm vi được yêu cầu, không chọn mặc định tất cả hợp đồng cùng khách hàng.
- Bảng phí nguồn, khoản được trừ, khoản bị loại và khoản đã hoàn.
- Trạng thái hủy, thông báo, bàn giao, lệnh tiền và kết quả cuối riêng.
- Cảnh báo yêu cầu quyền lợi, thay đổi người nhận, lệnh tiền chưa rõ và thay căn cứ tính hạn.
- Tác nhân quyết định và tác nhân thực hiện, không chỉ tên người đóng công việc.

Thông báo “đã tiếp nhận” cần nêu rõ chưa phải xác nhận kết quả hủy hoặc đã chuyển tiền. Thông báo kết luận phải nói đúng phạm vi, số tiền và phần còn chờ. Khi còn tranh chấp, thông báo cần chỉ ra vấn đề đang xác minh và đầu mối, không lặp câu chung “thiếu hồ sơ” mà không có mục cụ thể.

Báo cáo vận hành nên phân tách thời gian chờ khách hàng, chờ xác minh nội bộ, chờ phê duyệt và chờ ngân hàng. Không dùng ngày nhân viên đóng việc làm mốc đánh giá khách hàng có thực hiện yêu cầu đúng hạn hay không. Danh sách sắp hết hạn phải dựa trên mốc đã xác định, kèm nhãn “chưa đủ căn cứ” cho trường hợp còn tranh chấp.

## 14. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách sửa trong đặc tả |
|---|---|---|
| Tính từ ngày phát hành vì dễ lấy | Rút ngắn hoặc sai cửa sổ của khách hàng | Liên kết căn cứ nhận và quy tắc áp dụng |
| Áp 21 ngày cho mọi hợp đồng | Sai phạm vi sản phẩm/cơ chế | Xác định phạm vi trước khi tính |
| Coi mọi lần tải tài liệu là nhận lần đầu | Tạo cửa sổ mới không có căn cứ | Phân biệt gửi lại, cấp lại, bổ sung và sửa nội dung |
| Dùng ngày đủ tài khoản hoàn làm ngày yêu cầu | Biến yêu cầu kịp hạn thành muộn | Tách thực hiện quyền và hoàn thiện thủ tục chi |
| Coi mọi lời hỏi của đại lý là ý chí hủy của bên mua | Hủy sai người hoặc bỏ sót yêu cầu thực | Kiểm tra nội dung, tư cách và phạm vi tiếp nhận |
| Chỉ cần là người được bảo hiểm thì được hủy | Gộp sai vai trò | Kiểm tra quyền theo hợp đồng và đại diện |
| Hoàn cho người thụ hưởng theo tên có sẵn | Trả sai người | Xác định đích hoàn bằng căn cứ riêng |
| Trừ toàn bộ chi phí vận hành | Hoàn thiếu và không giải thích được | Mỗi khoản trừ có điều khoản, chứng từ và phê duyệt |
| Dùng giá trị hoàn lại của chấm dứt trước hạn | Áp sai phương pháp thanh toán | Phân loại yêu cầu và công thức đúng phạm vi |
| Gắn nhãn hủy ngay khi gửi form | Trạng thái hợp đồng sai | Phân biệt tiếp nhận và kết quả có căn cứ |
| Hủy xong nghĩa là tiền đã trả | Thông báo sai, mất nghĩa vụ tài chính | Tách quyết định, nghĩa vụ và kết quả thanh toán |
| Mất phản hồi thì gửi lệnh mới | Hoàn phí trùng | Đối soát cùng ý định trước khi thử lại |
| Xóa hồ sơ quyền lợi khi có yêu cầu hủy | Mất bằng chứng, tự quyết hậu quả | Giữ hồ sơ, phối hợp xác định căn cứ và phạm vi |
| Sửa mốc nhận không đánh giá hồ sơ đã quyết định | Kết quả không tái dựng được | Phiên bản hóa, lưu thay thế và tác động |
| Coi không hủy trong hạn là đồng ý mọi thay đổi về sau | Mất ranh giới chấp thuận | Quản lý thay đổi hợp đồng bằng quy trình riêng |

## 15. Bài thực hành

Các bài dưới đây độc lập, không dùng số liệu của nhau hoặc cộng vào case POL-FL1108. Mốc cuối đã được người có thẩm quyền xác định theo bộ quy tắc giả lập của từng đề.

### Bài 1. Yêu cầu trước hạn nhưng nhân viên xử lý sau

Hợp đồng A thuộc cơ chế cân nhắc của sản phẩm. Mốc cuối được chốt là 21/08/2027 23:59:59 +07:00. Cổng được chấp nhận đã xác thực đúng bên mua, đúng hợp đồng và nhận ý chí hủy rõ ràng lúc 21/08 23:59:10. Ngày 22/08 nhân viên mới nhận việc. Tài khoản hoàn được xác minh ngày 24/08. Quy tắc đề bài cho phép bổ sung tài khoản sau tiếp nhận mà không thay ngày thực hiện yêu cầu.

**Đầu ra:** kết luận về thời gian; ba dấu thời gian phải giữ; phần nào còn không được suy ra; hai tiêu chí Given–When–Then.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

Yêu cầu đã được kênh của đề nhận trước mốc cuối 49 giây. Giữ thời điểm cổng nhận 21/08, thời điểm nội bộ xử lý 22/08 và thời điểm xác minh tài khoản 24/08. Có thể lưu thêm thời điểm người dùng thao tác, nhưng không thay nguồn thời gian đã được chọn.

Kết luận trong hạn không chứng minh đã có quyết định hủy, số hoàn hoặc tiền đã trả. Tài khoản được xác minh sau không tự biến yêu cầu này thành muộn.

- Given cổng nhận ý chí hợp lệ lúc 23:59:10 và hạn cuối 23:59:59; When nhân viên xét hạn ngày 22/08; Then kết quả dùng dấu tiếp nhận gốc và được phân loại trong hạn.
- Given yêu cầu gốc trong hạn, tài khoản hoàn đang thiếu; When nhận bằng chứng ngày 24/08; Then cập nhật mục bổ sung và không sửa ngày yêu cầu thành 24/08.

</details>

### Bài 2. Tính khoản hoàn từ những dòng có căn cứ

Yêu cầu B đã được kết luận thuộc cơ chế hoàn trong thời gian cân nhắc; phạm vi gồm chính và bổ trợ. Phí chính được hoàn 18 triệu, phí bổ trợ được hoàn 2 triệu. Điều khoản giả lập chỉ cho trừ chi phí khám hợp lệ thực tế trong case: chứng từ E1 0,4 triệu được duyệt. Nhân viên đề xuất thêm phí hành chính 0,2 triệu nhưng không có căn cứ. Nghĩa vụ của B đã hoàn thành công trước đó 3 triệu, thuộc cùng phạm vi và phải đối trừ. Không có lệnh đang chờ hay khoản khác.

**Đầu ra:** bảng tính số còn phải hoàn, lý do giữ/loại từng khoản và một kiểm tra chống hoàn trùng. Đơn vị triệu đồng.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

Phí thuộc phạm vi bằng `18 + 2 = 20`. Khấu trừ hợp lệ là `0,4`; phí hành chính `0,2` không được trừ. Tổng nghĩa vụ sau chi phí là `19,6`; đã hoàn `3` nên còn `16,6` triệu đồng.

Bảng tính phải trỏ E1 và kết quả duyệt, giao dịch hoàn 3 triệu cùng mã nghĩa vụ. Không được vừa trừ 3 triệu khỏi phí nguồn rồi lại trừ lần nữa ở cột đã trả. Trước khi lập lệnh mới, kiểm tra mã nghĩa vụ, khoản đã trả và lệnh đang chờ trên nền hiện hành; phản hồi lặp của khoản 3 triệu không làm tăng số đã trả thêm 3.

</details>

### Bài 3. Ba nguồn giao nhận không nói cùng một điều

Hợp đồng C phát hành 02/09, bộ đúng là P2. Log email ngày 03/09 chỉ chứng minh gửi một tệp P1 thiếu phụ lục. Chuyển phát ngày 04/09 ghi người nhận là một đồng nghiệp của bên mua; chưa có căn cứ về tư cách nhận. Ngày 07/09, bên mua xác nhận đã nhận đầy đủ P2, nhưng tranh chấp liệu P1 đã đủ cấu thành nhận hợp đồng theo quy định áp dụng hay chưa. Chưa có kết luận của bộ phận phụ trách. Khách hàng gửi yêu cầu hủy ngày 26/09, ý chí và tư cách đã xác thực. Không cung cấp hạn chốt đã được duyệt cho hai kịch bản.

**Đầu ra:** kết luận có thể và chưa thể đưa ra, các mục xác minh, cách giữ yêu cầu hiện tại và tác động của việc gửi lại P2 nguyên vẹn ngày 10/09.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

Có thể kết luận đã nhận yêu cầu hủy xác thực ngày 26/09. Chưa thể chốt trong/ngoài hạn vì căn cứ nhận và cách tính theo cấu hình áp dụng còn chưa được xác định. Không lấy 02/09 phát hành, 03/09 gửi email hoặc 10/09 gửi lại để tự quyết.

Cần xác minh thành phần P1/P2, chứng cứ giao nhận, quyền của đồng nghiệp, điều khoản và kết luận pháp chế/nghiệp vụ về bộ đủ làm căn cứ; sau đó tính hạn theo quy tắc đã duyệt. Mỗi nguồn giữ bản gốc và kết quả đánh giá riêng. Yêu cầu 26/09 phải giữ thời gian, ý chí, phạm vi và nhãn đang xác minh, không xóa hoặc yêu cầu khách hàng gửi lại mới được ghi nhận.

Lần gửi lại nguyên bộ P2 ngày 10/09 không tự mở cửa sổ mới. Nếu xuất hiện căn cứ làm thay đổi kết luận nhận, cần bản thay thế và đánh giá tác động có thẩm quyền chứ không sửa lịch sử im lặng.

</details>

### Bài 4. Người ký và người nhận hoàn không cùng vai trò

Hợp đồng D có Mai là bên mua, Hùng là người được bảo hiểm, Vy là người thụ hưởng. Nhân viên tư vấn Tuấn chuyển một tệp có yêu cầu hủy mang chữ ký của Mai; chưa kiểm tra xác thực. Hùng nhắn đề nghị hoàn tiền vào tài khoản Vy vì “Vy có tên hưởng bảo hiểm”. Tuấn chỉ có quyền chuyển hồ sơ, không có quyền quyết định thay Mai hoặc nhận hoàn. Theo quy tắc giả lập, quyết định đã xác minh sẽ hoàn cho Mai; dùng đích khác phải có căn cứ riêng được duyệt, hiện chưa có.

**Đầu ra:** bảng vai trò, bước có thể làm ngay, bước cần chặn/làm rõ và nội dung bàn giao không tiết lộ quá mức. Không tự kết luận chữ ký thật hoặc giả.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

Mai là chủ thể cần xác minh ý chí theo đề; Hùng là người được bảo hiểm, Vy là người thụ hưởng, Tuấn là người chuyển. Tiếp nhận lần chuyển, bảo toàn tệp và thời gian, mở mục xác minh người ký và phạm vi yêu cầu. Không tự hủy chỉ vì tệp có chữ ký hoặc tự loại yêu cầu vì do Tuấn chuyển.

Chặn việc chọn tài khoản Vy chỉ dựa vào vai trò thụ hưởng và lời nhắn Hùng. Cần căn cứ đích nhận theo quy trình đã nêu; chưa có thì giữ mục hoàn chưa xác minh, không tự nhập tài khoản khác.

Bàn giao gồm hợp đồng D, các vai trò, lần tiếp nhận, chứng cứ chữ ký đang chờ kiểm tra, yêu cầu về đích hoàn và người có quyền giải quyết. Không chuyển hồ sơ y khoa của Hùng cho Vy hoặc Tuấn chỉ để làm thủ tục tiền. Kết quả xác minh chưa có phải ghi chưa có, không viết “Mai đã xác nhận” hay “tài khoản Vy đã được duyệt”.

</details>

### Bài 5. Thiết kế bàn giao và kiểm soát hai nhân viên cùng lập lệnh

Hợp đồng E đã có kết luận hủy hợp lệ `DEC-E/2`, đúng bên mua và trong hạn; không có sự kiện hoặc yêu cầu quyền lợi đang mở theo ảnh chụp đã kiểm tra. Khoản phải hoàn được duyệt là 12 triệu; bảng phí và đích nhận `CALC-E/2`, `DEST-E/1` đã xác minh. Sổ `LEDGER-E/r8` ghi đã trả thành công 2 triệu, lệnh P1 đang xử lý 6 triệu, phần còn có thể lập lệnh mới là 4 triệu. Hai nhân viên A/B cùng đọc r8 và cùng muốn lập lệnh P2 cho toàn bộ 4 triệu. Quy tắc giả lập không cho hai lệnh mới dùng cùng phần khả dụng. A/B đều có quyền lập ở r8; chỉ người kiểm soát C có quyền duyệt/chuyển; chưa có biên nhận phía nhận cho P2.

Xét thêm **bốn biến thể độc lập**, không cộng dồn:

- X: trước khi P2 được ghi, phản hồi cuối P1 thành công 6 triệu, nền thành r9; không có thay đổi số khác.
- Y: trước khi P2 được ghi, nguồn thu có bản điều chỉnh đã được duyệt làm tổng nghĩa vụ hoàn giảm từ 12 xuống 11 triệu; r9 vẫn có đã trả 2 và P1 chờ 6.
- Z: P2 đã gửi nhưng mất phản hồi; chưa biết ngân hàng đã nhận hay thực hiện, B định tạo P3 cho 4 triệu.
- W: số liệu vẫn như r8 nhưng kết luận xác minh DEST-E/1 bị thu hồi trước khi C duyệt/chuyển; số tài khoản không đổi. Chưa có kết luận xác minh thay thế; DEC-E/2 và số nghĩa vụ 12 triệu không bị thay đổi bởi dữ kiện này.

**Đầu ra:** bảng số khả dụng cơ sở và từng biến thể; bản bàn giao điền từ dữ kiện, ghi rõ phần chưa có; năm GWT về cạnh tranh, sửa nguồn, biên nhận, thử lại và hiệu lực bằng chứng đích nhận. Tách số còn khả dụng về mặt tiền khỏi kết luận được phép chuyển chi. Không tự tạo kết quả trả tiền hoặc quyết định mới ngoài dữ kiện.

<details>
<summary>Gợi ý tự đối chiếu bài 5</summary>

| Nhánh độc lập | Đã trả | Đang chờ chi từ lệnh cũ | Phần tối đa có thể xét lệnh mới | Kết luận |
|---|---:|---:|---:|---|
| Cơ sở r8 | 2 | 6 | 4 | Chỉ một lần sử dụng phần 4; cần kiểm soát C và cổng ghi nền hiện hành |
| X, r9 sau P1 thành công | 8 | 0 | 4 | Số khả dụng vẫn 4 nhưng bộ căn cứ đã đổi, không giả vờ r8 còn hiện hành |
| Y, r9 nghĩa vụ còn 11 | 2 | 6 | 3 | Không ghi lệnh 4 từ kết quả cũ; phải tính/duyệt theo nghĩa vụ mới |
| Z, P2 chưa rõ kết quả | Chưa có dữ kiện trả thêm | P1 và trạng thái P2 cần được đối soát | Không được dùng 4 cũ để lập thêm P3 | Theo đúng ý định P2 để tra soát, chưa có bằng chứng thất bại cuối |
| W, xác minh đích bị thu hồi | 2 | 6 | Số học vẫn 4, chưa đủ căn cứ cho chuyển chi | Giữ nghĩa vụ 12 và lịch sử yêu cầu, dừng duyệt/chuyển theo DEST-E/1 cũ; không tự đổi người nhận hoặc ghi đã xác minh lại |

Bản bàn giao đề xuất: hợp đồng E, DEC-E/2, CALC-E/2, DEST-E/1, LEDGER-E/r8, nghĩa vụ 12, đã trả 2, P1 chờ 6, đề xuất P2 tối đa 4; A hoặc B lập, C còn phải duyệt/chuyển trên nền đúng tại lúc ghi. Dữ kiện chưa chứng minh P2 đã ghi, đã gửi hoặc đã được bên nhận tiếp nhận; phải để các trạng thái này chưa có, không tự đặt mã ACK giả.

- Given A và B cùng đọc phần khả dụng 4 tại r8; When một đề xuất được chốt thành lệnh dùng phần đó; Then đề xuất còn lại không được ghi thêm 4 từ r8, phải đọc trạng thái mới và đánh giá lại.
- Given nghĩa vụ điều chỉnh còn 11, đã trả 2 và chờ 6; When chốt P2; Then nền r9 chỉ cho xét 3, không dùng bảng duyệt cũ để trả 4.
- Given mới có đề xuất và C chưa chuyển, chưa có ACK; When xem tiến độ; Then không hiển thị đã gửi/đã tiếp nhận/đã trả; từng kết quả phải có bằng chứng riêng.
- Given P2 đã gửi nhưng kết quả chưa rõ; When muốn tạo P3; Then đối soát đúng ý định P2 trước, không sử dụng lại khả dụng cũ hoặc coi mất phản hồi là thất bại chắc chắn.
- Given kết luận xác minh DEST-E/1 bị thu hồi nhưng số học vẫn còn 4; When C duyệt/chuyển P2; Then chặn dùng kết luận cũ, mở xác minh đích có thẩm quyền và không tự hủy nghĩa vụ 12 hoặc đổi ngày yêu cầu; chỉ tiếp tục khi có căn cứ mới phù hợp.

Ở biến thể Y, dữ kiện đã nêu điều chỉnh có thẩm quyền; người học không tự đặt quy tắc giảm nghĩa vụ trong dự án thật. Nếu dữ kiện chỉ là một chứng từ đang tranh chấp thì phải mở đánh giá, chưa được thay 12 bằng 11.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao ngày phát hành và ngày gửi email chưa đủ để mặc định tính thời gian cân nhắc?
2. Một yêu cầu nhận trước hạn nhưng thiếu tài khoản hoàn có nhất thiết là yêu cầu quá hạn không?
3. Tại sao người thụ hưởng bảo hiểm không đương nhiên là người nhận hoàn phí?
4. Làm thế nào phân biệt gửi lại tài liệu với căn cứ nhận hợp đồng mới?
5. Cần bằng chứng gì trước khi trừ một khoản chi phí trong bảng hoàn?
6. Vì sao “đã hủy” và “đã hoàn tiền” không nên dùng chung một trạng thái?
7. Có sự kiện bảo hiểm được báo khi yêu cầu hủy đang xử lý thì hệ thống cần làm gì?
8. Một lệnh hoàn mất phản hồi cần được xử lý khác thế nào với lệnh chắc chắn chưa được ghi?

<details>
<summary>Gợi ý tự đối chiếu tám câu hỏi</summary>

1. Hai thời điểm đó chứng minh việc tạo/gửi, không tự chứng minh đúng người đã nhận đúng bộ theo căn cứ áp dụng. Cần sự kiện nhận, nội dung, chứng cứ và kết luận có thẩm quyền.
2. Không kết luận chỉ từ việc thiếu tài khoản. Phải tách điều kiện thực hiện yêu cầu đúng hạn khỏi điều kiện xác minh đích thanh toán; quy tắc áp dụng và nội dung ban đầu quyết định đánh giá.
3. Thụ hưởng quyền lợi bảo hiểm và hưởng khoản hoàn là hai tư cách khác nhau. Phải theo căn cứ khoản hoàn, đúng người được duyệt và đích đã kiểm tra.
4. So bộ tài liệu, phiên bản, lý do gửi, bằng chứng và kết luận nguồn. Tải lại cùng bản không tự đổi mốc; căn cứ cũ sai hoặc thiếu phải được xem xét, không bỏ qua.
5. Phạm vi điều khoản, loại chi phí, chứng từ đúng hợp đồng/người, số được kiểm chứng, trạng thái điều chỉnh và xác nhận chưa trừ trùng; thiếu căn cứ thì chưa cho vào khoản trừ được duyệt.
6. Kết quả về hợp đồng có căn cứ riêng, khoản hoàn còn cần nghĩa vụ, lệnh và kết quả cuối. Gộp sẽ làm người dùng tưởng tiền đã đến nơi hoặc hợp đồng chưa có kết quả chỉ vì tiền đang tra soát.
7. Giữ và liên kết hai luồng; tập hợp thời gian, phạm vi, phiên bản và quyết định cho người có quyền xử lý hậu quả. Không tự trả cả hai, không tự xóa hay từ chối yêu cầu quyền lợi bằng nhãn hỗ trợ.
8. Lệnh mất phản hồi có thể đã được nhận hoặc thực hiện; cần tra soát cùng ý định và chống lệnh mới trùng. Thất bại trước ghi đã xác nhận cho phép bước khắc phục có kiểm soát, nhưng vẫn phải kiểm tra quyền và nền hiện hành trước thử lại.

</details>

## 17. Checklist nghiệm thu đặc tả

- [ ] Đã phân loại đúng cơ chế cân nhắc, không dùng chung với rút hồ sơ hoặc chấm dứt trước hạn.
- [ ] Đã xác định phạm vi sản phẩm, loại hợp đồng, thời hạn và phiên bản điều khoản áp dụng.
- [ ] Bên mua, người được bảo hiểm, người thụ hưởng và người đại diện được liên kết riêng.
- [ ] Người có quyền thực hiện yêu cầu và quyền nhận khoản hoàn được kiểm tra độc lập.
- [ ] Căn cứ nhận hợp đồng gắn đúng người, bộ tài liệu, phiên bản và bằng chứng.
- [ ] Phát hành, gửi, nhận, thao tác, tiếp nhận và xử lý nội bộ có thời gian riêng.
- [ ] Phép tính hạn có quy tắc được phê duyệt, múi giờ, biên cuối và cách xử lý ngoại lệ.
- [ ] Chưa đủ căn cứ ngày nhận được hiển thị khác với kết luận quá hạn.
- [ ] Bổ sung chứng từ không tự sửa thời điểm thực hiện ý chí đã được xác định.
- [ ] Gửi lại/cấp lại/bổ sung/sửa bộ hợp đồng có quy tắc đánh giá ảnh hưởng riêng.
- [ ] Phạm vi hủy chính, bổ trợ, chứng nhận và hợp đồng khác không bị gộp tùy ý.
- [ ] Từng khoản phí và khoản trừ đều có nguồn, phiên bản, trạng thái và người xác nhận.
- [ ] Nghĩa vụ hoàn, khoản đã trả, khoản chờ và số còn được phép chi đối chiếu được.
- [ ] Lần truyền/tài liệu/ý định trùng được nhận diện, không nhân đôi hủy hoặc hoàn.
- [ ] Ghi, gửi, tiếp nhận và thanh toán cuối không bị suy ra từ nhau.
- [ ] Mất phản hồi, thất bại xác định, trả lại ngân hàng và thử lại có tuyến xử lý rõ.
- [ ] Có cổng kiểm tra lại nền, thẩm quyền và vấn đề liên quan trước hành động quyết định.
- [ ] Thông tin sự kiện/yêu cầu quyền lợi được giữ, phối hợp và xét theo đúng căn cứ hiệu lực.
- [ ] Phiên bản hợp đồng ngày sự kiện và sổ hạn mức dùng chung không bị trộn với hoàn phí.
- [ ] Thông báo cho khách hàng nêu đúng kết quả, số tiền, phần chờ và đầu mối xử lý.

## 18. Tài liệu tham khảo và giới hạn sử dụng

1. [Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026 — Luật Kinh doanh bảo hiểm, bản chính thức Chính phủ](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=20). Đối chiếu Điều 35 ở trang 20 và vị trí mục áp dụng; không suy từ ví dụ tính ngày của bài thành kết luận pháp lý cho một hồ sơ thật.
2. [Prudential — PRU-ĐẦU TƯ VỮNG TIẾN, hỏi đáp về thời hạn cân nhắc](https://www.prudential.com.vn/vi/san-pham-bao-hiem/dau-tu/san-pham-bao-hiem-lien-ket-don-vi-pru-dau-tu-vung-tien/). Dùng để nhận diện rằng căn cứ nhận, xác nhận và cấu phần hoàn được mô tả ở cấp sản phẩm. Không dùng hỏi đáp thay bộ điều khoản áp dụng hoặc sao chép sang mọi sản phẩm/kênh.
3. [Prudential — Phiếu yêu cầu điều chỉnh/hủy hợp đồng trong thời gian cân nhắc 21 ngày](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/bieu-mau/ps-dieu-chinh-huy-hd-trong-thoi-gian-can-nhac.pdf), được liên kết tại [trang tài liệu và biểu mẫu chính thức](https://www.prudential.com.vn/vi/cham-soc-khach-hang/tai-lieu-va-bieu-mau/). Dùng như ví dụ một loại biểu mẫu chuyên biệt; sự tồn tại của biểu mẫu không tự xác lập điều kiện pháp lý hay quyền từ chối một yêu cầu ngoài biểu mẫu.

Các nguồn được mở kiểm chứng ngày 17/12/2026. Hệ thống triển khai cần đối chiếu văn bản, điều khoản và quy tắc đang áp dụng tại thời điểm liên quan. Toàn bộ ma trận quyền, số tiền, hạn chốt cụ thể, luồng trạng thái và chứng cứ mang mã trong bài là thiết kế học tập giả lập, không phải hồ sơ khách hàng thực.
