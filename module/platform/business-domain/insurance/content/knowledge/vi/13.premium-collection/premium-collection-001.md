# Lịch phải thu theo kỳ phí và ngày kỷ niệm hợp đồng

> **Trọng tâm:** Lịch phải thu trả lời hợp đồng nào, cấu phần nào, kỳ nào, đến ngày nào và theo căn cứ nào phát sinh nghĩa vụ đóng bao nhiêu phí. Lịch không tự chứng minh rằng tiền đã được nhận, phí đã được phân bổ hay mọi quyền lợi đều đang có hiệu lực.
>
> **Nguyên tắc cốt lõi:** Tạo nghĩa vụ từ bộ căn cứ có phiên bản, giữ lịch sử khi thay lịch và liên kết tiền bằng phân bổ có dấu vết. Khi bàn giao quyền lợi, quay về phiên bản có hiệu lực tại ngày xảy ra sự kiện, không lấy lịch đang hiển thị làm kết luận cho quá khứ.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt lịch nghĩa vụ đóng phí, giao dịch nhận tiền, phân bổ tiền và trạng thái hiệu lực bảo hiểm.
2. Xác định các mốc ngày cần dùng để lập lịch theo kỳ phí và ngày kỷ niệm hợp đồng.
3. Chuyển quy định sản phẩm thành quy tắc sinh lịch có thể kiểm tra, kể cả ngày cuối tháng và năm nhuận.
4. Mô hình hóa lịch của hợp đồng chính và quyền lợi bổ sung mà không mặc định chúng có cùng ngày neo hoặc cùng cách tính phí.
5. Xử lý thay đổi định kỳ đóng phí, điều chỉnh quyền lợi và kết thúc thời hạn đóng phí bằng các phiên bản có dấu vết.
6. Thiết kế kiểm soát chống sinh trùng, kiểm soát tiền đến sớm hoặc thiếu và đối soát giữa lịch với phân bổ tiền.
7. Đặc tả bàn giao dữ liệu lịch sử đóng phí cho xử lý quyền lợi mà không dùng lịch hiện tại để suy diễn trách nhiệm bảo hiểm trong quá khứ.

Bài học thuộc nghiệp vụ bảo hiểm, không trình bày lại các kỹ thuật BA cơ bản. Các mô hình dữ liệu, quy trình và số liệu thực hành dưới đây là đề xuất phân tích hoặc giả lập; khi triển khai phải đối chiếu pháp luật, quy tắc sản phẩm, hợp đồng và thẩm quyền đang áp dụng.

## 1. Từ một ngày đến hạn đến nghĩa vụ có thể giải thích

### 1.1. Vì sao không chỉ lưu `ngày đóng phí tiếp theo`?

Một hợp đồng có thể có phí hợp đồng chính, phí quyền lợi bổ sung, thay đổi định kỳ đóng phí tại ngày kỷ niệm và khoản tiền đến trước khi lịch mới được chấp thuận. Một trường ngày duy nhất không giải thích được khoản nào còn thiếu, lịch nào đã bị thay thế, hay lần nhắc phí đang dựa trên phiên bản nào.

Ví dụ, khách hàng đã đóng đủ kỳ tháng 10, đồng thời yêu cầu chuyển từ đóng quý sang nửa năm vào tháng 1 năm sau. Nếu hệ thống chỉ cập nhật `next_due_date` thành tháng 7, kỳ tháng 1 có thể biến mất. Nếu giữ lịch quý cũ và thêm hai kỳ nửa năm mà không thay thế lịch, khách hàng lại bị tính trùng.

Đơn vị cần quản lý là **nghĩa vụ phí của một cấu phần trong một kỳ theo một phiên bản được phép áp dụng**. Bản tổng hợp gửi khách hàng có thể gộp nhiều cấu phần, nhưng vẫn phải truy được từng dòng gốc.

| Câu hỏi nghiệp vụ | Đối tượng cần tra | Không được suy từ |
|---|---|---|
| Đến ngày 31/01 phải đóng bao nhiêu? | Lịch nghĩa vụ còn được áp dụng và các điều chỉnh hợp lệ | Số tiền chuyển khoản gần nhất |
| Đã nhận tiền chưa? | Giao dịch nhận tiền và bằng chứng đối soát | Trạng thái đã phát hành thông báo phí |
| Tiền đã thanh toán cho kỳ nào? | Sổ phân bổ tiền vào nghĩa vụ | Nội dung chuyển khoản đơn thuần |
| Còn thiếu bao nhiêu? | Nghĩa vụ hợp lệ trừ phân bổ ròng có hiệu lực | Tổng tiền ngân hàng của cả khách hàng |
| Sự kiện ngày trước có được bảo hiểm? | Phiên bản hợp đồng, lịch sử hiệu lực và quy tắc quyền lợi tại ngày sự kiện | Trạng thái thiếu phí ở ngày hiện tại |

### 1.2. Căn cứ nào quyết định lịch?

Luật Kinh doanh bảo hiểm trong bản hợp nhất công bố năm 2026 quy định hợp đồng có nội dung về mức phí và phương thức đóng phí tại Điều 17. Riêng bảo hiểm nhân thọ, khoản 1 Điều 37 nêu việc đóng một lần hoặc nhiều lần theo thời hạn, phương thức đã thỏa thuận; đây không phải căn cứ để áp một lịch chung cho mọi sản phẩm. [Luật Kinh doanh bảo hiểm, bản hợp nhất trên Công báo](https://congbaocdn.chinhphu.vn/180507251028987904/2026/3/30/469116-1774605511_v1_1774865125_signed.pdf#page=11).

Trong bài, “còn phải đóng” là số dư phục vụ theo dõi nghĩa vụ phí theo hợp đồng, không tự trở thành kết luận về quyền khởi kiện hoặc cách cưỡng chế thu. Với bảo hiểm nhân thọ, cần đọc riêng khoản 4 Điều 37 về việc không được khởi kiện đòi phí và ngoại lệ bảo hiểm nhóm; không suy diễn một cách thu hồi nợ chung từ tên “lịch phải thu”. [Luật Kinh doanh bảo hiểm, Điều 37](https://congbaocdn.chinhphu.vn/180507251028987904/2026/3/30/469116-1774605511_v1_1774865125_signed.pdf#page=21).

Một ví dụ sản phẩm có thật là điều khoản mẫu **An Bình Ưu Việt, phiên bản V092016**: Điều 12 đề cập định kỳ đóng phí và điều kiện đổi định kỳ tại ngày kỷ niệm hợp đồng. Đây là tài liệu lịch sử để thấy quy tắc có thể gắn với sản phẩm, không phải xác nhận sản phẩm còn được bán hoặc quy trình đó áp dụng hiện nay. Không sao chép mốc thông báo trước của ví dụ này sang sản phẩm khác. [Điều khoản mẫu AIA, Điều 12](https://www.aia.com.vn/content/dam/vn/vi/docs/our-products/t%E1%BB%95ng-h%E1%BB%A3p-t%26c-booklet/Quy%20t%E1%BA%AFc%20v%C3%A0%20%C4%90i%E1%BB%81u%20kho%E1%BA%A3n%20m%E1%BA%ABu%20An%20B%C3%ACnh%20%C6%AFu%20Vi%E1%BB%87t.pdf#page=12).

Khi phân tích một sản phẩm cụ thể, BA cần chốt bộ căn cứ tối thiểu:

- Hợp đồng và phụ lục nào được áp dụng, cùng ngày bắt đầu và kết thúc hiệu lực của từng phiên bản.
- Loại phí đang lập lịch: đóng một lần, đóng định kỳ theo cam kết, khoản đóng linh hoạt hay phí phát sinh theo yêu cầu riêng.
- Ngày neo lịch, các định kỳ được phép và công thức phí theo định kỳ đã được phê duyệt.
- Quy tắc điều chỉnh ngày không tồn tại, ngày nghỉ và múi giờ dùng cho ngày nghiệp vụ.
- Thời hạn đóng phí của từng cấu phần, điều kiện miễn đóng phí, dừng thu, chấm dứt hoặc khôi phục.
- Điều kiện yêu cầu thay đổi, người có quyền yêu cầu và người có thẩm quyền chấp thuận.

Nếu sản phẩm cho phép đóng thêm tự nguyện, không được biến mọi dự kiến đóng thêm thành nợ bắt buộc. Nếu không tìm được căn cứ cho một quy tắc, đầu ra đúng là trường hợp chờ làm rõ, không phải lịch có vẻ hợp lý do hệ thống tự đoán.

## 2. Vai trò và các mốc thời gian phải tách riêng

### 2.1. Ai có nghĩa vụ, ai được bảo hiểm, ai nhận quyền lợi?

| Vai trò | Ý nghĩa đối với lịch phí | Kiểm soát cần có |
|---|---|---|
| Bên mua bảo hiểm | Chủ thể thực hiện nghĩa vụ đóng phí theo hợp đồng và yêu cầu thay đổi theo quyền được ghi nhận | Tra đúng bên mua tại thời điểm yêu cầu, kiểm tra đại diện hoặc ủy quyền nếu có |
| Người được bảo hiểm | Người gắn với rủi ro hoặc quyền lợi; tuổi và thông tin liên quan có thể tham gia tính phí theo sản phẩm | Không mặc định người này là người phải nhận thông báo phí hay có quyền đổi định kỳ |
| Người thụ hưởng | Người được chỉ định hoặc xác định để nhận quyền lợi theo điều kiện tương ứng | Không gửi chi tiết công nợ hoặc cho đổi lịch chỉ vì là người thụ hưởng |
| Người nộp tiền khác | Có thể chuyển tiền thay cho bên mua nếu quy trình cho phép | Nhận diện, đối soát và tuân thủ quy định liên quan; việc chuyển tiền không tự tạo quyền sửa hợp đồng |
| Bộ phận quản lý hợp đồng | Xác nhận thay đổi được chấp thuận và ngày áp dụng | Cung cấp mã yêu cầu, quyết định, phiên bản nguồn |
| Bộ phận thu phí và đối soát | Nhận tiền, xử lý ngoại lệ, phân bổ hoặc hoàn theo thẩm quyền | Không tự thay điều khoản bảo hiểm để khớp tiền |

Một người có thể đồng thời giữ nhiều vai trò, nhưng dữ liệu phải giữ từng quan hệ. Khi đổi bên mua giữa hai kỳ, lịch sử phải giải thích được vì sao thông báo cũ gửi cho người A còn thông báo mới gửi cho người B, không ghi đè người nhận của chứng từ đã phát hành.

### 2.2. Từ điển ngày nghiệp vụ

| Mốc ngày | Câu hỏi nó trả lời | Sai lầm thường gặp |
|---|---|---|
| Ngày phát hành | Khi nào bộ hợp đồng được phát hành? | Dùng làm ngày neo dù hợp đồng quy định mốc khác |
| Ngày bắt đầu hiệu lực | Từ thời điểm nào hợp đồng bắt đầu theo điều kiện áp dụng? | Đồng nhất với ngày nhận bản giấy hoặc ngày nhập hệ thống |
| Ngày kỷ niệm hợp đồng | Mốc lặp theo năm được hợp đồng định nghĩa | Cộng cố định 365 ngày qua mọi năm |
| Ngày đến hạn kỳ phí | Ngày phải đóng phí của một kỳ cụ thể | Coi mọi ngày này đều là ngày kỷ niệm năm |
| Khoảng kỳ phí | Khoảng nghiệp vụ mà dòng lịch đại diện | Coi đó là bằng chứng duy nhất về phạm vi bảo hiểm |
| Ngày nhắc phí | Khi nào dự kiến gửi thông tin cho người nhận hợp lệ? | Dời ngày đến hạn theo ngày gửi thông báo |
| Hạn gia hạn đóng phí | Mốc riêng được xác định theo quy định áp dụng | Đổi tên thành ngày đến hạn mới hoặc áp cùng một số ngày cho tất cả sản phẩm |
| Ngày thực nhận tiền | Khi nào khoản tiền được ghi nhận theo quy tắc nhận tiền? | Dùng ngày khách chụp màn hình thay cho bằng chứng hợp lệ |
| Ngày phân bổ | Khi nào tiền được gắn vào đúng nghĩa vụ? | Coi tiền chưa định danh là đã thanh toán mọi kỳ của hợp đồng |
| Ngày ghi sổ | Khi nào nghiệp vụ được hạch toán theo quy trình? | Sửa ngày nhận tiền để khớp ngày ghi sổ |
| Ngày hiệu lực thay đổi | Từ ngày nào điều khoản hoặc lịch mới được áp dụng? | Dùng ngày nhân viên nhập yêu cầu làm ngày áp dụng |
| Ngày ghi nhận thay đổi | Khi nào hệ thống biết và lưu sự thay đổi? | Xóa dấu vết xử lý muộn vì đã có ngày hiệu lực quá khứ |

Lưu ngày nghiệp vụ và thời điểm kỹ thuật đúng kiểu. `31/01/2027` theo múi giờ hợp đồng không nên bị biến thành `30/01/2027` chỉ vì hiển thị thời điểm UTC ở nơi khác. Nếu hạn đóng có giờ chốt, đặc tả cả giờ, múi giờ, tính bao gồm hay không bao gồm thời điểm cuối và cách xử lý bằng chứng nhận tiền đến muộn.

AIA có hướng dẫn khách hàng chủ động đóng theo hợp đồng ngay cả khi chưa nhận nhắc phí, đồng thời mô tả việc thông báo khi khoản phí được ghi nhận vào hợp đồng. Ví dụ này giúp tách **nhắc phí**, **tiền đến** và **ghi nhận vào hợp đồng**, không có nghĩa SMS thay thế chứng từ hoặc tự quyết định hiệu lực bảo hiểm. [Câu hỏi thường gặp của AIA](https://www.aia.com.vn/vi/tro-giup/hieu-ve-bao-hiem/cau-hoi-thuong-gap.html).

## 3. Quy tắc sinh lịch theo định kỳ và ngày kỷ niệm

### 3.1. Ngày neo là một quy tắc, không phải ngày của dòng trước

Giả sử một sản phẩm giả lập dùng ngày hiệu lực 31/01/2026 làm ngày neo, chu kỳ ba tháng. Hợp đồng quy định: giữ ngày 31 nếu tháng đích có ngày đó, nếu không thì dùng ngày cuối tháng đích. Lịch là 31/01, 30/04, 31/07 và 31/10/2026.

Nếu lấy 30/04 rồi cộng tiếp ba tháng theo ngày 30, hệ thống sinh 30/07. Kết quả sai vì đã làm mất ngày neo ban đầu. Mỗi kỳ phải tính từ ngày neo và chỉ số kỳ, không tích lũy sai lệch từ kỳ liền trước.

```text
tháng_đích(k) = tháng_của_ngày_neo + k × số_tháng_mỗi_kỳ
ngày_đến_hạn(k) = áp_dụng_quy_tắc_lịch(ngày_neo, tháng_đích(k), bộ_quy_tắc)
chỉ sinh nếu ngày đến hạn nằm trong thời hạn đóng phí được áp dụng
```

Đây là mô tả nghiệp vụ, không phải công thức bắt buộc cho mọi sản phẩm. Với bảo hiểm ngắn hạn hoặc hợp đồng có lịch trả phí theo thỏa thuận riêng, danh sách mốc được duyệt có thể là nguồn chính thay vì phép lặp theo tháng.

| Trường hợp | Phải chốt điều gì? | Ví dụ giả lập để kiểm thử |
|---|---|---|
| Ngày 29/02 | Ngày kỷ niệm trong năm không nhuận, cách quay lại năm nhuận | Neo 29/02/2024, chọn quy tắc 28/02 khi thiếu ngày: năm 2025 là 28/02, năm 2028 trở lại 29/02 |
| Ngày 30 hoặc 31 | Giữ ngày danh nghĩa hay luôn cuối tháng | Neo 30/04 không tự suy ra mọi kỳ đều phải ở cuối tháng |
| Ngày nghỉ | Giữ nguyên hạn hợp đồng hay có điều khoản dời hạn | Nếu chỉ dời lịch chạy trích nợ thì không tự sửa hạn hợp đồng |
| Thay đổi ngày neo | Có được phép không, áp dụng từ đâu? | Thay đổi lịch thanh toán không mặc định thay ngày kỷ niệm |
| Nhiều múi giờ | Ngày nghiệp vụ thuộc nơi nào, giờ chốt nào? | Nhận tiền lúc ranh giới ngày cần quy tắc rõ ràng |
| Kỳ đầu hoặc kỳ cuối ngắn | Có chia theo ngày hay dùng mức cố định? | Không tự chia 365 ngày nếu sản phẩm chưa quy định |

### 3.2. Định kỳ đóng phí không đồng nghĩa chia đều phí năm

Định kỳ thể hiện nhịp đóng phí được chấp thuận: một lần, năm, nửa năm, quý, tháng hoặc lịch khác tùy sản phẩm. Số tiền từng kỳ có thể phụ thuộc hệ số theo định kỳ, tuổi tính phí, số tiền bảo hiểm, nghề nghiệp, mức phụ phí và quyền lợi bổ sung.

Trong một mô hình **giả lập**, công thức được duyệt là:

```text
phí_kỳ_của_cấu_phần = làm_tròn(phí_năm_tham_chiếu × hệ_số_định_kỳ)
phí_kỳ_của_hợp_đồng = tổng_phí_kỳ_của_các_cấu_phần_còn_áp_dụng
```

Không được tự thay công thức đó bằng `phí năm / số kỳ`. Cũng không mặc định tổng phí đóng quý phải bằng tổng phí đóng năm. Phí năm tham chiếu trong mô hình này là đầu vào định phí, không phải lời hứa rằng mọi phương thức đóng đều có cùng tổng số tiền.

BA cần đặc tả rõ:

- Hệ số dùng theo sản phẩm và phiên bản nào; có khác giữa hợp đồng chính và quyền lợi bổ sung không.
- Làm tròn ở từng cấu phần, từng kỳ hay sau tổng hợp; đơn vị làm tròn và cách xử lý phần lệch kỳ cuối.
- Phí gồm những thành phần gì; thuế hoặc khoản khác chỉ thêm khi đúng sản phẩm và căn cứ áp dụng, không dùng một tỷ lệ mặc định cho mọi bảo hiểm.
- Mốc xác định tuổi hoặc bậc phí; quyền lợi nào giữ phí, quyền lợi nào được điều chỉnh khi tái tục hoặc tại ngày kỷ niệm.
- Tiền tệ, độ chính xác và quy tắc xử lý khi lịch chứa nhiều đồng tiền; không cộng các đồng tiền trực tiếp.
- Phí dự kiến phục vụ thông báo và phí đã xác lập nghĩa vụ khác nhau ra sao.

### 3.3. Thời hạn đóng phí và thời hạn bảo hiểm là hai trục

Một hợp đồng giả lập có thời hạn đóng phí hai năm nhưng thời hạn bảo hiểm mười năm. Khi kết thúc hai năm đóng phí theo điều kiện của sản phẩm, lịch không được sinh thêm kỳ thu chỉ vì hợp đồng vẫn tồn tại. Ngược lại, việc không có kỳ thu tương lai không tự chứng minh mọi quyền lợi vẫn có hiệu lực đến hết mười năm; bộ phận quản lý hợp đồng phải xác nhận theo các điều kiện liên quan.

Cần phân biệt ít nhất ba tình huống:

1. **Hoàn thành thời hạn đóng phí:** không còn nghĩa vụ định kỳ theo thiết kế hợp đồng.
2. **Miễn đóng phí được chấp thuận:** một quyền lợi hoặc điều khoản miễn phí áp dụng cho phạm vi, số tiền và thời gian nhất định; phải lưu căn cứ, không giả thành tiền khách đã nộp.
3. **Tạm dừng hoặc chấm dứt thu:** do thay đổi, hủy, chấm dứt hoặc trạng thái nghiệp vụ khác đã được xác nhận; cách xử lý kỳ đang mở cần quy tắc riêng.

Sự khác biệt này quan trọng cho báo cáo: `đã thanh toán`, `được miễn` và `nghĩa vụ bị hủy` đều có thể làm số dư còn phải thu về không, nhưng không phải cùng một nguyên nhân.

### 3.4. Hợp đồng chính và quyền lợi bổ sung

Quyền lợi bổ sung có thể bắt đầu sau hợp đồng chính, hết hạn sớm hơn, được tái tục hàng năm hoặc có cơ sở tính phí khác. Không tự căn toàn bộ ngày theo hợp đồng chính chỉ để gộp một thông báo.

Ví dụ giả lập, hợp đồng chính có ngày kỷ niệm 15/01, quyền lợi bổ sung có hiệu lực 01/04. Có ít nhất hai thiết kế có thể được sản phẩm cho phép:

- Giữ chu kỳ riêng của quyền lợi bổ sung và tổng hợp những nghĩa vụ đến hạn gần nhau thành thông tin thanh toán.
- Thu một kỳ ngắn theo công thức được duyệt đến mốc chung, sau đó đồng bộ lịch tiếp theo.

Đây là hai lựa chọn cần căn cứ, không phải quyền tùy chọn của nhân viên triển khai. Đặc tả phải nêu ngày bắt đầu, ngày kết thúc, cơ sở tính phần lẻ, dòng điều chỉnh và cách trình bày cho bên mua. Không gọi phí của kỳ ngắn là phí cả năm nếu số ngày hoặc phạm vi khác nhau.

## 4. Mô hình thông tin để lịch không mất lịch sử

### 4.1. Các đối tượng nghiệp vụ chính

| Đối tượng | Thuộc tính tối thiểu gợi ý | Vai trò |
|---|---|---|
| Phiên bản hợp đồng | Mã hợp đồng, phiên bản, hiệu lực từ/đến, ngày ghi nhận, bộ điều khoản | Xác định nguồn quyền và nghĩa vụ theo thời gian |
| Cấu phần bảo hiểm | Mã hợp đồng chính hoặc quyền lợi bổ sung, người được bảo hiểm liên quan, thời hạn riêng | Không trộn phí của các phạm vi khác nhau |
| Thỏa thuận đóng phí | Định kỳ, ngày neo, thời hạn đóng, công thức, tiền tệ, quy tắc lịch | Đầu vào trực tiếp để sinh lịch |
| Phiên bản lịch | Mã lịch, phạm vi kỳ, phiên bản nguồn, trạng thái, người phê duyệt nếu cần | Bao gói một kết quả lịch có thể tái lập |
| Nghĩa vụ phí | Mã nghĩa vụ ổn định, cấu phần, kỳ, ngày đến hạn, số tiền, trạng thái, phiên bản | Đơn vị đối soát và phân bổ |
| Điều chỉnh nghĩa vụ | Nghĩa vụ gốc, tăng/giảm, ngày áp dụng, lý do, căn cứ, người duyệt | Giữ lịch sử thay vì sửa mất số cũ |
| Giao dịch nhận tiền | Mã giao dịch nguồn, người nộp, số tiền, tiền tệ, ngày nhận, đối soát | Chứng minh dòng tiền theo nguồn được chấp nhận |
| Phân bổ tiền | Giao dịch, nghĩa vụ, số tiền, ngày áp dụng, đảo phân bổ nếu có | Liên kết dòng tiền với khoản phải đóng |
| Yêu cầu thay đổi | Mã yêu cầu, loại thay đổi, người yêu cầu, hồ sơ, hiệu lực đề nghị, quyết định | Chứng minh vì sao lịch thay đổi |
| Thông báo phí | Mã thông báo, phiên bản lịch, các nghĩa vụ, người nhận, thời điểm gửi | Tái dựng điều khách hàng đã được thông tin |

Có thể tổ chức vật lý các bảng khác nhau. Điều quan trọng là truy ngược được từ một số tiền trên thông báo đến nghĩa vụ, cấu phần, công thức và phiên bản hợp đồng làm căn cứ.

### 4.2. Khóa nghiệp vụ và phiên bản

Khóa kỹ thuật ngẫu nhiên không đủ ngăn hai lần chạy tạo cùng nghĩa vụ. Cần xác định danh tính nghiệp vụ ổn định, ví dụ:

```text
nghĩa_vụ_gốc = hợp_đồng + cấu_phần + loại_phí + định_danh_kỳ_nghiệp_vụ
bản_ghi_phiên_bản = nghĩa_vụ_gốc + số_phiên_bản
lần_sinh_lịch = hợp_đồng + phạm_vi_lịch + phiên_bản_nguồn + loại_tác_vụ
```

`định_danh_kỳ_nghiệp_vụ` phải được thiết kế theo mô hình sản phẩm. Chỉ ghép hợp đồng với ngày đến hạn có thể làm mất hai cấu phần cùng ngày. Chỉ ghép ngày với định kỳ lại có thể giữ cả hai nghĩa vụ cũ và mới khi đổi định kỳ. Khi thay cấu trúc kỳ, cần nhóm thay thế chỉ ra các kỳ cũ bị thay bằng các kỳ mới, không cố coi mọi kỳ mới là phiên bản một-một của kỳ cũ.

Quy tắc kiểm soát gợi ý:

- Mỗi nghĩa vụ gốc chỉ có một phiên bản đang được phép dùng để tính số dư tại một thời điểm nghiệp vụ, trừ mô hình điều chỉnh riêng đã đặc tả.
- Mỗi nhóm thay thế phải nêu đầy đủ phạm vi lịch cũ bị loại khỏi tổng phải thu và phạm vi lịch mới được thêm vào.
- Số tiền là kết quả của nghĩa vụ và căn cứ tính phí; không dùng số tiền làm danh tính duy nhất.
- Thay số tiền không tạo một yêu cầu khách hàng mới nếu vẫn là cùng yêu cầu đã được xử lý; ngược lại, hai yêu cầu khác nhau không được gộp chỉ vì có cùng số tiền.
- Lần chạy lại có cùng đầu vào hợp lệ phải trả kết quả đã tạo hoặc xác nhận không thay đổi, không tạo nghĩa vụ thứ hai.

### 4.3. Trạng thái lịch khác trạng thái thu tiền

Nên tách các chiều thay vì nhét tất cả vào một trường trạng thái:

| Chiều theo dõi | Trạng thái minh họa | Ý nghĩa |
|---|---|---|
| Vòng đời lịch | Dự kiến, được xác nhận, bị thay thế, hủy | Có được dùng làm căn cứ thu hay không |
| Thời điểm nghĩa vụ | Chưa đến hạn, đến hạn, quá hạn theo quy tắc | Vị trí so với ngày nghiệp vụ |
| Thanh toán | Chưa phân bổ, phân bổ một phần, đủ, có điều chỉnh/đảo | Tình trạng tiền gắn vào nghĩa vụ |
| Kiểm soát ngoại lệ | Bình thường, chờ xác minh, chờ phê duyệt | Có được tiếp tục phát hành hoặc phân bổ tự động không |

Một dòng đã bị thay thế có thể vẫn mang lịch sử từng được phân bổ; không được xóa bằng cách đổi thành `đã thanh toán`. Một dòng chưa đến hạn cũng có thể đã có tiền phân bổ trước nếu sản phẩm và quy trình cho phép. Trạng thái hợp đồng có hiệu lực hay không phải là chiều nghiệp vụ riêng do quy tắc hợp đồng quyết định.

## 5. Luồng nghiệp vụ từ hợp đồng đến lịch được sử dụng

```mermaid
flowchart TD
    A["Nhận hợp đồng hoặc thay đổi được chấp thuận"] --> B["Chụp bộ phiên bản nguồn"]
    B --> C{"Đủ quy tắc và đúng thẩm quyền?"}
    C -- Không --> X["Giữ ngoại lệ và nêu dữ liệu thiếu"]
    C -- Có --> D["Xác định cấu phần và thời hạn đóng phí"]
    D --> E["Tạo mốc kỳ từ ngày neo"]
    E --> F["Tính phí theo phiên bản công thức"]
    F --> G["So với lịch cũ và phân bổ liên quan"]
    G --> H{"Kiểm soát tổng và trùng đạt?"}
    H -- Không --> X
    H -- Có --> I{"Nguồn còn đúng phiên bản?"}
    I -- Không --> B
    I -- Có --> J["Ghi lịch và quan hệ thay thế đồng thời"]
    J --> K["Phát hành thông tin phí theo quyền nhận"]
    K --> L["Đối soát tiền và phân bổ vào nghĩa vụ"]
```

Sơ đồ là luồng đề xuất. Một bước có thể do hệ thống tự động hoặc người có thẩm quyền thực hiện tùy mức rủi ro; việc tự động không loại bỏ yêu cầu có bằng chứng đầu vào.

### 5.1. Đầu vào, đầu ra và điểm dừng

**Đầu vào:** hợp đồng hoặc thay đổi đã được chấp thuận, bộ quy tắc tính phí và lịch, danh sách cấu phần, lịch cũ, các phân bổ liên quan và phạm vi thời gian cần sinh.

**Đầu ra thành công:** phiên bản lịch được ghi nhận cùng nguồn, tổng kiểm soát theo tiền tệ, danh sách kỳ cũ bị thay thế, nghĩa vụ mới, ngoại lệ bằng không hoặc đã được quyết định, bằng chứng xử lý không trùng.

**Điểm dừng bắt buộc trong thiết kế:** thiếu điều khoản ngày neo; hai phụ lục có hiệu lực chồng lấn chưa giải quyết; chưa xác định quyền yêu cầu; công thức không có phiên bản; hoặc một kỳ đang có giao dịch mà chưa có quy tắc chuyển xử lý. Không tự lựa chọn dữ liệu mới nhất theo thời điểm nhập để giải quyết xung đột hiệu lực.

### 5.2. Kiểm soát sinh trùng và thay đổi đồng thời

Một tác vụ có thể bị chạy lại vì hết thời gian chờ, mất kết nối hoặc người vận hành bấm lại. Khóa chống trùng phải gắn với lần sinh lịch có cùng phạm vi và phiên bản nguồn; phản hồi mất không có nghĩa là chưa ghi thành công.

Thiết kế đề xuất cho một lần chốt lịch:

1. Lưu hoặc xác định bộ phiên bản nguồn đã đọc, ví dụ `SRC/7` gồm hợp đồng, thỏa thuận đóng phí và công thức.
2. Tính lịch và đối chiếu tổng trên bộ nguồn đó, chưa phát hành thông báo chính thức.
3. Khi ghi kết quả, kiểm tra nguồn vẫn là `SRC/7`, không có lịch cạnh tranh đã chốt cho cùng phạm vi.
4. Ghi phiên bản lịch mới, quan hệ thay thế và kết quả tác vụ trong cùng đơn vị giao dịch hoặc cơ chế nhất quán tương đương.
5. Chỉ phát hành thông báo theo phiên bản đã chốt; nếu mất phản hồi, tra kết quả bằng mã tác vụ trước khi chạy lại.

Nếu nguồn đổi sang `SRC/8` trong khi đang tính, dừng chốt kết quả cũ và tính lại hoặc chuyển ngoại lệ theo thiết kế. Không gắn nhãn `SRC/8` vào số tiền đã tính từ `SRC/7`.

### 5.3. Những tổng kiểm soát thực sự hữu ích

- Tổng nghĩa vụ hợp lệ theo hợp đồng, kỳ, cấu phần và tiền tệ khớp bảng tính được duyệt.
- Sau khi đổi định kỳ, không còn kỳ cũ thuộc phạm vi bị thay thế tham gia tổng phải thu hiện hành.
- Kỳ trước thời điểm thay đổi không bị biến mất hoặc sửa số tiền chỉ để khớp lịch mới.
- Không sinh ngày đến hạn ngoài thời hạn đóng phí theo quy tắc bao gồm hoặc loại trừ biên đã xác định.
- Không cộng dòng dự kiến chưa được phép thu vào số phải đóng trên thông báo chính thức.
- Tổng phân bổ ròng của một giao dịch không vượt số tiền có thể sử dụng; phân bổ đang treo hoặc bị đảo không được tính như tiền hợp lệ.
- Kết quả của lần chạy lại có cùng nguồn không làm tăng số nghĩa vụ hoặc tổng tiền.

Các kiểm soát này phục vụ nghĩa vụ và thu phí, không thay thế quy tắc ghi nhận doanh thu, dự phòng hay lập báo cáo tài chính của doanh nghiệp bảo hiểm.

## 6. Thay đổi lịch, tiền đến sớm và ngoại lệ

### 6.1. Đổi định kỳ đóng phí tại ngày kỷ niệm

Một yêu cầu đổi định kỳ cần ít nhất: chủ thể yêu cầu, định kỳ hiện tại và đề nghị, ngày kỷ niệm dự kiến áp dụng, ngày nhận đủ hồ sơ, căn cứ kiểm tra hạn nộp, quyết định và ngày hiệu lực. Chỉ `đã tiếp nhận` chưa đủ để sinh lịch có hiệu lực mới.

| Tình huống | Cách phân tích |
|---|---|
| Hồ sơ đủ và được duyệt cho ngày kỷ niệm tới | Sinh lịch mới đúng ngày hiệu lực, thay thế phạm vi tương lai được duyệt |
| Hồ sơ đến sau hạn của sản phẩm | Giữ lịch đang hợp lệ; xác định được xét ngoại lệ hay phải chờ mốc sau, không tự lùi ngày nhận |
| Yêu cầu bị từ chối | Lưu quyết định; không để bản dự kiến lọt vào thông báo thu chính thức |
| Bổ sung giấy tờ cho cùng yêu cầu | Giữ mã yêu cầu, thêm phiên bản hồ sơ và lịch sử kiểm tra; không tạo lần thay đổi thứ hai |
| Hai yêu cầu cùng xin đổi một ngày hiệu lực | Kiểm tra trùng hoặc xung đột, chốt quyền ưu tiên và quyết định; không áp cả hai |
| Phụ lục được ghi nhận muộn, có hiệu lực trước ngày nhập | Tái dựng phạm vi chịu ảnh hưởng, đối chiếu thông báo và phân bổ; cần quy trình điều chỉnh được phép |

Nếu hệ thống đã phát hành thông báo theo lịch cũ, việc thay lịch cần xác định thông báo đó bị thu hồi, được thay thế hay cần thông báo điều chỉnh. Không xóa chứng cứ rằng khách hàng đã từng nhận số tiền khác.

### 6.2. Điều chỉnh phí hoặc quyền lợi giữa chu kỳ

BA không tự quyết định công thức tính phí cho phần thời gian còn lại. Trước khi sửa lịch, cần trả lời:

- Thay đổi có hiệu lực ngay, kỳ kế tiếp hay ngày kỷ niệm?
- Có hoàn hoặc thu bổ sung cho kỳ đã đóng không? Căn cứ và cách tính nào?
- Quyền lợi bổ sung có theo lịch của hợp đồng chính không?
- Phí phát sinh là nghĩa vụ riêng, điều chỉnh của dòng cũ hay phần của kỳ mới?
- Có yêu cầu thẩm định hoặc điều kiện khác chưa hoàn tất không?
- Tiền đã thu cho lịch cũ được giữ để phân bổ, chuyển sang lịch mới hay hoàn theo quy trình nào?

Giữ dòng cũ và dòng điều chỉnh có liên hệ giúp giải thích số tiền ròng. Không ghi đè một kỳ đã thanh toán từ 8 triệu thành 6 triệu rồi coi 2 triệu chênh lệch tự động là khoản hoàn đã thực hiện.

### 6.3. Tiền đến trước, đóng thiếu và đóng thừa

Giả sử nghĩa vụ kỳ là 15.300.000 VND và đã xác định một giao dịch hợp lệ 15.000.000 VND được phân bổ toàn bộ vào kỳ này. Số còn phải đóng là 300.000 VND. Trạng thái phân bổ một phần không cho phép tự sửa nghĩa vụ xuống 15.000.000 VND.

Nếu giao dịch hợp lệ là 16.000.000 VND, nghĩa vụ được phân bổ tối đa 15.300.000 VND theo quy tắc giả lập, phần 700.000 VND chờ cách xử lý tiền thừa đã được chấp thuận. Phần thừa không tự trả cho kỳ tương lai, không tự mua thêm quyền lợi và không tự trở thành khoản hoàn đã chi.

Công thức kiểm soát đơn giản cho một nghĩa vụ, khi chưa có loại điều chỉnh đặc biệt:

```text
nghĩa_vụ_ròng = số_tiền_gốc + điều_chỉnh_tăng_hợp_lệ - điều_chỉnh_giảm_hợp_lệ
đã_phân_bổ_ròng = phân_bổ_hợp_lệ - phân_bổ_đã_đảo_hợp_lệ
còn_phải_đóng = max(0, nghĩa_vụ_ròng - đã_phân_bổ_ròng)
```

Một số dư âm do điều chỉnh sau thanh toán phải vào kiểm soát tiền thừa hoặc khoản phải hoàn, không được che bằng hàm `max` rồi bỏ mất chênh lệch. Báo cáo phải có cả số dư nghĩa vụ và số tiền chưa phân bổ để đối soát toàn bộ dòng tiền.

### 6.4. Tiền nhận rồi nhưng bị đảo

Khi ngân hàng đảo giao dịch hoặc phát hiện phân bổ sai, tạo nghiệp vụ đảo có liên kết với giao dịch gốc và người quyết định. Lịch nghĩa vụ không tự mất đi; số dư cần được tính lại từ các sự kiện hợp lệ.

Không tự chuyển hợp đồng thành mất hiệu lực chỉ vì một bút toán đảo xuất hiện. Phải xác định bản chất, ngày nghiệp vụ và quy tắc hợp đồng liên quan, bao gồm các điều kiện gia hạn hoặc xử lý sai sót nếu áp dụng. Việc đánh giá hiệu lực nằm trong quy trình quản lý hợp đồng, có căn cứ và dấu vết riêng.

## 7. Ví dụ hoàn chỉnh: đổi từ quý sang nửa năm

### 7.1. Dữ kiện và quy tắc giả lập

Toàn bộ mã, người, tiền, ngày và hệ số trong tình huống này đều là dữ liệu học tập; không mô tả một sản phẩm đang bán. Phạm vi bài là sinh và điều chỉnh lịch phí, chưa tính quyền lợi bảo hiểm.

| Thuộc tính | Giá trị |
|---|---|
| Hợp đồng | `POL-PC1301` |
| Bên mua | Chị Mai, người có quyền yêu cầu thay đổi theo hồ sơ giả lập |
| Người được bảo hiểm | Anh Nam |
| Người thụ hưởng | Bé An theo chỉ định cho quyền lợi liên quan |
| Ngày hiệu lực, ngày neo | 31/01/2026 |
| Ngày kỷ niệm năm | 31/01 mỗi năm |
| Khoảng có thể phát sinh ngày đến hạn | Từ 31/01/2026, bao gồm ngày đầu, đến trước 31/01/2028 |
| Thời hạn bảo hiểm minh họa | Đến 31/01/2036 theo điều kiện hợp đồng giả lập, tách biệt thời hạn đóng phí |
| Định kỳ năm đầu | Quý, mỗi ba tháng từ ngày neo |
| Quy tắc thiếu ngày | Dùng ngày cuối tháng đích, kỳ tiếp theo vẫn tính từ neo 31/01 |
| Cấu phần | `MAIN` và quyền lợi bổ sung `R1`, cùng ngày neo trong riêng tình huống này |
| Tiền tệ và làm tròn | VND, tính từng cấu phần, làm tròn đến đồng; các phép tính dưới đây không có phần lẻ |
| Thay đổi đã duyệt | `CHG-01`, duyệt 20/12/2026, hiệu lực 31/01/2027, đổi sang nửa năm |
| Điều kiện tiếp nhận | Đã được xác nhận đáp ứng quy tắc sản phẩm giả lập; không suy ra một hạn nộp chung |
| Nguồn chốt lần này | `SRC/7`, gồm quyết định đổi định kỳ và mức phí tham chiếu mới của `R1` |

Bảng công thức đã được phê duyệt trong tình huống:

| Cấu phần | Phí năm tham chiếu 2026 | Hệ số quý | Phí năm tham chiếu từ 31/01/2027 | Hệ số nửa năm |
|---|---:|---:|---:|---:|
| `MAIN` | 24.000.000 | 0,26 | 24.000.000 | 0,51 |
| `R1` | 4.800.000 | 0,26 | 6.000.000 | 0,51 |

Việc phí tham chiếu của `R1` tăng tại ngày kỷ niệm đã có quyết định riêng nằm trong `SRC/7`. Không được giải thích rằng mọi quyền lợi bổ sung đều tăng phí hàng năm hoặc rằng đổi định kỳ tự làm tăng mức phí tham chiếu.

### 7.2. Lịch năm 2026 đã hoàn thành

Phí quý của `MAIN` là `24.000.000 × 0,26 = 6.240.000 VND`. Phí quý của `R1` là `4.800.000 × 0,26 = 1.248.000 VND`. Tổng mỗi kỳ là `7.488.000 VND`.

| Kỳ | Ngày đến hạn | `MAIN` | `R1` | Tổng kỳ | Tình trạng giả lập |
|---|---|---:|---:|---:|---|
| 2026-Q1 | 31/01/2026 | 6.240.000 | 1.248.000 | 7.488.000 | Đã phân bổ đủ |
| 2026-Q2 | 30/04/2026 | 6.240.000 | 1.248.000 | 7.488.000 | Đã phân bổ đủ |
| 2026-Q3 | 31/07/2026 | 6.240.000 | 1.248.000 | 7.488.000 | Đã phân bổ đủ |
| 2026-Q4 | 31/10/2026 | 6.240.000 | 1.248.000 | 7.488.000 | Đã phân bổ đủ |
| **Tổng năm** | | **24.960.000** | **4.992.000** | **29.952.000** | Không thay đổi bởi `CHG-01` |

Tổng 29.952.000 khác tổng phí năm tham chiếu 28.800.000 vì mô hình dùng hệ số quý 0,26 cho từng kỳ. Đây là kết quả của giả định định phí đã cho, không phải sai số phải ép về bằng nhau.

### 7.3. Thay thế lịch tương lai năm 2027

Trước khi có `CHG-01`, hệ thống từng tạo bốn kỳ **dự kiến** 2027 theo định kỳ quý và phí tham chiếu cũ để phục vụ dự báo. Chúng chưa được xác nhận làm căn cứ thu, chưa phát hành thông báo chính thức và chưa có phân bổ. Giả định này cần được kiểm chứng, không chỉ nhìn tên trạng thái.

Sau quyết định, nhóm thay thế `REPL-01` ghi rõ:

- Loại bốn kỳ dự kiến 2027-Q1 đến 2027-Q4 khỏi mọi tổng lịch hiện hành; giữ bản cũ để truy lịch sử.
- Thêm hai kỳ nửa năm 2027-H1 và 2027-H2 dựa trên `SRC/7`.
- Không thay bốn kỳ 2026 đã phân bổ đủ.
- Không tạo kỳ 31/01/2028 vì ngày đó nằm ngoài khoảng có thể phát sinh ngày đến hạn.

Phí nửa năm mới:

```text
MAIN: 24.000.000 × 0,51 = 12.240.000 VND
R1:    6.000.000 × 0,51 =  3.060.000 VND
Tổng một kỳ:               15.300.000 VND
Tổng hai kỳ năm 2027:       30.600.000 VND
```

| Kỳ mới | Ngày đến hạn | `MAIN` | `R1` | Tổng kỳ | Nguồn và trạng thái |
|---|---|---:|---:|---:|---|
| 2027-H1 | 31/01/2027 | 12.240.000 | 3.060.000 | 15.300.000 | `SRC/7`, được xác nhận |
| 2027-H2 | 31/07/2027 | 12.240.000 | 3.060.000 | 15.300.000 | `SRC/7`, được xác nhận |
| **Tổng** | | **24.480.000** | **6.120.000** | **30.600.000** | Bốn dòng cấu phần trong hai kỳ |

Ngày 31/07 được tính trực tiếp từ neo 31/01 cộng sáu tháng. Lịch hiện hành không còn các kỳ quý 30/04 hoặc 31/10/2027; giữ chúng cùng hai kỳ mới trong tổng thu sẽ tạo nghĩa vụ trùng phạm vi.

### 7.4. Ba quyết định phân tích và lý do

**Quyết định 1: giữ riêng hai dòng cấu phần mỗi kỳ.** Bản tổng hợp cho bên mua hiển thị 15.300.000 VND, nhưng vẫn có dòng `MAIN` 12.240.000 và `R1` 3.060.000. Nếu `R1` chấm dứt hoặc được điều chỉnh riêng, hệ thống không phải phân rã ngược một số tiền tổng không có căn cứ.

**Quyết định 2: dùng nhóm thay thế, không đổi tên bốn kỳ quý thành hai kỳ nửa năm.** Cấu trúc kỳ đã thay đổi; quan hệ một-một không còn đúng. Nhóm `REPL-01` giải thích lịch nào thôi tham gia thu và lịch nào bắt đầu được dùng.

**Quyết định 3: không thay nghĩa vụ theo số tiền chuyển đến.** Giao dịch đến trước có thể thấp hơn nghĩa vụ. Chỉnh lịch để khớp giao dịch sẽ che thiếu phí và làm sai cả số tiền của kỳ sau.

### 7.5. Xử lý một khoản tiền đến sớm

Ngày 28/01/2027, người thân chuyển 15.000.000 VND thay chị Mai, nội dung nhận diện được `POL-PC1301`. Quy trình giả lập cho phép nhận tiền bên thứ ba sau các kiểm tra bắt buộc. Người chuyển không có ủy quyền thay đổi hợp đồng.

Kết quả phải tách làm hai bước:

1. Xác nhận giao dịch nhận tiền `RCPT-01`, đối soát số tiền và danh tính liên quan; chưa vì thế cho phép người chuyển đổi lịch.
2. Theo thứ tự phân bổ được duyệt cho tình huống: phân bổ 12.240.000 vào `MAIN` kỳ H1 và 2.760.000 vào `R1` kỳ H1. `R1` còn thiếu 300.000; tổng H1 đã phân bổ 15.000.000, còn phải đóng 300.000 VND.

Nếu tiền đến trước khi lịch mới được chốt, giữ trong trạng thái tiền chờ phân bổ theo quy trình, không phân bổ vào bốn kỳ dự kiến đã lỗi thời. Ngày thực nhận 28/01 vẫn được lưu; ngày phân bổ có thể sau đó và không được sửa lịch sử nhận tiền.

Một thông tin thu phí sau phân bổ có thể trình bày:

| Mục hiển thị cho bên mua hợp lệ | Giá trị |
|---|---|
| Kỳ đóng phí | 2027-H1, đến hạn 31/01/2027 |
| Nghĩa vụ của kỳ | 15.300.000 VND |
| Đã ghi nhận phân bổ | 15.000.000 VND |
| Còn phải đóng | 300.000 VND |
| Căn cứ lịch | Lịch `SCH/8`, nguồn `SRC/7`, thay đổi `CHG-01` |

Số `8` của lịch là phiên bản kết quả, không phải bằng chứng đầu vào đã đổi thành `SRC/8`. Phải phân biệt rõ phiên bản nguồn và phiên bản lịch.

### 7.6. Hồ sơ bàn giao nghiệp vụ của lần chốt

| Thành phần bàn giao | Kết quả cần có |
|---|---|
| Nguồn đã dùng | `SRC/7`; mã hợp đồng, quyết định `CHG-01`, công thức và ngày hiệu lực |
| Phạm vi thay thế | Bốn kỳ dự kiến 2027 và quan hệ `REPL-01`, không đụng lịch đã thu 2026 |
| Kết quả lịch | `SCH/8`, hai kỳ, bốn dòng cấu phần, tổng 30.600.000 VND |
| Biên thời hạn | Không có kỳ đến hạn từ 31/01/2028 trở đi theo giả định thời hạn đóng phí |
| Kiểm soát tiền | `RCPT-01` 15.000.000; phân bổ 15.000.000; dư chưa phân bổ 0; H1 thiếu 300.000 |
| Thông báo | Chỉ dùng `SCH/8`; gửi đúng bên mua hoặc người được phép nhận, không mặc định gửi người thụ hưởng |
| Xác nhận xử lý | Mã tác vụ và kết quả chốt có thể tra lại; hệ thống nhận bàn giao xác nhận đúng `SCH/8` |
| Ngoại lệ | Không có xung đột phiên bản nguồn tại thời điểm chốt; nếu có thì không đánh dấu thành công |

Nếu phản hồi xác nhận bị mất, tra bằng mã tác vụ để lấy lại `SCH/8`. Không sinh `SCH/9` chỉ vì phía gọi không nhận được phản hồi của lần thành công trước.

### 7.7. Tiêu chí chấp nhận minh họa

Các tiêu chí dưới đây sử dụng đúng dữ kiện giả lập ở trên.

| Mã | Với điều kiện | Khi | Thì |
|---|---|---|---|
| AC01 | Neo 31/01/2026, chu kỳ quý, quy tắc thiếu ngày đã cho | Sinh lịch 2026 | Có 31/01, 30/04, 31/07, 31/10; không có 30/07 |
| AC02 | Hai cấu phần có hệ số quý 0,26 | Tính một kỳ 2026 | `MAIN` 6.240.000, `R1` 1.248.000, tổng 7.488.000 |
| AC03 | `CHG-01` đã duyệt, hiệu lực 31/01/2027 | Chốt lịch 2027 | Hai kỳ nửa năm, mỗi kỳ 15.300.000, tổng 30.600.000 |
| AC04 | Bốn kỳ quý 2027 mới là dự kiến chưa phân bổ | Áp dụng `REPL-01` | Lịch cũ bị thay thế và không cộng vào tổng thu hiện hành |
| AC05 | Bốn kỳ 2026 đã phân bổ đủ | Chốt `SCH/8` | Lịch và phân bổ 2026 không đổi |
| AC06 | Khoảng sinh hạn kết thúc trước 31/01/2028 | Sinh lịch đến hết 2028 | Không tạo kỳ đến hạn 31/01/2028; không tự kết luận hợp đồng chấm dứt |
| AC07 | `RCPT-01` hợp lệ 15.000.000, H1 phải đóng 15.300.000 | Phân bổ theo thứ tự đã cho | Tổng phân bổ 15.000.000, `R1` thiếu 300.000 |
| AC08 | Người thân đã chuyển tiền nhưng không có quyền sửa hợp đồng | Gửi yêu cầu đổi định kỳ | Không chấp thuận chỉ dựa vào việc là người nộp tiền |
| AC09 | Tác vụ cùng khóa đã chốt `SCH/8`, phản hồi bị mất | Phía gọi thử lại | Trả kết quả hiện có, không thêm nghĩa vụ |
| AC10 | Nguồn đã đổi khỏi `SRC/7` trước khi chốt | Ghi kết quả tính từ `SRC/7` | Từ chối chốt kết quả cũ và tính lại hoặc chuyển ngoại lệ theo thiết kế |

## 8. Điểm nối với giải quyết quyền lợi bảo hiểm

Lịch thu phí cần cung cấp dữ liệu cho xử lý quyền lợi nhưng không được kiêm nhiệm quyết định bồi thường. Một yêu cầu được tiếp nhận hôm nay có thể liên quan sự kiện xảy ra trước lần đổi định kỳ, trước điều chỉnh quyền lợi hoặc trước lần ghi nhận muộn một phụ lục.

Khi bàn giao, cần trả lời được:

1. Ngày và thời điểm sự kiện nào đang được xem xét; cấu phần và người được bảo hiểm nào liên quan?
2. Phiên bản hợp đồng, phụ lục và lịch sử hiệu lực nào áp dụng **tại ngày sự kiện**, kể cả thay đổi được ghi nhận sau đó nhưng có hiệu lực trước ngày sự kiện?
3. Tại ngày đó có nghĩa vụ phí nào liên quan, tiền được nhận và phân bổ ra sao theo quy tắc được chấp nhận?
4. Phạm vi bảo hiểm, loại trừ, mức khấu trừ, đồng chi trả nếu có, giới hạn và số tiền còn có thể chi trả của sản phẩm là gì?
5. Có yêu cầu trùng, chứng từ bổ sung cho hồ sơ cũ hoặc nhiều hồ sơ cùng sử dụng một hạn mức không?

Ví dụ giả lập độc lập: sự kiện của `R1` xảy ra 20/12/2026, hồ sơ nộp tháng 02/2027. Phải dùng phiên bản hiệu lực ngày 20/12/2026 để xác định phạm vi và điều kiện; không dùng mức phí hoặc phiên bản quyền lợi có hiệu lực từ 31/01/2027. Việc kỳ H1 năm 2027 còn thiếu 300.000 không tự chứng minh sự kiện tháng 12/2026 không thuộc bảo hiểm. Ngược lại, đã đóng đủ phí cũng không tự chứng minh sự kiện chắc chắn được chi trả.

Nếu hai hồ sơ cùng sử dụng một hạn mức, lịch thu phí không được cấp cho mỗi hồ sơ toàn bộ hạn mức ban đầu. Quy trình quyền lợi cần dùng số dư được xác thực và kiểm soát giữ chỗ/cam kết chi trả nhất quán để không vượt hạn mức khi xử lý đồng thời. Công thức xác định số tiền được trả tùy sản phẩm; không mặc định mọi quyền lợi đều có khấu trừ hoặc mọi khoản chi đều trừ chung một hạn mức.

Hồ sơ bổ sung phải gắn vào đúng yêu cầu gốc và phiên bản chứng từ đã kiểm chứng; tiếp nhận lại cùng chứng từ không tạo quyền lợi mới. Các mã này không dùng chung với mã kỳ phí chỉ vì cùng hợp đồng. Dữ liệu bàn giao phải có dấu thời điểm, phiên bản và mức độ xác nhận để người xử lý không coi một dự báo thu phí là bằng chứng lịch sử hiệu lực.

## 9. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả nghiệp vụ | Dấu hiệu kiểm tra | Cách sửa cụ thể |
|---|---|---|---|
| Lấy ngày phát hành làm ngày neo cho mọi hợp đồng | Lệch lịch so với điều khoản | Không có trường nguồn xác định ngày neo | Đọc trường ngày neo từ thỏa thuận có hiệu lực; lưu mã căn cứ và thử trường hợp ngày phát hành khác ngày hiệu lực. |
| Cộng 30 hoặc 90 ngày để sinh tháng hoặc quý | Lệch ngày qua các tháng | Dãy ngày dần trôi, không khớp ngày kỷ niệm | Dùng phép tăng tháng theo định kỳ từ neo gốc; kiểm thử chuỗi 31/01 → 30/04 → 31/07 thay vì cộng 90 ngày. |
| Tính từ kỳ trước sau khi đã lùi về cuối tháng | Mất neo danh nghĩa | Neo 31 nhưng tháng có 31 ngày vẫn sinh ngày 30 | Giữ riêng ngày danh nghĩa và quy tắc thiếu ngày; neo 31 phải trở về 31 khi tháng đích có ngày đó. |
| Chia phí năm cho số kỳ bất kể công thức | Sai tiền phải đóng | Tổng mẫu không khớp bảng hệ số được duyệt | Áp công thức và hệ số theo phiên bản được duyệt; đối chiếu từng cấu phần rồi tổng kỳ, không ép tổng về phí năm tham chiếu. |
| Tự tăng phí tại mọi ngày kỷ niệm | Thu sai khi quyền lợi không được phép điều chỉnh | Không truy được công thức hoặc quyết định tăng | Chỉ tính mức mới khi có căn cứ áp dụng đúng cấu phần và ngày hiệu lực; thiếu căn cứ thì giữ mức hợp lệ hoặc chuyển ngoại lệ. |
| Dùng định kỳ mới từ ngày nhập yêu cầu | Đổi lịch trước khi có hiệu lực | Ngày nhập khác ngày trên phụ lục nhưng lịch không giải thích | Tách ngày nhận/nhập yêu cầu khỏi ngày hiệu lực trên quyết định; chỉ thay phạm vi từ ngày được chấp thuận. |
| Giữ cả lịch cũ và mới trong tổng | Tính trùng nghĩa vụ | Một phạm vi thời gian có hai tập nghĩa vụ cùng được thu | Tạo nhóm thay thế và loại kỳ cũ trong phạm vi đó khỏi tổng hiện hành; giữ lịch sử, kiểm lại tổng trước khi thông báo. |
| Xóa kỳ đã phân bổ để làm sạch lịch | Mất căn cứ đối soát | Giao dịch tiền trỏ đến nghĩa vụ không còn tồn tại | Giữ kỳ gốc và phân bổ; dùng điều chỉnh hoặc quan hệ thay thế theo quyết định, bảo đảm giao dịch cũ vẫn truy ngược được. |
| Đổi nghĩa vụ cho bằng khoản tiền nhận | Che thiếu phí hoặc tạo hoàn giả | Số tiền lịch thay đổi không có quyết định nghiệp vụ | Giữ nghĩa vụ 15.300.000 khi chỉ nhận 15.000.000; ghi thiếu 300.000 và xử lý tiền thừa riêng nếu có. |
| Gộp người nộp tiền với bên mua | Cho sửa hợp đồng sai thẩm quyền | Người chuyển tiền tự đổi định kỳ dù không có quyền | Xác minh quyền yêu cầu theo vai trò/ủy quyền; giao dịch nhận tiền và quyết định đổi lịch là hai nghiệp vụ khác nhau. |
| Tự coi thông báo chưa gửi là chưa đến hạn | Bỏ sót thu hoặc thông tin sai | Ngày hạn phụ thuộc trạng thái dịch vụ gửi tin | Giữ hạn theo căn cứ hợp đồng; quản lý lần gửi lỗi và thông báo bổ sung riêng, không sửa ngày đến hạn để che lỗi gửi. |
| Dừng thu bằng cách ghi đã thanh toán | Sai báo cáo dòng tiền | Có số đã thanh toán nhưng không có tiền hoặc căn cứ miễn phí | Ghi rõ miễn phí, hủy hoặc giảm nghĩa vụ theo căn cứ; trường tiền thanh toán chỉ tăng khi có giao dịch/phân bổ hợp lệ. |
| Dùng lịch hiện tại xét sự kiện quá khứ | Áp sai phiên bản quyền lợi | Không có truy vấn theo ngày sự kiện | Tra hợp đồng, phụ lục và lịch sử hiệu lực theo ngày sự kiện; bàn giao dữ liệu phí cùng phiên bản, không tự quyết định chi trả. |
| Sinh lại khi mất phản hồi | Trùng lịch, trùng thông báo | Hai kết quả thành công cùng khóa nghiệp vụ | Tra kết quả bằng khóa tác vụ cũ trước; nếu đã chốt thì trả lại phiên bản lịch hiện có và không phát hành thông báo lần hai. |

## 10. Bài thực hành

Các bài dưới đây **độc lập**, không cộng dồn dữ kiện hoặc số tiền giữa các bài và không dùng chúng để sửa tình huống `POL-PC1301`. Mọi quy tắc là giả lập phục vụ học tập.

### Bài 1. Giữ ngày neo qua tháng thiếu ngày

Hợp đồng `EX-01` có ngày neo 31/08/2027, đóng mỗi tháng. Nếu tháng đích không có ngày 31 thì dùng ngày cuối tháng; mọi kỳ đều tính từ ngày neo gốc. Sinh sáu ngày đến hạn đầu tiên, bắt đầu từ ngày neo. Giải thích vì sao không lấy ngày 30 của tháng 9 làm ngày cố định cho các kỳ sau.

<details>
<summary>Tự đối chiếu bài 1</summary>

Sáu ngày là **31/08/2027, 30/09/2027, 31/10/2027, 30/11/2027, 31/12/2027, 31/01/2028**. Ngày danh nghĩa vẫn là 31; quy tắc cuối tháng chỉ xử lý tháng đích thiếu ngày, không làm đổi neo. Nếu kỳ tháng 10 là 30/10 thì phép sinh đã bị trôi ngày. Chưa có dữ kiện để dời bất kỳ hạn nào vì ngày nghỉ.

</details>

### Bài 2. Tính phí theo cấu phần và hệ số

Hợp đồng `EX-02` đóng nửa năm, hai cấu phần cùng kỳ. Phí năm tham chiếu của hợp đồng chính là 18.000.000 VND, quyền lợi bổ sung là 3.000.000 VND. Hệ số nửa năm được duyệt cho cả hai là 0,52. Không có phần lẻ khi làm tròn và không có khoản khác. Tính phí từng cấu phần, tổng một kỳ và tổng hai kỳ; chỉ ra vì sao chia đôi tổng phí năm cho kết quả sai với quy tắc đã cho.

<details>
<summary>Tự đối chiếu bài 2</summary>

Hợp đồng chính: `18.000.000 × 0,52 = 9.360.000 VND`. Quyền lợi bổ sung: `3.000.000 × 0,52 = 1.560.000 VND`. Một kỳ là **10.920.000 VND**, hai kỳ là **21.840.000 VND**. Chia đôi 21.000.000 chỉ cho 10.500.000 mỗi kỳ, thiếu 420.000 so với công thức đã duyệt. Đây không phải chênh lệch tự động được hoàn; hai cách tính đang dùng hai giả định khác nhau.

</details>

### Bài 3. Thay lịch nhưng giữ lịch sử đã thu

Hợp đồng `EX-03` có bốn kỳ quý năm 2027, mỗi kỳ 5.200.000 VND, đã phân bổ đủ. Ngày 15/01/2028 là ngày kỷ niệm, thay đổi đã duyệt chuyển sang đóng năm, phí một kỳ năm 2028 là 20.000.000 VND. Hệ thống đã có bốn kỳ quý **dự kiến** năm 2028, mỗi kỳ 5.200.000, chưa phân bổ và chưa phát hành thông báo. Không có thay đổi hồi tố. Hãy nêu lịch nào được dùng để thu, lịch nào giữ lịch sử, tổng phải đóng theo lịch mới năm 2028 và một tiêu chí chống trùng.

<details>
<summary>Tự đối chiếu bài 3</summary>

Giữ nguyên bốn kỳ 2027 cùng phân bổ, tổng lịch sử 20.800.000 VND. Bốn kỳ dự kiến 2028 bị thay thế trong phạm vi đã duyệt và không tiếp tục tham gia tổng phải thu. Lịch mới có một kỳ đến hạn **15/01/2028**, số tiền **20.000.000 VND**. Giữ quan hệ thay thế giữa hai tập lịch, không xóa bản dự kiến hoặc biến các kỳ 2027 thành đóng năm. Chạy lại cùng nguồn và mã tác vụ không tạo kỳ năm 2028 thứ hai; tổng lịch mới vẫn là 20.000.000, không phải 40.800.000.

</details>

### Bài 4. Tiền đến không làm đổi nghĩa vụ

Hợp đồng `EX-04` có nghĩa vụ hợp lệ 8.000.000 VND. Hai giao dịch đã đối soát là 5.000.000 và 4.000.000 VND. Quy tắc giả lập cho phép phân bổ tiền vào nghĩa vụ này đến đủ, phần dư giữ chờ xử lý theo thẩm quyền, không tự phân bổ kỳ sau. Không có phí khác, điều chỉnh hoặc đảo giao dịch. Tính tổng phân bổ, số còn phải đóng, tiền chưa phân bổ và nêu bằng chứng cần giữ nếu người nộp tiền thứ hai không phải bên mua.

<details>
<summary>Tự đối chiếu bài 4</summary>

Tổng nhận **9.000.000 VND**, phân bổ tối đa **8.000.000 VND**, còn phải đóng **0 VND**, tiền chưa phân bổ **1.000.000 VND**. Giữ hai giao dịch nguồn, nhận diện người nộp theo quy trình, liên kết phân bổ và căn cứ xử lý phần thừa. Việc nộp tiền không tự cho người thứ hai quyền đổi định kỳ hoặc yêu cầu thay quyền lợi. Không giảm nghĩa vụ xuống 5.000.000 sau giao dịch đầu và không ghi 1.000.000 đã hoàn khi chưa có nghiệp vụ hoàn thực tế.

</details>

### Bài 5. Phiên bản nguồn và bàn giao quyền lợi

Hợp đồng `EX-05` có quyền lợi cũ hiệu lực đến hết 30/06/2027; quyền lợi mới hiệu lực từ 01/07/2027. Sự kiện xảy ra 25/06/2027, hồ sơ nộp 10/07/2027. Trong lúc một tác vụ sinh lịch đang tính theo bộ nguồn `S4`, bộ phận hợp đồng ghi quyết định hợp lệ tạo bộ nguồn `S5`; tác vụ chưa chốt kết quả. Hai hồ sơ quyền lợi khác nhau cùng sử dụng một hạn mức theo quy tắc sản phẩm, và một chứng từ bổ sung được gửi lại hai lần. Thiết kế bốn kiểm soát bàn giao, mỗi kiểm soát nêu dữ liệu cần kiểm, điều kiện dừng và kết quả được phép chuyển tiếp. Viết thêm hai tiêu chí Given–When–Then: một cho xung đột `S4`/`S5`, một cho chứng từ bổ sung gửi lặp. Không cần tính số tiền quyền lợi vì chưa có mức khấu trừ và giới hạn cụ thể.

<details>
<summary>Tự đối chiếu bài 5</summary>

1. Không chốt lịch tính từ `S4` rồi gắn nhãn `S5`; phát hiện xung đột nguồn, tính lại hoặc chuyển ngoại lệ theo thiết kế.
2. Với sự kiện 25/06, dùng phiên bản hiệu lực ngày đó để xác định phạm vi và điều kiện, không dùng ngày nộp 10/07 làm mốc chọn quyền lợi mới.
3. Hai hồ sơ chung hạn mức phải kiểm tra số còn khả dụng và kiểm soát giữ chỗ/cam kết nhất quán; không cấp toàn bộ hạn mức cho mỗi hồ sơ độc lập.
4. Hai lần gửi cùng chứng từ bổ sung phải được nhận diện, kiểm chứng và gắn đúng hồ sơ gốc, không tạo hồ sơ chi trả mới. Chưa đủ dữ kiện để kết luận số được trả hoặc áp công thức khấu trừ.

Bảng quyết định tối thiểu cho thiết kế trên:

| Kiểm soát | Dữ liệu cần kiểm | Điều kiện dừng | Kết quả được phép chuyển tiếp |
|---|---|---|---|
| Phiên bản nguồn | Nguồn đã đọc `S4` và nguồn hiện hành `S5` lúc chốt | Hai nguồn khác nhau | Kết quả tính lại theo nguồn hợp lệ hoặc ngoại lệ có quyết định; không chốt lịch cũ |
| Ngày sự kiện | Sự kiện 25/06/2027, khoảng hiệu lực cũ/mới | Thiếu hoặc chồng lấn phiên bản áp dụng | Bộ căn cứ hiệu lực ngày 25/06, không phải bộ mới ngày 10/07 |
| Hạn mức dùng chung | Mã hạn mức, số dư xác thực, giữ chỗ/cam kết của cả hai hồ sơ | Chưa xác định số khả dụng nhất quán | Dữ liệu hạn mức đã đối soát cho quy trình quyết định quyền lợi; chưa suy ra số chi |
| Chứng từ bổ sung | Mã hồ sơ gốc, định danh chứng từ, phiên bản và kết quả kiểm chứng | Chưa xác định đúng hồ sơ hoặc nghi trùng chưa giải quyết | Liên kết bổ sung vào hồ sơ gốc; lần lặp không phát sinh yêu cầu chi trả mới |

- **AC-EX05-01:** Given tác vụ đọc `S4` nhưng trước lúc chốt nguồn đã là `S5`; When tác vụ xin ghi lịch; Then không ghi kết quả cũ thành thành công, lưu ngoại lệ/khởi động tính lại theo thiết kế và không phát hành thông báo từ kết quả cũ. Kiểm ngay lúc chốt tránh khoảng trống giữa kiểm tra và ghi.
- **AC-EX05-02:** Given chứng từ đã kiểm chứng và gắn hồ sơ gốc được gửi lại không đổi; When tiếp nhận lần hai; Then ghi nhận lần tiếp nhận, trả liên kết chứng từ đã có và không tạo hồ sơ quyền lợi mới. Nếu là phiên bản chứng từ thực sự khác thì phải kiểm chứng như bản bổ sung, không loại bỏ chỉ vì cùng tên tệp.

</details>

## 11. Câu hỏi tự kiểm tra

1. Ngày kỷ niệm năm và ngày đến hạn của mọi kỳ quý có phải cùng một loại mốc không?
2. Vì sao khoản thu bằng phí năm tham chiếu chưa chắc đủ cho cả năm nếu khách hàng đang đóng theo quý?
3. Quyền lợi bổ sung bắt đầu giữa năm có bắt buộc dùng ngày neo của hợp đồng chính không?
4. Một lịch bị thay thế có cần giữ lại không nếu chưa từng có tiền phân bổ?
5. Trường hợp nào có thể làm số còn phải đóng về không nhưng không có tiền mới nhận?
6. Khi tác vụ mất phản hồi, vì sao không nên lập tức sinh lại lịch với mã tác vụ mới?
7. Người thụ hưởng đã nộp tiền thay có tự được yêu cầu đổi định kỳ không?
8. Vì sao không dùng lịch hiện tại và số dư phí hôm nay để kết luận ngay về sự kiện bảo hiểm sáu tháng trước?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Không. Ngày kỷ niệm là mốc lặp theo năm theo định nghĩa hợp đồng; kỳ quý có các ngày đến hạn khác trong năm. Có thể trùng ở một kỳ nhưng không đồng nhất khái niệm.
2. Vì sản phẩm có thể dùng hệ số định kỳ; phải đối chiếu nghĩa vụ thực tế và phân bổ, không lấy phí năm tham chiếu thay tổng các kỳ.
3. Không. Cần căn cứ sản phẩm về lịch riêng, đồng bộ mốc hoặc kỳ lẻ và cách tính tương ứng.
4. Có. Giữ quan hệ thay thế, nguồn và lịch sử để giải thích dự báo hoặc thông tin đã được tạo; chỉ loại khỏi phép tính hiện hành theo trạng thái đúng.
5. Ví dụ được miễn đóng phí hoặc nghĩa vụ được hủy/giảm theo quyết định hợp lệ. Phải ghi đúng lý do, không ghi giả tiền đã nộp.
6. Lần trước có thể đã ghi thành công; phải tra kết quả theo khóa tác vụ để tránh tạo nghĩa vụ và thông báo trùng.
7. Không tự động. Phải xác minh quyền theo quan hệ hợp đồng hoặc đại diện/ủy quyền hợp lệ; vai trò thụ hưởng hay nộp tiền không thay thế việc đó.
8. Phải chọn phiên bản hợp đồng và lịch sử hiệu lực tại ngày sự kiện, xác định điều kiện quyền lợi, tiền nhận theo quy tắc và giới hạn còn dùng được. Dữ liệu hiện tại có thể đã chịu nhiều thay đổi sau sự kiện.

</details>

## 12. Checklist nghiệm thu lịch phải thu

### Căn cứ và phạm vi

- [ ] Đã xác định loại sản phẩm, loại phí và phần nào là nghĩa vụ bắt buộc hoặc dự kiến tự nguyện.
- [ ] Đã chỉ rõ hợp đồng, phụ lục, công thức và ngày hiệu lực làm nguồn.
- [ ] Đã tách bên mua, người được bảo hiểm, người thụ hưởng và người nộp tiền khác.
- [ ] Đã chốt thẩm quyền yêu cầu, chấp thuận và nhận thông tin phí.
- [ ] Đã phân biệt thời hạn đóng phí, thời hạn bảo hiểm và thời hạn của từng quyền lợi bổ sung.

### Lịch và số tiền

- [ ] Đã định nghĩa ngày neo, ngày kỷ niệm, ngày đến hạn, khoảng kỳ và quy tắc biên thời hạn.
- [ ] Đã có quy tắc tháng thiếu ngày, năm nhuận, ngày nghỉ, múi giờ và giờ chốt nếu cần.
- [ ] Mỗi kỳ được tính từ ngày neo hoặc lịch được duyệt, không cộng dồn sai lệch từ kỳ trước.
- [ ] Hệ số, cơ sở phí và cách làm tròn có phiên bản; không chia phí năm theo thói quen.
- [ ] Phí quyền lợi bổ sung, kỳ lẻ và điều chỉnh có căn cứ riêng, không được gộp mất dấu vết.

### Phiên bản và tiền

- [ ] Lịch dự kiến được phân biệt với lịch đã được phép sử dụng để thu.
- [ ] Mọi thay đổi có phạm vi, ngày hiệu lực, nguồn, lịch cũ và quan hệ thay thế rõ ràng.
- [ ] Kỳ đã thu không bị ghi đè hoặc xóa khi thay lịch tương lai.
- [ ] Có khóa chống trùng, tra kết quả tác vụ và kiểm tra phiên bản nguồn ngay khi chốt.
- [ ] Tiền nhận, phân bổ, đảo phân bổ, tiền thừa và hoàn tiền được phân biệt.
- [ ] Tổng kiểm soát khớp theo cấu phần, kỳ và tiền tệ; lịch cũ không bị cộng hai lần.

### Thông tin và bàn giao

- [ ] Thông báo dẫn tới đúng phiên bản lịch, giữ dấu vết thông báo cũ và người nhận hợp lệ.
- [ ] Chậm gửi nhắc phí không tự sửa hạn hợp đồng; ngoại lệ được xử lý theo căn cứ riêng.
- [ ] Bàn giao quyền lợi có ngày sự kiện, phiên bản hiệu lực, lịch sử phí và trạng thái xác nhận dữ liệu.
- [ ] Kiểm soát hồ sơ bổ sung, yêu cầu trùng và hạn mức dùng chung nằm đúng quy trình quyền lợi, không suy từ tổng tiền đã thu.

## 13. Tóm tắt

Một lịch phải thu đáng tin cậy có ba lớp: **căn cứ hợp đồng có phiên bản**, **nghĩa vụ theo cấu phần và kỳ**, **dòng tiền được phân bổ có dấu vết**. Ngày kỷ niệm là điểm neo quan trọng nhưng không thay thế quy tắc sản phẩm về ngày đến hạn, cách tính phí, thời hạn đóng hoặc điều kiện thay đổi.

Khi lịch đổi, hãy giữ lịch sử, xác định phạm vi thay thế và kiểm soát lần chạy lại. Khi có tiền, đối soát rồi phân bổ theo quy tắc, không sửa nghĩa vụ cho khớp tiền. Khi có yêu cầu quyền lợi, quay về ngày sự kiện và phiên bản hợp đồng tương ứng, không lấy lịch hiện tại làm câu trả lời cho quá khứ.

## Tài liệu tham khảo

1. [Công báo Chính phủ: Luật Kinh doanh bảo hiểm, bản hợp nhất công bố ngày 31/03/2026](https://congbaocdn.chinhphu.vn/180507251028987904/2026/3/30/469116-1774605511_v1_1774865125_signed.pdf). Đọc Điều 17 và khoản 1 Điều 37 đúng phạm vi; kiểm tra văn bản và quy định liên quan tại thời điểm triển khai thực tế.
2. [AIA Việt Nam: Quy tắc và điều khoản mẫu An Bình Ưu Việt, V092016](https://www.aia.com.vn/content/dam/vn/vi/docs/our-products/t%E1%BB%95ng-h%E1%BB%A3p-t%26c-booklet/Quy%20t%E1%BA%AFc%20v%C3%A0%20%C4%90i%E1%BB%81u%20kho%E1%BA%A3n%20m%E1%BA%ABu%20An%20B%C3%ACnh%20%C6%AFu%20Vi%E1%BB%87t.pdf#page=12). Chỉ dùng Điều 12 làm ví dụ lịch sử về quy tắc gắn với sản phẩm; không thay thế điều khoản của hợp đồng khác.
3. [AIA Việt Nam: Câu hỏi thường gặp](https://www.aia.com.vn/vi/tro-giup/hieu-ve-bao-hiem/cau-hoi-thuong-gap.html). Ví dụ thông tin dịch vụ về chủ động đóng phí, nhắc phí và ghi nhận phí; không phải nguồn công thức cho các tình huống giả lập trong bài.

Các nguồn được đối chiếu ngày 17/12/2026. Những mô hình, mã, số tiền, hệ số, ngày, quy tắc phân bổ và tiêu chí chấp nhận giả lập trong bài là dữ liệu học tập, không phải báo giá hoặc cam kết của doanh nghiệp bảo hiểm.
