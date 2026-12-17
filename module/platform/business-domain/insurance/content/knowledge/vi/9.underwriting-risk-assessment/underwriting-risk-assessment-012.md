# Bài tập phân tuyến hồ sơ có nhiều yếu tố vượt thẩm quyền

> Một hồ sơ có thể đồng thời vượt giới hạn số tiền, cần ý kiến y khoa và có yếu tố nghề nghiệp nằm ngoài quyền của người đang xử lý. Kết quả phân tuyến đúng phải giữ đủ các lý do, giao đúng người tổng hợp và các nhiệm vụ chuyên môn, chứ không chọn một lý do duy nhất rồi xem các điều kiện còn lại đã được giải quyết.

## Mục tiêu học tập

- Xác định đúng bên mua, người được bảo hiểm, người thụ hưởng và người có quyền xác nhận từng nhóm thông tin.
- Tính tổng mức thẩm định từ tập hợp hợp đồng, hồ sơ đang xử lý và yêu cầu hiện tại mà không cộng trùng.
- Đối chiếu đồng thời phạm vi sản phẩm, số tiền, phân loại chuyên môn và thời hạn của quyền được giao.
- Thiết kế một đầu mối tổng hợp với nhiều nhiệm vụ chuyên môn có thể chạy song song.
- Xử lý bằng chứng bổ sung, ý kiến đến muộn và thay đổi phiên bản trước lúc chốt phân tuyến.
- Viết bản bàn giao, bảng quyết định và tiêu chí nghiệm thu từ những dữ kiện tự chứa.
- Phân biệt kết quả phân tuyến, ý kiến chuyên môn, quyết định nhận bảo hiểm và giới hạn chi trả theo hợp đồng.

## 1. Phạm vi và cách sử dụng bộ bài tập

Bài học luyện phân tích nghiệp vụ **thẩm định trước phát hành** khi một hồ sơ có nhiều điều kiện vượt thẩm quyền cùng lúc. Người học đóng vai BA thiết kế yêu cầu cho bộ phận tiếp nhận và hệ thống phân tuyến. Bạn không đóng vai bác sĩ, không tự kết luận khả năng nhận bảo hiểm, không định phí và không tự phê duyệt ngoại lệ.

Toàn bộ khách hàng, sản phẩm, số tiền, nhóm rủi ro, mã quyền, thời điểm và tình huống trong bài đều **giả lập để học**. Các ngưỡng không phải quy định pháp luật, không phải chính sách của doanh nghiệp được dẫn nguồn và không phải gợi ý số tiền bảo hiểm nên mua. Trong triển khai thật, cần dùng bảng quyền, quy tắc sản phẩm, quy trình và tài liệu hiện hành đã được doanh nghiệp xác nhận.

Các nguồn chính thức cuối bài cho thấy thẩm định có thể liên quan nhiều nhóm thông tin và quyền quyết định được giao theo phạm vi cụ thể. Từ nền tảng đó, bài học đề xuất mô hình phân tuyến có phiên bản và bài tập kiểm soát. Đây là **thiết kế học tập**, không phải sao chép quy trình nội bộ của một công ty.

Cách làm bài:

1. Đọc dữ kiện và khoanh thông tin đã biết, còn thiếu, đang mâu thuẫn.
2. Xác định đúng chủ thể và tập tổng hợp trước khi so ngưỡng.
3. Ghi đủ từng điều kiện và kết quả đối chiếu, không chỉ tên tuyến cuối.
4. Tách nhiệm vụ chuyên môn khỏi quyền chốt quyết định tổng hợp.
5. Viết đầu ra bàn giao và điều kiện đi tiếp.
6. Chỉ sau đó mở phần gợi ý đối chiếu.

Các bài thực hành ở mục 11 là các ca **độc lập**. Không dùng kết quả hay trạng thái của bài trước để điền dữ kiện cho bài sau. Bộ tình huống xuyên suốt APP-912 ở các mục 3–7 được giải đầy đủ trước, để minh họa cách trình bày một lời giải có thể kiểm chứng.

## 2. Khung suy luận: vượt điều kiện nào, ai được xử lý?

### 2.1 Bốn lớp kết quả phải lưu riêng

| Lớp | Câu hỏi cần trả lời | Ví dụ đầu ra | Không được hiểu thành |
|---|---|---|---|
| Đối chiếu đầu vào | Đã xác định đúng người, sản phẩm, phiên bản và dữ liệu chưa? | Thiếu xác nhận cho tờ khai nghề nghiệp mới | Khách hàng có rủi ro xấu |
| Phân tuyến | Tuyến nào được nhận và điều phối hồ sơ? | Đầu mối U3, kèm nhiệm vụ M2/F2/O2 | Đã được chấp thuận bảo hiểm |
| Ý kiến chuyên môn | Một yếu tố cụ thể đã được người có thẩm quyền xem xét chưa? | Tài chính đã có ý kiến cho bộ số liệu S17 | Mọi yếu tố khác đều đạt |
| Quyết định tổng hợp | Người có quyền đã chốt kết quả nhận bảo hiểm nào, cho phiên bản nào? | Chưa có; đang chờ ý kiến y khoa | Quyền lợi đã có hiệu lực |

Tên tuyến chỉ là nhãn. Muốn biết người nhận có đủ quyền hay không phải đọc **phạm vi quyền còn hiệu lực**: sản phẩm nào, nhóm quyền lợi nào, tổng mức tối đa bao nhiêu, loại yếu tố nào, quyền đề xuất hay quyền phê duyệt và những điều kiện kèm theo.

### 2.2 Không có một thang duy nhất cho mọi chuyên môn

Giả sử một người được duyệt hồ sơ tổng mức lớn nhưng chỉ trong nhóm y khoa chuẩn. Người đó không tự có quyền kết luận một hồ sơ y khoa đặc biệt chỉ vì hạn mức số tiền của mình cao. Ngược lại, chuyên viên y khoa có thể có quyền cho ý kiến sâu về sức khỏe nhưng không có quyền phê duyệt năng lực tài chính hay tổng mức bảo vệ.

Phép kiểm tra thích hợp là đồng thời thỏa các điều kiện liên quan, không phải lấy chức danh cao nhất:

- Đúng sản phẩm và loại quyết định.
- Đúng nhóm người hoặc đối tượng và đơn vị tổng hợp.
- Nằm trong ngưỡng số tiền được giao.
- Nằm trong phạm vi yếu tố y khoa, nghề nghiệp và tài chính được giao.
- Có đủ ý kiến bắt buộc cho đúng bộ dữ kiện.
- Quyền chưa hết hạn, chưa bị thu hồi và không có ràng buộc cấm khác.

Nếu không có tuyến đủ quyền trong bảng được cung cấp, đầu ra đúng là **chờ xác định người có thẩm quyền**, kèm lý do. Không tự tạo “cấp cao hơn” không tồn tại trong dữ liệu.

### 2.3 Cần phân biệt thiếu dữ liệu với vượt quyền

| Hiện tượng | Đầu ra đúng trong mô hình học tập | Cách xử lý sai |
|---|---|---|
| Tổng mức đã tính được và lớn hơn quyền U2 | Ghi rõ vượt ngưỡng U2; xét tuyến U3 | Để trống tổng mức để tránh vượt ngưỡng |
| Chưa xác định hai hồ sơ có cùng ý định tham gia không | Mở nhiệm vụ phân giải trùng; tổng mức tạm có điều kiện | Mặc định xóa một hồ sơ hoặc cộng cả hai như đã xác minh |
| Có mã yêu cầu xem xét y khoa M2 | Tạo nhiệm vụ đúng chuyên môn | Tự kết luận bệnh hoặc kết quả nhận bảo hiểm |
| Thiếu tài liệu thu nhập mà F2 yêu cầu | Ghi thiếu bằng chứng; giữ trạng thái chưa hoàn tất F2 | Dùng thu nhập tự khai như đã kiểm chứng |
| Bảng quyền đã hết hiệu lực | Chặn quyết định dựa trên bảng đó và tìm bảng hợp lệ | Giữ quyền cũ vì hồ sơ được phân công từ trước |

Một hồ sơ có thể vừa vượt quyền U2, vừa chưa đủ tài liệu để U3 quyết định. Hai kết quả này không loại trừ nhau. Có thể xác định U3 là đầu mối tiếp theo trong khi các nhiệm vụ bổ sung vẫn đang mở.

## 3. Bộ dữ kiện xuyên suốt APP-912

### 3.1 Chủ thể và nội dung đã xác nhận

Ngày 01/04/2027, tổ chức bảo hiểm giả lập nhận hồ sơ **APP-912/v3** cho sản phẩm **SYN-LIFE-A**, nhóm tổng mức **LIFE-DEATH**. Bộ tài liệu đã được gắn mã **PACK-912/03**, danh mục thành phần **MAN-912/03** và revision nội dung **R5**. Mọi mốc trong ca này dùng cùng múi giờ nghiệp vụ UTC+07:00.

| Vai trò | Mã giả lập | Dữ kiện đã biết | Ý nghĩa khi giao nhiệm vụ |
|---|---|---|---|
| Bên mua, người dự kiến đóng phí | P-LAN | Đã xác nhận đơn và thông tin nguồn đóng phí thuộc phạm vi của mình | Nhận yêu cầu về nguồn phí theo quyền và kênh đã xác minh |
| Người được bảo hiểm | P-MINH | Đã xác nhận phần khai sức khỏe/nghề nghiệp cho v3 | Ý kiến y khoa và nghề nghiệp gắn với P-MINH |
| Người thụ hưởng được chỉ định | P-MAI | Tỷ lệ 100% trong bản chỉ định v3 | Không mặc nhiên là người trả lời tài chính hoặc được nhận hồ sơ sức khỏe |
| Người tiếp nhận | OP-12 | Chỉ được kiểm tra và phân tuyến, không có quyền nhận bảo hiểm | Có thể lập nhiệm vụ và biên bản thiếu sót |

Tình huống không yêu cầu xác định tính hợp lệ pháp lý của quan hệ giữa các bên. Giả định bộ phận được giao đã kiểm tra điều kiện chủ thể theo quy trình giả lập và không còn mục chặn nhận diện. Không được dùng giả định đó để thay kết luận về tài chính, sức khỏe hay quyền nhận thông tin.

### 3.2 Tập tổng mức tại ảnh chụp S17

Quy tắc tổng hợp giả lập **AGG-LD/4** quy định:

- Tổng theo đúng người được bảo hiểm và nhóm LIFE-DEATH của doanh nghiệp giả lập.
- Cộng số tiền của hợp đồng hiện hữu thuộc nhóm, các ý định tham gia độc lập đang được xử lý và yêu cầu hiện tại.
- Một ý định tham gia chỉ có một đóng góp hiện hành, dù nhận từ nhiều kênh.
- Không cộng quyền lợi chi trả thay thế của cùng đơn vị đã được cấu hình không cộng dồn.
- Không cộng hợp đồng đã hết trách nhiệm theo đúng trạng thái quy tắc, hoặc hợp đồng của người khác.
- Hợp đồng ngoài doanh nghiệp được lưu để phục vụ nhiệm vụ tài chính theo quy tắc riêng, nhưng không đưa vào con số nội bộ LIFE-DEATH của ca này.

Đơn vị tiền trong bảng là **tỷ đồng**.

| Bản ghi | Chủ thể | Nhóm/đặc điểm | Số tiền | Trạng thái tại S17 | Cách đóng góp |
|---|---|---|---:|---|---|
| POL-31 | P-MINH | LIFE-DEATH | 3,0 | Còn trách nhiệm, dữ liệu đã xác minh | Cộng 3,0 |
| APP-88 | P-MINH | LIFE-DEATH, ý định độc lập | 1,5 | Đang xử lý; chưa bị hủy | Cộng 1,5 |
| APP-912/v3 | P-MINH | LIFE-DEATH, hồ sơ hiện tại | 8,0 | Đã xác nhận yêu cầu v3 | Cộng 8,0 |
| WEB-912 | P-MINH | Cùng ý định với APP-912/v3 | 8,0 | Gửi lại qua web; bằng chứng đối chiếu đã chốt | Không cộng thêm |
| RID-912-DIS | P-MINH | Quyền lợi thay thế, không cộng dồn vào LIFE-DEATH theo AGG-LD/4 | 8,0 | Cùng gói hiện tại | Không cộng vào nhóm này |
| POL-OLD | P-MINH | LIFE-DEATH | 0,5 | Đã hết trách nhiệm trước S17; quy tắc loại khỏi tập | Không cộng |
| POL-LAN | P-LAN | LIFE-DEATH của bên mua | 1,0 | Còn trách nhiệm | Không cộng vào P-MINH |

**Tổng mức thẩm định LIFE-DEATH = 3,0 + 1,5 + 8,0 = 12,5 tỷ đồng.**

Con số 12,5 tỷ không phải phép cộng mọi quyền lợi của khách hàng. Nếu một nhóm quyền lợi khác cần thẩm định riêng, phải tạo tập tính và kết luận riêng theo quy tắc của nhóm đó; không coi việc loại RID-912-DIS khỏi phép cộng này là bỏ qua mọi yêu cầu đánh giá của quyền lợi đó.

Tại S17, nhiệm vụ kiểm tra quyền lợi thay thế của RID-912-DIS đã được bộ phận sản phẩm xác nhận là không phát sinh tuyến khác cho bài tập. Đây là dữ kiện của đề, không phải nguyên tắc áp dụng cho mọi sản phẩm.

### 3.3 Bằng chứng chuyên môn ban đầu

| Mảng | Dữ kiện đã xác định tại v3/R5 | Điều chưa được chứng minh |
|---|---|---|
| Y khoa | Phiếu sàng lọc nghiệp vụ MED-912/03 ghi M2: cần người có quyền M2 xem xét | Chưa có ý kiến chuyên môn M2; không có kết luận nhận bảo hiểm |
| Nghề nghiệp | Phiếu OCC-912/03 đã được xác nhận; quy tắc phân tuyến OCC/2 gắn nhóm O2 | Chưa có ý kiến của chuyên viên có quyền O2 |
| Tài chính | Tổng mức 12,5 tỷ; tài liệu cho thu nhập đã kiểm chứng 720 triệu đồng/năm; nguồn đóng phí được khai bổ sung nhưng chưa đủ chứng từ | Chưa hoàn tất bộ bằng chứng F2; không tự công nhận khoản thu nhập bổ sung |
| Phí đề xuất | 96 triệu đồng/năm cho gói đang xin | Không có chứng cứ đã thu đủ phí hoặc gói đã phát hành |

Tỷ lệ phí đề xuất trên phần thu nhập đã kiểm chứng là **96/720 × 100% ≈ 13,33%**. Trong ca này, phép tính đó chỉ hỗ trợ mô tả dữ kiện. Nó không thay thế điều kiện F2, không chứng minh khả năng tài chính đã đạt và không cho phép tự nhận bảo hiểm.

## 4. Ma trận quyền và quy tắc phân tuyến của ca APP-912

Bảng quyền giả lập **AUTH-LIFE/7** còn hiệu lực cho SYN-LIFE-A tại thời điểm lập bản phân tuyến. Các ngưỡng trong bảng dùng tổng LIFE-DEATH đã tính đúng quy tắc, không dùng riêng số tiền hợp đồng mới.

| Vai trò/tuyến | Phạm vi số tiền tối đa | Phạm vi yếu tố | Có thể làm gì? | Không được làm gì? |
|---|---:|---|---|---|
| AUTO | 2 tỷ | Chỉ M1, O1, F1 và mọi điều kiện đầu vào đạt | Chạy luồng tự động đã được giao quyền | Xử lý M2/O2/F2 hoặc đầu vào chưa đủ |
| U1 | 5 tỷ | Chỉ M1, O1, F1 | Tổng hợp và quyết định trong phạm vi được giao | Duyệt ngoại lệ M2/O2/F2 |
| U2 | 10 tỷ | Chỉ M1, O1, F1 | Tổng hợp và quyết định trong phạm vi được giao | Lấy hạn mức 10 tỷ áp riêng phần mới để bỏ qua tổng mức |
| U3 | 15 tỷ | Được tổng hợp M2, O2, F2 sau khi đủ các ý kiến bắt buộc | Nhận điều phối; chỉ quyết định khi điều kiện chuyên môn và quyền còn hợp lệ | Tự thay bác sĩ/chuyên viên hoặc bỏ qua ý kiến bắt buộc |
| MED-S | Không cấp quyền quyết định tổng mức | Cho ý kiến M2 với đúng người/bộ bằng chứng | Hoàn tất nhiệm vụ y khoa theo quyền chuyên môn | Phê duyệt tài chính, phát hành hoặc xác định hiệu lực hợp đồng |
| OCC-S | Không cấp quyền quyết định tổng mức | Cho ý kiến O2 theo OCC/2 | Hoàn tất nhiệm vụ nghề nghiệp | Quyết định nhận bảo hiểm toàn gói |
| FIN-S | Không cấp quyền quyết định tổng mức | Cho ý kiến F2 sau kiểm tra chứng từ đúng quy tắc | Hoàn tất nhiệm vụ tài chính | Tự bỏ điều kiện y khoa hoặc tạo thu nhập chưa kiểm chứng |

Các mã M1/M2, O1/O2 và F1/F2 là nhãn nghiệp vụ giả lập. M2 không mang nghĩa chẩn đoán bệnh; O2 không tự mang nghĩa từ chối hay loại trừ; F2 không tự chứng minh khách hàng không có khả năng đóng phí.

Quy tắc kết hợp:

1. Hồ sơ từ trên 10 đến 15 tỷ phải do U3 điều phối, không phụ thuộc riêng ba mảng còn lại có chuẩn hay không.
2. Bất kỳ M2, O2 hoặc F2 nào đều không nằm trong phạm vi U1/U2, kể cả khi tổng mức không quá 10 tỷ.
3. Trong ca này, tổng mức trên 10 tỷ làm phát sinh nhiệm vụ F2; thiếu chứng từ F2 không làm tổng mức “chưa có”.
4. Một hồ sơ có nhiều yếu tố được giao **một đầu mối U3**, đồng thời tạo đầy đủ nhiệm vụ MED-S, OCC-S và FIN-S.
5. Nhiệm vụ có thể chạy song song nếu đầu vào và quyền truy cập cho nhiệm vụ đó đã đủ. Phần thiếu bằng chứng của F2 không tự chặn mọi công việc y khoa/nghề nghiệp.
6. Các ý kiến phải nói rõ người, sản phẩm, bộ bằng chứng, phiên bản và phạm vi được xem xét. Ý kiến cho v2 không mặc nhiên đóng nhiệm vụ v3.
7. U3 chỉ được chốt nhận bảo hiểm khi mọi mảng bắt buộc có kết quả hợp lệ, không mâu thuẫn chưa xử lý, tổng mức được tính lại và quyền vẫn còn hiệu lực.
8. Trên 15 tỷ hoặc không có tuyến đủ quyền: chuyển hàng đợi xác định thẩm quyền **AUTH-EXCEPTION**, chưa chốt nhận bảo hiểm. Bảng này không cấp quyền cho một “U4” giả định.

## 5. Ví dụ hoàn chỉnh: từ nhiều lý do đến một bản bàn giao

### 5.1 Bảng đối chiếu, không bỏ sót yếu tố

| Điều kiện | Kết quả đối chiếu từ dữ kiện | Hệ quả phân tuyến |
|---|---|---|
| Sản phẩm/nhóm | SYN-LIFE-A, LIFE-DEATH | Dùng AUTH-LIFE/7 và AGG-LD/4 |
| Chủ thể tổng hợp | P-MINH, không phải P-LAN | Không cộng POL-LAN |
| Tổng mức | 12,5 tỷ | Vượt AUTO/U1/U2 về số tiền; nằm trong trần U3 |
| Y khoa | M2, chưa có ý kiến | Tạo T-MED-912/03 cho MED-S |
| Nghề nghiệp | O2, chưa có ý kiến | Tạo T-OCC-912/03 cho OCC-S |
| Tài chính | F2 và thiếu chứng từ | Tạo T-FIN-912/03 cho FIN-S, gắn yêu cầu bổ sung R-FIN-912/01 |
| Bản gửi lại | WEB-912 là cùng ý định | Gắn vào lịch sử tiếp nhận, không thêm 8 tỷ/nhiệm vụ trùng |
| Người quyết định cuối | U3 khi đủ điều kiện | Hiện tại chỉ phân tuyến, chưa quyết định nhận bảo hiểm |

**Kết luận hiện tại:** đầu mối điều phối U3; ba nhiệm vụ chuyên môn còn mở; F2 đang chờ bổ sung. Không có căn cứ để đi AUTO, không đủ quyền ở U2 và chưa có căn cứ để công bố “đã duyệt” ở U3.

### 5.2 Ba quyết định thiết kế và lý do

**Quyết định 1: lưu tập lý do, không lưu một mã duy nhất.** Bản phân tuyến có các lý do AMOUNT_GT_U2, MED_M2, OCC_O2 và FIN_F2. Nếu chỉ giữ lý do số tiền, khi khách hàng xin giảm số tiền hệ thống có thể bỏ mất yêu cầu y khoa/nghề nghiệp vẫn còn. Tập lý do cho phép đánh giá lại từng chiều sau mỗi thay đổi.

**Quyết định 2: một đầu mối tổng hợp, nhiều nhiệm vụ có phạm vi riêng.** U3 chịu trách nhiệm theo dõi toàn bộ các phần cần có, không có nghĩa được xem hoặc sửa mọi tài liệu ngoài quyền. MED-S nhận đúng gói sức khỏe cần thiết; FIN-S nhận đúng chứng từ tài chính liên quan; OCC-S nhận tờ khai và bằng chứng nghề nghiệp. Tiến độ của từng nhiệm vụ độc lập nhưng đều liên kết APP-912/v3/R5.

**Quyết định 3: chốt bàn giao theo bộ ảnh chụp và bằng chứng tiếp nhận.** Việc tính ra U3 và lưu dự thảo không chứng minh bên U3 đã nhận trách nhiệm. Hệ thống phải giữ trạng thái lập/gửi/tiếp nhận riêng và kiểm tra lại phiên bản, tổng mức, bảng quyền trước khi chốt kết quả phân tuyến.

### 5.3 Bản bàn giao đã điền

Trong kịch bản học tập, lúc 09:15 ngày 01/04/2027, người tiếp nhận OP-12 lập bản phân tuyến. Đến 09:17, hàng đợi U3 ghi nhận tiếp nhận qua bản ghi RCPT-912/01; các nhiệm vụ chuyên môn đã được tạo nhưng chưa có ý kiến kết luận. Đây là **dữ kiện bổ sung của ví dụ được giải**, không phải yêu cầu người học suy đoán biên nhận từ trạng thái đã gửi.

| Thành phần bản bàn giao HANDOFF-912/01 | Giá trị đã xác định |
|---|---|
| Hồ sơ và gói được bàn giao | APP-912/v3/R5; PACK-912/03; MAN-912/03 |
| Chủ thể và phạm vi | P-MINH; SYN-LIFE-A; LIFE-DEATH |
| Bộ quy tắc | AGG-LD/4, AUTH-LIFE/7, OCC/2 |
| Ảnh chụp nguồn | S17; POL-31, APP-88, APP-912/v3; các bản bị loại và lý do lưu kèm |
| Tổng mức | 12,5 tỷ đồng; phân rã 3,0 + 1,5 + 8,0 |
| Kết quả phân tuyến | U3 là đầu mối điều phối |
| Toàn bộ lý do | AMOUNT_GT_U2; MED_M2; OCC_O2; FIN_F2 |
| Nhiệm vụ y khoa | T-MED-912/03 → MED-S; chưa có ý kiến |
| Nhiệm vụ nghề nghiệp | T-OCC-912/03 → OCC-S; chưa có ý kiến |
| Nhiệm vụ tài chính | T-FIN-912/03 → FIN-S; chờ chứng từ R-FIN-912/01 |
| Người nhận bổ sung | P-LAN cho nguồn đóng phí thuộc mình, qua kênh đã xác minh; không gửi toàn bộ hồ sơ y khoa kèm yêu cầu này |
| Kết quả chống trùng | WEB-912 nối về cùng ý định; không tạo đóng góp hoặc nhiệm vụ mới |
| Kiểm tra ngay trước chốt | Vẫn v3/R5, S17 và AUTH-LIFE/7; không có thay đổi đã được ghi nhận trong khoảng lập–chốt |
| Lập/gửi/nhận | Lập 09:15; gửi 09:16; U3 tiếp nhận 09:17 qua RCPT-912/01 |
| Trách nhiệm hiện tại | U3 đã nhận điều phối qua RCPT-912/01; các nhiệm vụ MED-S/OCC-S/FIN-S đã tạo, chưa có biên nhận riêng được nêu trong dữ kiện |
| Điểm còn mở | Ba ý kiến bắt buộc, trong đó F2 cần bổ sung; chưa có quyết định nhận bảo hiểm |
| Điều kiện đi tiếp | Ý kiến hợp lệ, dữ kiện không còn mâu thuẫn, tổng mức/quyền được kiểm tra lại; sau đó U3 mới xem xét quyết định |

Bản bàn giao hoàn chỉnh không phải bản điền mọi ô bằng “đạt”. Nó hoàn chỉnh vì ghi đúng **đã có gì, chưa có gì, ai nhận việc và điều kiện nào còn chặn**.

RCPT-912/01 chỉ chứng minh U3 đã nhận trách nhiệm điều phối, không chứng minh ba chuyên môn đều đã nhận nhiệm vụ hoặc cho ý kiến. Trong kết quả hiện tại, U3 phải theo dõi việc chuyển từng nhiệm vụ đến đúng người có quyền; mỗi nhiệm vụ giữ trạng thái tạo/gửi/tiếp nhận và bằng chứng riêng nếu quy trình yêu cầu. Nếu một nhiệm vụ gửi lỗi, giữ nguyên biên nhận U3 đã có, ghi rõ phần chuyên môn chưa chuyển xong và thử lại đúng nhiệm vụ đó; không báo toàn hồ sơ “chưa từng bàn giao”, cũng không báo “mọi nơi đã nhận”.

### 5.4 Các nhánh ngoại lệ phải dự kiến

- **Giảm số tiền hiện tại từ 8 xuống 5,5 tỷ:** tổng mức mới là 3 + 1,5 + 5,5 = 10 tỷ. Tuyến U2 vừa đủ về số tiền nhưng vẫn không có quyền M2/O2/F2 còn áp dụng. Cần đánh giá lại quy tắc F2; không tự xóa các nhiệm vụ hoặc coi việc giảm tiền là thay ý kiến chuyên môn. Nếu M2/O2 vẫn còn, đầu mối vẫn U3.
- **Tài liệu bổ sung về tài chính chỉ làm rõ nguồn phí:** xem tác động đối với F2 và phạm vi xác nhận, không tự xem tài liệu đó là ý kiến M2 hoặc O2.
- **Bản sửa nghề nghiệp v4 đến trước lúc chốt:** không chốt phân tuyến cho v4 bằng kết quả v3. Giữ lịch sử HANDOFF-912/01 nếu đã được lập, đánh giá lại lý do/tuyến/nhiệm vụ và tạo bản bàn giao đúng phiên bản.
- **Hết thời hạn quyền của người đang được gán:** người đó có thể còn tên trong lịch sử phân công nhưng không được chốt ngoài phạm vi hiện tại. Chuyển nhiệm vụ chờ phân công hợp lệ; không tự phát sinh quyền kế thừa.
- **Gửi bàn giao thất bại hoặc mất phản hồi:** giữ đúng trạng thái chưa chứng minh bên nhận đã nhận. Thử lại theo cùng định danh nghiệp vụ khi nội dung không đổi; đối chiếu biên nhận trước khi tạo lần mới. Không tạo hai bộ nhiệm vụ hoặc công bố thành công một phần như đã xong toàn bộ.

## 6. Luồng phân tuyến và các điểm chặn

```mermaid
flowchart TD
    A["Nhận hồ sơ và nhận diện ý định"] --> B["Khóa người, sản phẩm, phiên bản"]
    B --> C["Phân giải bản gửi trùng"]
    C --> D["Lấy tập tổng mức có ảnh chụp"]
    D --> E["Đối chiếu từng chiều thẩm quyền"]
    E --> F{"Có đầu mối đủ phạm vi?"}
    F -- "Không" --> G["Chờ xác định thẩm quyền, chưa quyết định"]
    F -- "Có" --> H["Giao đầu mối và các nhiệm vụ chuyên môn"]
    H --> I["Theo dõi bổ sung và ý kiến theo phiên bản"]
    I --> J{"Đủ điều kiện chốt phân tuyến?"}
    J -- "Chưa hoặc dữ liệu đổi" --> B
    J -- "Đủ" --> K["Ghi bàn giao, gửi và xác minh tiếp nhận"]
    K --> L["Theo dõi điểm còn mở trước quyết định tổng hợp"]
```

Trong sơ đồ, “chốt phân tuyến” là xác nhận **tuyến và trách nhiệm**, không phải xác nhận nhận bảo hiểm. Hệ thống có thể bàn giao việc cho U3 khi chuyên môn còn mở; người quyết định tổng hợp chỉ được chốt kết quả nhận bảo hiểm ở bước riêng, sau khi các điều kiện của bảng quyền được đáp ứng.

Không nên để mọi thiếu sót quay về đầu rồi xóa dữ liệu cũ. Mũi tên quay lại biểu thị đánh giá tác động và tạo kết quả hiện hành mới; các bản trước vẫn giữ để truy vết. Một tài liệu bổ sung không đổi yêu cầu bảo hiểm có thể chỉ tạo revision bằng chứng, nhưng cách phân biệt revision với phiên bản nội dung phải được quy tắc nghiệp vụ nêu rõ.

## 7. Bổ sung, trùng và cập nhật đồng thời

### 7.1 Tiếp nhận tài liệu không đồng nghĩa hoàn thành nhiệm vụ

Với R-FIN-912/01, nên lưu ít nhất:

- Người được yêu cầu, mục đích và phạm vi cần cung cấp.
- Mã hồ sơ, phiên bản, mã mục thiếu và nhiệm vụ sẽ sử dụng.
- Tài liệu đã nhận, nguồn, thời điểm nhận, revision và kết quả kiểm tra phù hợp.
- Trạng thái đã nhận/đang xác minh/cần làm rõ/đủ dùng cho đánh giá.
- Người có quyền cho ý kiến F2 và phạm vi kết luận của họ.

Không đổi nhiệm vụ tài chính sang “đã có ý kiến” chỉ vì tệp đã tải lên thành công. Tệp sai người, sai kỳ hoặc thiếu trang vẫn có thể đã nhận về mặt kỹ thuật nhưng chưa đủ dùng cho nghiệp vụ.

### 7.2 Bốn loại trùng cần phân biệt

| Loại | Ví dụ | Xử lý trong bài |
|---|---|---|
| Trùng lần gửi | WEB-912 gửi lại đúng yêu cầu v3 | Ghi nhận lần tiếp nhận, nối về cùng ý định |
| Trùng tài liệu | Cùng chứng từ gửi qua hai kênh | Giữ nguồn nhận; tránh hai mục bằng chứng giả như độc lập |
| Cùng người, khác ý định | APP-88 và APP-912 | Giữ hai ý định; cộng theo AGG-LD/4 |
| Cùng hồ sơ nhưng nội dung mới | APP-912/v4 sửa nghề nghiệp | Tạo phiên bản cần xác nhận/đánh giá tác động; không bỏ như gửi trùng |

Mã người trùng không đủ chứng minh ý định trùng. Một người có nhiều yêu cầu tham gia có thể là tình huống hợp lệ. Việc phân giải cần dựa trên dữ kiện và thẩm quyền, không dựa vào phỏng đoán rằng khách hàng “chắc bấm hai lần”.

### 7.3 Ảnh chụp thay đổi phải làm kết quả được xét lại

Giả sử sau S17, APP-88 được sửa từ 1,5 lên 2 tỷ theo một ý định vẫn độc lập, tạo ảnh chụp **S18**. Tổng mới đối với APP-912/v3 là **3 + 2 + 8 = 13 tỷ**. Trần U3 vẫn đủ về số tiền, nhưng không được nói kết quả dựa trên S17 đã bao phủ S18.

Phải làm rõ:

1. Kết quả phân tuyến và ý kiến chuyên môn nào phụ thuộc tổng mức.
2. Có cần cập nhật yêu cầu F2 hoặc trình lại người được giao quyền không.
3. Bản bàn giao mới có thay thế bản nào, khác điều gì.
4. Việc sửa xảy ra trước hay sau khi gửi/nhận trách nhiệm.
5. Điều kiện nào phải kiểm tra lại ngay trước quyết định cuối và trước phát hành.

Không cần thiết kế mọi thay đổi đều xóa tất cả ý kiến. Một ý kiến có thể được dùng lại khi người có thẩm quyền xác nhận phạm vi vẫn áp dụng và lưu được căn cứ đánh giá tác động. Điều không được làm là tự kéo trạng thái “đã xong” sang bộ dữ kiện mới chỉ vì mã hồ sơ không đổi.

### 7.4 Không cộng một hồ sơ hai lần khi chuyển trạng thái

Khi một hồ sơ từ đang xử lý chuyển thành hợp đồng hiện hữu, đóng góp phải được chuyển theo quy tắc thay thế nguồn, không cùng lúc cộng cả hồ sơ đang xử lý và hợp đồng mới cho một ý định. Tại thời điểm chốt, tập tổng hợp phải cho thấy phần nào đang được thay thế và ảnh chụp nào đã được dùng.

Tương tự, việc thử lại thao tác bàn giao không được làm tăng tổng mức. Tổng mức dựa trên đơn vị nghiệp vụ đã xác minh, không dựa trên số lần gọi hoặc số thông điệp thành công.

## 8. Điểm nối sang hợp đồng và giải quyết quyền lợi

### 8.1 Không biến quyền thẩm định thành giới hạn chi trả

Trần U3 là 15 tỷ trong bảng quyền giả lập. Nó không tự trở thành số tiền bảo hiểm đã phát hành, không phải giới hạn cho mọi quyền lợi và không phải khoản chắc chắn được trả khi có sự kiện. Các quyết định sau thẩm định còn cần được phản ánh đúng vào phương án, sự chấp thuận, hợp đồng và điều kiện hiệu lực theo quy trình áp dụng.

Khi giải quyết quyền lợi về sau, phải xác định **phiên bản hợp đồng có hiệu lực tại ngày xảy ra sự kiện**, cùng quyền lợi, mức khấu trừ, giới hạn và phần hạn mức còn lại. Một ảnh chụp thẩm định giúp truy vết quyết định ban đầu nhưng không thay thế hợp đồng tại mốc sự kiện.

### 8.2 Tình huống hạn mức chung độc lập

Ca bồi hoàn giả lập sau **không cộng dồn với APP-912**:

- Hợp đồng P-COST/v2 đã được xác định là phiên bản có hiệu lực tại ngày sự kiện của hai yêu cầu thuộc cùng kỳ năm Y1.
- Quyền lợi C có hạn mức chung năm 100 triệu đồng cho P-A; đã trả 20 triệu; chưa có khoản giữ nào khác.
- CL-A yêu cầu 60 triệu và CL-B yêu cầu 40 triệu. Chúng là hai yêu cầu độc lập, không phải bản gửi lại. Giả định sau kiểm tra phạm vi và khấu trừ, các khoản đủ điều kiện trước kiểm soát hạn mức tương ứng là 60 và 40 triệu.
- Quy trình giả lập yêu cầu kiểm soát phần đã trả cộng phần đã giữ cho các yêu cầu độc lập trước khi chốt khoản giữ mới.

Phần còn khả dụng ban đầu là **100 − 20 = 80 triệu**. Nếu giữ CL-A 60 triệu trước thì còn 20 triệu để xem xét CL-B theo quy trình phân bổ, không thể đồng thời giữ đủ 40 triệu như thể chưa có CL-A. Một bản gửi lại CL-A không được tạo khoản giữ 60 triệu thứ hai.

Bài học liên quan tới phân tuyến: nhiệm vụ xử lý vượt hạn mức và quyền quyết định khoản chi cũng phải theo đúng phạm vi quyền của sản phẩm. Tuy nhiên, không dùng ngưỡng tổng mức LIFE-DEATH hay tuyến U3 của hồ sơ tham gia để giải quyết ca bồi hoàn này. Hai miền quyết định có dữ liệu, đơn vị và thẩm quyền khác nhau.

## 9. Quy tắc và tiêu chí nghiệm thu mẫu

Những tiêu chí dưới đây là cho hệ thống học tập có bộ quy tắc đã cho, không phải yêu cầu phổ quát cho mọi doanh nghiệp.

| Mã | Given — dữ kiện | When — thao tác | Then — kết quả có thể kiểm chứng |
|---|---|---|---|
| AC01 | APP-912/v3/R5, S17 và bộ quy tắc hợp lệ | Tính tổng LIFE-DEATH | Kết quả 12,5 tỷ; lưu ba đóng góp và lý do loại các dòng còn lại |
| AC02 | Tổng 12,5 tỷ và M2/O2/F2 | Chạy phân tuyến | Chọn U3 điều phối; giữ cả bốn lý do, không chọn một lý do thay tất cả |
| AC03 | M2 và O2 chưa có ý kiến, F2 thiếu chứng từ | Lập kế hoạch nhiệm vụ | Có ba nhiệm vụ riêng; F2 chờ bổ sung; không gán tất cả là hoàn tất |
| AC04 | WEB-912 đã được xác minh cùng ý định với v3 | Nhận lại WEB-912 | Thêm dấu vết tiếp nhận nhưng không tăng tổng mức hoặc tạo nhiệm vụ trùng |
| AC05 | Ý kiến nghề nghiệp gắn v2, v3 đổi nội dung nghề | Nhận ý kiến cũ đến muộn | Lưu lịch sử v2; nhiệm vụ v3 không tự đóng; yêu cầu đánh giá tác động |
| AC06 | Đang lập bàn giao từ S17, nguồn đổi thành S18 trước chốt | Chốt bàn giao | Không công bố kết quả S17 như kết quả S18; tính/đánh giá lại phần bị tác động |
| AC07 | Có tên U3 trong phân công nhưng quyền cá nhân đã bị thu hồi | Thực hiện quyết định tổng hợp | Chặn quyết định đó, ghi lý do và chuyển phân công hợp lệ theo quy trình |
| AC08 | Bàn giao đã gửi nhưng chưa có xác nhận bên nhận | Xem tiến độ | Hiển thị chưa chứng minh tiếp nhận, không hiển thị đã nhận trách nhiệm |
| AC09 | Lần gửi bị mất phản hồi, nội dung bàn giao không đổi | Thử lại | Đối chiếu định danh/biên nhận; không tạo bộ nhiệm vụ hay đóng góp thứ hai |
| AC10 | Tất cả nhiệm vụ chuyên môn có ý kiến nhưng một ý kiến áp sai phiên bản | Xem điều kiện quyết định cuối | Hồ sơ chưa đủ điều kiện chốt; nêu chính xác phần cần xử lý, không chỉ báo lỗi chung |
| AC11 | Có RCPT-912/01 của U3 nhưng chưa có bằng chứng tiếp nhận riêng của MED-S/OCC-S/FIN-S | Xem tiến độ bàn giao từng phần | U3 đã nhận điều phối; ba nhiệm vụ chưa được đánh dấu “chuyên môn đã tiếp nhận” chỉ từ biên nhận U3; lưu riêng phần cần theo dõi |

Một tiêu chí kiểm thử tốt cần chỉ ra dữ kiện thay đổi và bằng chứng mong đợi. “Hệ thống chuyển đúng cấp” chưa đủ, vì không cho biết tổng nào đã dùng, quyền nào đã xét hoặc ai còn phải làm gì.

## 10. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách sửa |
|---|---|---|
| So riêng 8 tỷ của yêu cầu mới với trần U2 | Bỏ qua tổng 12,5 tỷ | Tính đúng tập tổng hợp rồi mới so quyền |
| Cộng thu nhập bên mua thành số tiền bảo hiểm của người được bảo hiểm | Nhầm đơn vị và nhầm người | Gắn số liệu với chủ thể và mục đích sử dụng |
| Cộng WEB-912 như ý định mới | Thổi tổng mức, phát sinh chuyển tuyến sai | Phân giải trùng có bằng chứng trước khi chốt |
| Loại APP-88 vì cùng P-MINH | Thiếu tổng mức của ý định độc lập | Tách cùng người khỏi cùng ý định |
| Chỉ giữ mã “vượt 10 tỷ” | Giảm tiền có thể làm mất M2/O2 | Lưu tập lý do và điều kiện áp dụng |
| Coi U3 được quyền tự giải quyết mọi chuyên môn | Quyết định thiếu ý kiến bắt buộc | Tách quyền tổng hợp khỏi quyền cho ý kiến |
| Chờ đủ F2 rồi mới bắt đầu mọi phần | Kéo dài xử lý dù M2/O2 đã có đầu vào | Chạy song song phần độc lập, lưu điểm chặn riêng |
| Gửi toàn bộ hồ sơ y khoa cho bên mua để bổ sung thu nhập | Lộ thông tin ngoài phạm vi cần thiết | Tạo yêu cầu và gói thông tin theo mục đích/quyền |
| Tải tệp thành công là đóng nhiệm vụ | Hồ sơ đủ hình thức nhưng thiếu đánh giá | Tách nhận, xác minh và cho ý kiến |
| Tự đóng v3 bằng ý kiến v2 | Kết luận không gắn đúng nội dung | Lưu phiên bản và đánh giá tác động trước dùng lại |
| Có tên trong hàng đợi thì được quyền chốt mãi | Bỏ qua quyền hết hạn/thu hồi | Kiểm tra quyền tại hành động quyết định |
| Gửi xong là ghi bên nhận đã nhận | Mất trách nhiệm trong khoảng chuyển giao | Lưu trạng thái và bằng chứng tiếp nhận riêng |
| Dùng trần thẩm định làm hạn mức chi trả | Chi sai quyền lợi khi phát sinh sự kiện | Dùng đúng hợp đồng hiệu lực, quyền lợi và sổ hạn mức tại ca quyền lợi |

## 11. Bài thực hành

### Bài 1 — Lập bảng phân tuyến nhiều chiều

**Dữ kiện riêng của bài:** Người được bảo hiểm P-B1 xin 8 tỷ thuộc nhóm LIFE-DEATH. Người này có hợp đồng còn trách nhiệm 3 tỷ và một ý định độc lập đang xử lý 1,5 tỷ, cùng thuộc tập tổng hợp nội bộ. Một lần gửi web lặp đúng yêu cầu 8 tỷ đã được xác minh là cùng ý định nên không đóng góp thêm. Bên mua là P-PAY, không phải P-B1; người thụ hưởng P-BEN không có quyền cung cấp thay thông tin sức khỏe của P-B1.

Quy tắc AUTH-B1/1: U2 được tối đa 10 tỷ và chỉ M1/O1/F1; U3 được tối đa 15 tỷ, nhận điều phối M2/O2/F2 nhưng phải có ý kiến riêng của MED-S/OCC-S/FIN-S trước quyết định tổng hợp. Dữ kiện hiện tại là M2, O2 và F2; cả ba chưa có ý kiến; F2 còn thiếu chứng từ nguồn phí của P-PAY. Quyền U3 và các chuyên môn còn hiệu lực. Không còn điểm chặn nhận diện.

**Đầu ra:** Tính tổng; lập bảng bốn lý do; chọn đầu mối, nhiệm vụ và trạng thái từng phần; ghi ai được yêu cầu bổ sung và điều gì chưa được phép kết luận.

### Bài 2 — Đúng bằng ngưỡng nhưng vẫn ngoài phạm vi

**Dữ kiện riêng của bài:** Hồ sơ APP-B2/v1 cho P-B2 có 3 tỷ hiện hữu, 1,5 tỷ ý định độc lập đang xử lý và 5,5 tỷ xin mới, tất cả cùng nhóm và không trùng. Mã phân loại đã xác định là M2, O2; tài chính F1 đã đủ theo quy tắc giả lập. AUTH-B2/1 cho U2 tối đa **10 tỷ, bao gồm đúng 10 tỷ**, chỉ M1/O1/F1. U3 tối đa 15 tỷ, được tổng hợp M2/O2 nếu có ý kiến MED-S/OCC-S; hai ý kiến này chưa có. Không còn điều kiện bổ sung khác và quyền đều hợp lệ.

Một người đề xuất: “Tổng bằng 10 nên đưa U2, chỉ cần ghi chú M2/O2 để tham khảo”.

**Đầu ra:** Chấp nhận hay bác bỏ đề xuất, giải thích riêng chiều số tiền và chiều chuyên môn; lập hai nhiệm vụ bắt buộc và viết hai tiêu chí Given–When–Then để tránh xử lý sai điểm biên.

### Bài 3 — Cùng người không có nghĩa cùng ý định

**Dữ kiện riêng của bài:** Ảnh chụp S-B3 có hợp đồng còn trách nhiệm 2 tỷ của P-B3; APP-A xin 6 tỷ; APP-A-WEB cũng 6 tỷ đã được xác minh là bản gửi lại APP-A; APP-B xin 1 tỷ và đã được người có quyền xác nhận là ý định độc lập của cùng P-B3. Không có quyền lợi thay thế hoặc bản ghi khác. Quy tắc cộng hợp đồng hiện hữu, các ý định độc lập đang xử lý và hồ sơ hiện tại, mỗi ý định một lần.

APP-A ở M1/O1/F1, chứng từ đầy đủ. AUTH-B3/1 cho U2 tối đa 10 tỷ trong M1/O1/F1 và U3 tối đa 15 tỷ; quyền còn hợp lệ. Chưa có quyết định nhận bảo hiểm, chưa phát hành.

**Đầu ra:** Tính tổng đúng cho APP-A, chỉ ra hai cách tính sai thường thấy; lập bản phân rã gồm bản ghi được cộng/bị loại; xác định tuyến và giới hạn ý nghĩa của kết quả đó.

### Bài 4 — Ý kiến đến muộn sau khi sửa tờ khai

**Dữ kiện riêng của bài:** APP-B4/v2/R1 đã chuyển U3 do M2/O2; nhiệm vụ T-MED-v2 dùng HEALTH-H1, nhiệm vụ T-OCC-v2 dùng OCC-O1. Sau đó, người được bảo hiểm xác nhận APP-B4/v3/R1 sửa nội dung nghề nghiệp, tạo OCC-O2; HEALTH-H1 và số tiền yêu cầu không đổi. Người có quyền chưa đánh giá tác động của thay đổi này. OCC-S gửi ý kiến cho **OCC-O1/v2** sau khi v3 đã được nhận; MED-S trước đó có ý kiến gắn **HEALTH-H1/v2**. Quy trình giả lập cho phép dùng lại ý kiến không bị tác động chỉ sau khi người được giao quyền xác nhận phạm vi dùng lại và lưu liên kết. Mọi quyền hiện tại còn hiệu lực; không có quyết định cuối.

**Đầu ra:** Lập bảng xử lý hai ý kiến; nêu nhiệm vụ nào chắc chắn chưa thể đóng cho v3 và nhiệm vụ nào cần kiểm tra trước khi có thể dùng lại; đề xuất trạng thái và một yêu cầu làm rõ đúng người, không hỏi lại thông tin đã đủ một cách máy móc.

### Bài 5 — Thiết kế phân tuyến khi hai hồ sơ đến đồng thời

**Dữ kiện riêng của bài:** Người được bảo hiểm P-B5 có 3 tỷ hợp đồng hiện hữu trong nhóm G tại ảnh chụp **S42**. Hai ý định độc lập cùng đến: APP-X/v1 xin 7 tỷ và APP-Y/v1 xin 2 tỷ. Hai ý định đã được xác minh, không phải gửi trùng; không có dữ liệu khác. Khi mỗi tác vụ đọc S42, tác vụ kia chưa có trong tập tổng hợp.

Quy tắc giả lập AGG-B5/1: khi một ý định được tiếp nhận vào tập đang xử lý phải tạo đóng góp một lần; chuyển trạng thái không tạo đóng góp thứ hai. Tổng phải bao gồm mọi ý định độc lập đã được ghi nhận. Trước quyết định cuối và trước phát hành phải kiểm tra lại tổng hiện hành; kết quả phân tuyến trước đó có thể cần thay thế. Không được âm thầm hạ số tiền đề nghị của khách hàng.

Cả hai hồ sơ ở M1/O1/F1, đủ bằng chứng chuyên môn. AUTH-B5/1 cho U2 tối đa 10 tỷ, U3 tối đa 15 tỷ; vượt 10 tỷ phải có đầu mối U3 cho việc tổng hợp các hồ sơ đang mở liên quan. Người U3 được phân công có quyền hợp lệ ở tình huống gốc. Không có quyết định nhận bảo hiểm hay biên nhận bàn giao nào được đề cung cấp.

**Đầu ra:**

1. Tính hai kết quả nếu mỗi tác vụ chỉ nhìn S42 và tổng sau khi đã ghi đủ cả hai ý định.
2. Lập sổ trước/sau nếu APP-X được ghi nhận trước; mô tả cách APP-Y phải được tính lại và ảnh hưởng đối với tuyến của các hồ sơ đang mở.
3. Thiết kế bản bàn giao đã điền từ dữ kiện, đánh dấu rõ điểm chưa chứng minh; không tự bịa người ký, biên nhận hay quyết định cuối.
4. Viết ít nhất ba GWT về thay đổi ảnh chụp, gửi lại cùng ý định và kiểm tra trước phát hành.
5. Xét **biến thể độc lập**: ngay trước khi người U3 định chốt, quyền cá nhân của họ bị thu hồi và bảng không cung cấp người thay thế. Nêu kết quả phải chặn và phần hồ sơ cần giữ nguyên.
6. Xét **biến thể độc lập khác**, không cộng dồn với mục 5: quyền vẫn hợp lệ; sau khi lưu bản bàn giao cho tổng 12 tỷ, bên gửi mất phản hồi của lần gửi, chưa biết bên U3 đã tiếp nhận hay chưa. Nêu trạng thái hiện tại, cách thử lại và một GWT; không tự tạo biên nhận hoặc bản bàn giao nội dung mới.

## 12. Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Bài 1 — Tổng 12,5 tỷ; một đầu mối, ba nhiệm vụ</summary>

Tổng LIFE-DEATH là **3 + 1,5 + 8 = 12,5 tỷ**. Lần gửi web không tạo đóng góp thứ hai. Bốn lý do là vượt 10 tỷ của U2, cần M2, cần O2 và cần F2.

Đầu mối đúng là U3, vì 12,5 nằm trong trần 15 và U3 có phạm vi điều phối các yếu tố đã cho. Tạo nhiệm vụ MED-S cho M2, OCC-S cho O2 và FIN-S cho F2. M2/O2 chưa có ý kiến; F2 vừa chưa có ý kiến vừa thiếu bằng chứng nguồn phí. Những phần độc lập đã đủ đầu vào có thể được xử lý song song.

Yêu cầu bổ sung nguồn phí gửi P-PAY trong phạm vi thông tin của người đó và qua kênh đã xác minh. Không gửi thông tin sức khỏe cho P-BEN hoặc P-PAY chỉ vì họ là người thụ hưởng/bên mua. Kết quả hiện tại chỉ xác định trách nhiệm xử lý; không được kết luận đã nhận bảo hiểm, đã phát hành, đã thu phí hoặc quyền lợi đã có hiệu lực.

</details>

<details>
<summary>Bài 2 — Đạt ngưỡng số tiền không đủ để thuộc quyền U2</summary>

Tổng là **3 + 1,5 + 5,5 = 10 tỷ**. Về số tiền, đúng 10 tỷ nằm trong quyền U2. Nhưng U2 chỉ M1/O1/F1, trong khi hồ sơ là M2/O2/F1. Vì vậy bác bỏ đề xuất đưa U2 chốt chỉ kèm ghi chú. U3 nhận điều phối; phải có nhiệm vụ MED-S và OCC-S cho đúng phiên bản. F1 đã đủ không phải lý do mở thêm F2 nếu quy tắc không yêu cầu.

Hai tiêu chí mẫu:

- **Given** tổng 10 tỷ, M2/O2/F1 và U2 chỉ M1/O1/F1; **When** phân tuyến; **Then** kết quả lưu “số tiền nằm trong ngưỡng U2 nhưng ngoài phạm vi M/O”, chọn U3 và hai nhiệm vụ, không coi M2/O2 là ghi chú tùy chọn.
- **Given** tổng 10 tỷ, M1/O1/F1, đầy đủ điều kiện và quyền U2 hợp lệ; **When** chỉ xét điều kiện phân tuyến theo AUTH-B2/1; **Then** không loại U2 vì dùng sai phép so sánh “nhỏ hơn 10”, đồng thời không tự đổi kết quả phân tuyến thành quyết định nhận bảo hiểm.

Tiêu chí thứ hai là biến thể kiểm thử được nêu rõ, không sửa dữ kiện gốc M2/O2 của đề.

</details>

<details>
<summary>Bài 3 — Tổng 9 tỷ; không xóa ý định độc lập</summary>

Tổng đúng cho APP-A là **2 + 6 + 1 = 9 tỷ**. Bản phân rã: hợp đồng hiện hữu +2; APP-A +6; APP-B +1; APP-A-WEB +0 do là bản gửi lại đã được xác minh.

Hai cách sai:

- Cộng mọi dòng thành **2 + 6 + 6 + 1 = 15 tỷ**, làm sai tuyến vì đếm hai lần APP-A.
- Xóa APP-B chỉ vì cùng người, tính **2 + 6 = 8 tỷ**, bỏ sót một ý định tham gia độc lập. Dù con số 8 trong ca này chưa làm đổi tuyến, nó vẫn là lỗi nghiệp vụ và sẽ tạo quyết định sai ở tình huống gần ngưỡng.

Với M1/O1/F1 và quyền đã cho, U2 là tuyến phù hợp về điều kiện phân tuyến. Không gọi đây là kết quả “chấp nhận chuẩn”: đề chưa cung cấp quyết định cuối, phát hành hoặc hiệu lực. Tập nguồn, ảnh chụp S-B3, quy tắc và lý do loại APP-A-WEB phải đi cùng kết quả.

</details>

<details>
<summary>Bài 4 — Giữ lịch sử; dùng lại phải có căn cứ phạm vi</summary>

| Ý kiến | Đánh giá hiện tại | Xử lý cho v3 |
|---|---|---|
| OCC-S cho OCC-O1/v2 | Nội dung nghề nghiệp đã thay bằng OCC-O2; ý kiến không trực tiếp áp v3 | Lưu lịch sử; nhiệm vụ nghề v3 vẫn mở, chuyển đánh giá OCC-O2 |
| MED-S cho HEALTH-H1/v2 | Dữ liệu sức khỏe không đổi theo đề nhưng chưa có đánh giá tác động tổng thể | Không tự đóng v3; xin xác nhận người được giao quyền về việc dùng lại và lưu căn cứ/liên kết |

Có thể giữ trạng thái v2 “đã có ý kiến trong phạm vi v2” và v3 “đang chờ đánh giá tác động/ý kiến bắt buộc”. Không đổi ý kiến cũ thành chưa từng tồn tại và không chép ngày kết luận cũ sang như một kết luận mới.

Yêu cầu nội bộ đúng trọng tâm: đề nghị người có quyền đánh giá thay đổi nghề nghiệp OCC-O1 → OCC-O2 ảnh hưởng những ý kiến nào, xác nhận có thể dùng lại MED-S cho HEALTH-H1 ở v3 hay cần xem xét thêm. Nếu cần làm rõ nghề, yêu cầu người được bảo hiểm xác nhận thông tin liên quan còn thiếu, thay vì mặc định hỏi lại toàn bộ sức khỏe đã có. Chưa có căn cứ chốt quyết định tổng hợp khi O2/v3 chưa được xử lý.

</details>

<details>
<summary>Bài 5 — Cùng đọc một ảnh chụp không chứng minh cả hai quyết định cùng hợp lệ</summary>

Nếu nhìn riêng S42, tác vụ X thấy **3 + 7 = 10 tỷ**, tác vụ Y thấy **3 + 2 = 5 tỷ**; cả hai có thể dự kiến U2 từ ảnh chụp riêng. Sau khi ghi đủ hai ý định độc lập, tổng là **3 + 7 + 2 = 12 tỷ**, vượt quyền U2 và nằm trong trần U3.

Sổ minh họa khi X ghi trước:

| Mốc | Hiện hữu | APP-X | APP-Y | Tổng đã ghi nhận | Ý nghĩa |
|---|---:|---:|---:|---:|---|
| S42 | 3 | 0 | 0 | 3 | Chưa ghi hai ý định mới |
| S43 sau ghi X | 3 | 7 | 0 | 10 | X có đóng góp; chưa có quyết định nhận bảo hiểm |
| S44 sau Y được tính lại và ghi nhận | 3 | 7 | 2 | 12 | Tập hiện hành có cả hai ý định; cần đầu mối U3 theo quy tắc |

Trước khi công bố kết quả Y từ S42, hệ thống cần phát hiện tập đã đổi, tính lại với X đã có và tạo kết quả dựa trên S44. Không giữ tuyến U2 cho X như một quyền chốt bất biến chỉ vì X được đọc trước. Theo quy tắc của bài, các hồ sơ đang mở liên quan phải được đánh giá lại để U3 điều phối việc tổng hợp; kết quả U2 trước đó vẫn giữ làm lịch sử theo ảnh chụp, không phải quyết định cuối hợp lệ cho mọi dữ kiện tương lai.

Bản bàn giao thiết kế có thể điền: người P-B5; nhóm G; quy tắc AGG-B5/1, AUTH-B5/1; APP-X/v1 +7, APP-Y/v1 +2, hiện hữu +3; tổng hiện hành 12; hai ý định độc lập; M1/O1/F1; tuyến đề nghị U3; cần kiểm tra và ghi nhận bộ ảnh chụp khi chốt. **Người ký chưa biết; gửi/tiếp nhận chưa được chứng minh; chưa có quyết định nhận bảo hiểm hay phát hành.** S43/S44 là các mốc của lời giải mô phỏng, không phải bằng chứng đã tồn tại trong một hệ thống thực.

Ba GWT tối thiểu:

- **Given** Y được tính từ S42, X đã ghi tạo S43; **When** chốt kết quả Y; **Then** phát hiện tập nguồn đổi, tính lại với X và không công bố U2 từ S42 cho tập hiện hành 12 tỷ.
- **Given** APP-X/v1 đã có đóng góp 7 tỷ; **When** nhận lại cùng ý định và cùng nội dung đã xác minh; **Then** thêm dấu vết tiếp nhận nhưng tổng vẫn 12 khi Y đã có, không thành 19 tỷ.
- **Given** từng có kết quả phân tuyến U2 khi tập chưa đủ cả hai ý định; **When** kiểm tra trước quyết định cuối/phát hành trên tập 12 tỷ; **Then** chặn việc dùng U2 ngoài quyền, yêu cầu kết quả và người quyết định phù hợp U3 cho bộ hiện hành.

Biến thể thu hồi quyền: chặn quyết định của cá nhân U3 đã mất quyền, giữ nguyên số tiền/yêu cầu khách hàng, các đóng góp, lịch sử ảnh chụp và ý kiến chuyên môn hợp lệ. Đưa nhiệm vụ vào trạng thái chờ phân công người đủ quyền theo quy trình; không tự trao quyền cho U2, không bịa U4, không xóa APP-Y để về 10 tỷ và không coi việc chặn một người là từ chối bảo hiểm khách hàng.

Biến thể mất phản hồi: bản bàn giao đã lưu nhưng việc bên U3 tiếp nhận **chưa được chứng minh**. Đối chiếu định danh bản bàn giao, nội dung và biên nhận phía nhận trước khi thử lại; nếu vẫn cần gửi lại đúng nội dung, dùng định danh nghiệp vụ cũ và không tạo thêm đóng góp X/Y hoặc bộ nhiệm vụ mới. Nếu tập nguồn đã đổi, đánh giá lại rồi lập bản thay thế có liên kết, không sửa ngầm dưới bản đã gửi. **Given** tổng 12 tỷ và bản bàn giao đã lưu, lần gửi mất phản hồi; **When** khôi phục việc chuyển giao; **Then** chỉ ghi “đã tiếp nhận” khi có bằng chứng đúng bản, giữ tổng 12 tỷ và lịch sử một lần đóng góp của mỗi ý định; nếu chưa có bằng chứng thì tiếp tục hiển thị chờ đối soát, không tự kết luận thành công hay thất bại phía nhận.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao tổng mức cần tính theo người được bảo hiểm thay vì mặc định theo bên mua?
2. Một hồ sơ tổng đúng 10 tỷ có luôn nằm trong quyền U2 không?
3. Chuyển U3 khác gì với đã được U3 chấp thuận bảo hiểm?
4. Vì sao phải lưu nhiều lý do phân tuyến thay vì chỉ lý do “cao nhất”?
5. Một tài liệu đã nhận có đủ để đóng nhiệm vụ chuyên môn không?
6. Ý kiến cho v2 có thể dùng lại cho v3 trong điều kiện nào?
7. Gửi lại một bản bàn giao sau mất phản hồi có nên tạo bộ nhiệm vụ mới không?
8. Trần tổng mức thẩm định có quyết định số tiền trả cho yêu cầu bồi hoàn về sau không?

<details>
<summary>Gợi ý tự đối chiếu tám câu</summary>

1. Quy tắc phải xác định đúng đơn vị tổng hợp; bên mua có thể khác người được bảo hiểm. Dữ liệu của bên mua vẫn có thể cần cho đánh giá nguồn phí nhưng không vì thế trở thành số tiền bảo vệ của người được bảo hiểm.
2. Không. Phải xét cả sản phẩm, chuyên môn, bằng chứng và hiệu lực quyền; đạt một chiều không thay các chiều khác.
3. Chuyển U3 xác định trách nhiệm xử lý. Chấp thuận là quyết định riêng của người đủ quyền sau khi đủ điều kiện, gắn đúng phiên bản; chưa đồng nghĩa hợp đồng đã có hiệu lực.
4. Vì từng lý do có vòng đời và tác động khác nhau. Giảm số tiền có thể hết lý do số tiền nhưng không xóa yêu cầu chuyên môn còn áp dụng.
5. Không. Cần kiểm tra đúng người, phạm vi, thời điểm, tính phù hợp và ý kiến của người có quyền; tải tệp là một trạng thái khác.
6. Chỉ sau đánh giá tác động và xác nhận phạm vi dùng lại theo quy trình, lưu được liên kết giữa ý kiến, bằng chứng và phiên bản mới. Không suy ra từ việc mã hồ sơ hoặc một trường không đổi.
7. Không nếu vẫn cùng nội dung/ý định; phải đối chiếu định danh và biên nhận để tránh lặp. Nội dung thay đổi phải được xử lý như một bản mới có truy vết, không sửa âm thầm dưới cùng kết quả.
8. Không. Quyền lợi về sau dùng hợp đồng hiệu lực tại ngày sự kiện, phạm vi, khấu trừ, giới hạn và phần còn lại; tổng mức thẩm định thuộc quyết định khác.

</details>

## 14. Checklist nghiệm thu lời giải phân tuyến

- [ ] Đã ghi rõ đây là bộ dữ kiện giả lập và nhận diện đúng phạm vi bài.
- [ ] Đã tách bên mua, người được bảo hiểm, người thụ hưởng và quyền xác nhận.
- [ ] Đã xác định sản phẩm, nhóm quyền lợi và đơn vị tổng hợp.
- [ ] Đã liệt kê bản ghi được cộng, bị loại và lý do có thể kiểm chứng.
- [ ] Đã phân biệt bản gửi lại với ý định tham gia độc lập.
- [ ] Đã ghi tổng mức, đơn vị tiền, ảnh chụp nguồn và phiên bản quy tắc.
- [ ] Đã xét đúng điểm biên, không nhầm nhỏ hơn với nhỏ hơn hoặc bằng.
- [ ] Đã xét đồng thời mọi chiều quyền thay vì chỉ hạn mức số tiền.
- [ ] Đã giữ đủ tập lý do phân tuyến và điều kiện xóa/thay từng lý do.
- [ ] Đã chọn một đầu mối và tạo đủ nhiệm vụ chuyên môn có phạm vi riêng.
- [ ] Đã chỉ rõ phần thiếu bằng chứng, người bổ sung và phần có thể chạy song song.
- [ ] Đã tách nhận tài liệu, kiểm tra phù hợp và cho ý kiến chuyên môn.
- [ ] Đã kiểm soát phiên bản, revision, ý kiến đến muộn và căn cứ dùng lại.
- [ ] Đã dự kiến cập nhật đồng thời, gửi lại, lỗi ghi và mất phản hồi.
- [ ] Đã phân biệt lập, gửi, tiếp nhận trách nhiệm và quyết định cuối.
- [ ] Đã kiểm tra quyền tại hành động chốt, không chỉ lúc phân công.
- [ ] Đã nêu rõ điểm chưa có bằng chứng thay vì tự tạo biên nhận/kết quả.
- [ ] Đã tách trần thẩm định khỏi hợp đồng hiệu lực và sổ hạn mức chi trả.

## 15. Tài liệu tham khảo và giới hạn sử dụng

1. [AIA Việt Nam — Thẩm định bảo hiểm: khái niệm và các yếu tố xem xét](https://www.aia.com.vn/vi/song-khoe/loi-khuyen/tai-chinh/tham-dinh-bao-hiem.html). Tham khảo phần sức khỏe, tài chính, nghề nghiệp để hiểu vì sao một hồ sơ có nhiều mảng cần xem xét; nguồn không cung cấp ma trận U1/U2/U3 của bài.
2. [Prudential Việt Nam — Thẩm định bảo hiểm và các thông tin liên quan](https://www.prudential.com.vn/vi/blog-nhip-song-khoe/quy-trinh-tham-dinh-bao-hiem-nhan-tho-dien-ra-nhu-the-nao/). Tham khảo nội dung về kiểm tra hồ sơ, yêu cầu bổ sung và nhóm kết quả thẩm định; bài học vẫn tách thẩm định trước phát hành khỏi giải quyết quyền lợi về sau, không biến toàn bộ cách trình bày tổng quan của nguồn thành các bước xử lý bắt buộc.
3. [Munich Re Specialty — In-house Underwriting](https://www.munichre.com/specialty/north-america/en/solutions/binding-authorities/in-house-underwriting.html). Ví dụ chính thức về hoạt động thẩm định trong phạm vi quyền được giao. Đây là ngữ cảnh tổ chức/sản phẩm ở thị trường khác, không phải nguồn quy định quyền cho bảo hiểm nhân thọ Việt Nam và không chứng minh các ngưỡng giả lập trong bài.

Các nguồn được mở và đối chiếu ngày 17/12/2026. Khi dùng để triển khai, phải xác minh lại tài liệu sản phẩm, bảng quyền, quy tắc tổng hợp, quy định bảo vệ dữ liệu và quy trình nội bộ có hiệu lực. Bộ bài tập không cung cấp tư vấn y khoa, tư vấn tài chính cá nhân hay kết luận pháp lý cho một hồ sơ thực tế.
