# Đối trừ khoản tạm ứng, lãi và các khoản nợ khi chi trả

> **Trọng tâm:** Khoản quyền lợi được xác định theo hợp đồng không đồng nghĩa số tiền cuối cùng chuyển vào tài khoản người nhận. BA bảo hiểm phải giải thích được từng khoản nợ được phép đối trừ, mốc chốt lãi, phần đã hoàn trả và lần đối trừ đã ghi nhận, đồng thời không làm giảm hai lần cùng một nghĩa vụ hoặc dùng số tiền thực chuyển để tính lại hạn mức quyền lợi.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt quyền lợi trước đối trừ, tạm ứng từ giá trị hợp đồng, lãi tạm ứng, phí còn nợ, đối trừ đã chốt và tiền thực thanh toán.
2. Lập ma trận cho biết khoản nợ nào được phép đối trừ từ quyền lợi nào, theo đúng hợp đồng, chủ thể và phiên bản điều khoản.
3. Tái lập số dư gốc và lãi bằng các phân đoạn thời gian, hoàn trả đã xác minh, mốc dừng tính và quy tắc làm tròn được công bố.
4. Thiết kế luồng giữ quyền xử lý, chốt đối trừ và chi trả sao cho hai hồ sơ hoặc một khoản hoàn trả đến muộn không làm thu hồi cùng một khoản nợ hai lần.
5. Giải thích số tiền dành cho từng người có quyền nhận mà không tự chuyển nợ sang một hợp đồng khác hoặc một người không có nghĩa vụ.
6. Giữ nguyên căn cứ quyền lợi tại ngày xảy ra sự kiện, mức khấu trừ và hạn mức dùng chung khi xử lý hồ sơ bổ sung, hồ sơ trùng hoặc thanh toán lại.
7. Viết tiêu chí nghiệm thu và gói bàn giao đủ để vận hành, giải quyết quyền lợi, quản lý nợ và đối soát tiền cùng kiểm chứng một kết quả.

## 1. Phạm vi: đối trừ là một quyết định có căn cứ, không phải một phép trừ tùy ý

Bài tập trung vào nghiệp vụ chi trả của hợp đồng bảo hiểm thương mại có phát sinh tạm ứng hoặc các nghĩa vụ tài chính được điều khoản cho phép xử lý từ khoản chi. Không xây một mô hình vay tiêu dùng, không thiết kế chế độ kế toán pháp định và không hướng dẫn áp dụng một sản phẩm cụ thể cho khách hàng thật.

Ví dụ xuyên suốt là **dữ liệu giả lập**. Lãi suất, cơ sở ngày, thứ tự hoàn trả, mốc dừng tính lãi, quyền đối trừ và tỷ lệ người nhận đều được đặt riêng cho ví dụ. Chúng không phải biểu phí, báo giá hoặc cam kết hiện hành của doanh nghiệp được dẫn nguồn.

Ba câu hỏi phải được giải quyết riêng:

- **Quyền lợi nào phát sinh?** Xét sự kiện, phạm vi bảo hiểm, điều khoản có hiệu lực, loại trừ, mức khấu trừ và giới hạn tương ứng.
- **Bao nhiêu nợ đủ căn cứ để đối trừ?** Xét nguồn nợ, số dư còn lại, lãi và mốc chốt, các khoản hoàn trả, phạm vi được phép xử lý.
- **Ai đã thực nhận bao nhiêu?** Xét quyết định chi, lệnh thanh toán, bằng chứng hoàn tất và tiền quay lại.

Nếu nhập ba câu hỏi vào một số “số tiền phải trả”, người học dễ bỏ qua một lỗi nghiêm trọng: quyền lợi tính đúng nhưng nợ sai; nợ đúng nhưng bị khấu trừ lần thứ hai; hoặc số phải nhận đúng nhưng một lệnh chuyển khoản chưa thành công.

### 1.1. Căn cứ pháp lý và điều khoản đóng vai trò khác nhau

Điều 31 Luật Kinh doanh bảo hiểm đặt thời hạn thực hiện nghĩa vụ trả tiền theo thỏa thuận; khi không có thỏa thuận thì dùng thời hạn luật định từ lúc nhận đủ hồ sơ hợp lệ. Điều này cũng phân biệt nghĩa vụ lãi do chậm trả. BA không được đồng nhất lãi doanh nghiệp phải trả vì chậm chi với lãi bên mua còn nợ từ tạm ứng, hoặc coi một bước đối soát nội bộ là lý do tự động kéo dài thời hạn. [Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH năm 2026, Điều 31](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=19).

Điều khoản sản phẩm mới là nguồn để xác định phạm vi nợ, loại quyền lợi chịu đối trừ và cách xử lý tương ứng, trong giới hạn pháp luật áp dụng. Chẳng hạn, Điều 1.30 của Bảo An Phú chỉ đưa phí bảo hiểm cơ bản đến hạn chưa đóng trong ba năm hợp đồng đầu vào định nghĩa khoản nợ; không mở rộng thành mọi kỳ phí của mọi sản phẩm. Điều 16.1 có cơ chế tạm ứng, hoàn trả và khấu trừ tạm ứng cùng lãi trước chi trả. Điều 7–9 còn phân biệt người nhận theo quyền lợi. Đây là ví dụ về việc phải đọc các điều liên quan cùng nhau, không phải quy tắc chung cho mọi sản phẩm. [Sun Life, Bảo An Phú, bản điều chỉnh năm 2025](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/qtdk-ul3p-bao-an-phu-from12062024-updated-2025.pdf#page=13).

Không suy từ chữ “nợ” trên màn hình rằng mọi khoản đều có thể trừ vào bất kỳ quyền lợi nào. Một khoản phải thu dịch vụ, phí của hợp đồng khác, khoản đang tranh chấp hoặc một yêu cầu tạm ứng chưa giải ngân cần căn cứ riêng. Khi chưa đủ căn cứ, ghi rõ phần cần xác minh và đường xử lý; không tự cấp quyền đối trừ.

## 2. Tách đúng các đại lượng trước khi tính tiền

| Đại lượng | Ý nghĩa nghiệp vụ | Không được đánh đồng với |
|---|---|---|
| Quyền lợi được xác định trước đối trừ nợ | Kết quả đánh giá quyền lợi sau các quy tắc riêng về phạm vi, khấu trừ, giới hạn | Số tiền bảo hiểm danh nghĩa; số khách sẽ nhận |
| Gốc tạm ứng còn lại | Phần tạm ứng đã phát sinh hợp lệ, chưa được hoàn trả hoặc tất toán | Tổng số đã từng giải ngân |
| Lãi tạm ứng đến mốc chốt | Lãi còn phải xử lý theo phương pháp và lịch sử tương ứng | Lãi tích lũy khách được hưởng; lãi chậm chi |
| Khoản nợ khác đủ điều kiện | Nghĩa vụ riêng được phép đưa vào phương án | Mọi dòng công nợ cùng mã khách hàng |
| Đối trừ đề xuất | Dự tính dùng một phần quyền lợi để xử lý nghĩa vụ | Nợ đã giảm; tiền đã chi |
| Đối trừ đã chốt | Giao dịch nội bộ có hiệu lực theo quy trình và căn cứ được duyệt | Giữ chỗ; một báo giá đã hết hạn |
| Khoản phải trả sau đối trừ | Nghĩa vụ còn phải thanh toán cho đúng người nhận | Lệnh chi đã được ngân hàng nhận |
| Tiền thực thanh toán ròng | Chi thành công trừ tiền thực quay lại thuộc các lần chi đó | Tổng giá trị tất cả lệnh từng gửi |

Ở bài này, “quyền lợi gộp” là cách viết ngắn của **quyền lợi đã xác định trước bước đối trừ nợ**. Nếu quyền lợi sức khỏe ban đầu yêu cầu 80 triệu nhưng sau khấu trừ và giới hạn chỉ được 52 triệu, giá trị gộp dùng cho đối trừ là 52 triệu, không phải 80 triệu.

Cũng cần phân biệt **mức khấu trừ của quyền lợi** với **khấu trừ nợ trước chi**. Mức khấu trừ tham gia công thức xác định trách nhiệm bảo hiểm; đối trừ nợ là cách thực hiện một phần nghĩa vụ thanh toán và giảm nghĩa vụ nợ có căn cứ. Hai khoản có thể cùng làm số nhận nhỏ đi nhưng không vì thế được gộp chung một trường không có phân loại.

### 2.1. Bốn cuốn sổ nghiệp vụ cần nối được

1. **Sổ quyền lợi:** sự kiện, kết quả đánh giá, số đã ghi nhận, mức khấu trừ, hạn mức và các hồ sơ liên quan.
2. **Sổ nợ:** từng khoản gốc, lãi, nghĩa vụ khác, lịch sử giải ngân, hoàn trả và đối trừ.
3. **Sổ quyết định chi:** giá trị quyền lợi, phân bổ đối trừ, số phải trả, người có quyền nhận và phiên bản quyết định.
4. **Sổ tiền:** lệnh thanh toán, kết quả, tra soát, tiền quay lại và lần chi thay thế.

Không nhất thiết tổ chức thành bốn cơ sở dữ liệu. Yêu cầu ở đây là bốn ý nghĩa phải được lưu và kiểm chứng riêng. Một trạng thái “hoàn tất” duy nhất không trả lời được khoản nợ đã giảm khi nào hoặc người nhận đã nhận được tiền chưa.

## 3. Chủ thể và phạm vi: cùng một hợp đồng chưa đủ để bỏ qua quyền của người nhận

Trong bảo hiểm, bên mua có thể là người yêu cầu tạm ứng; người được bảo hiểm là người mà sự kiện gắn với; người thụ hưởng nhận quyền lợi tử vong theo chỉ định áp dụng. Người nhận tiền theo ủy quyền lại là một vai trò khác. Chúng có thể trùng nhưng không được mặc định trùng.

| Vai trò | Câu hỏi phải xác minh | Rủi ro nếu chỉ dùng mã khách hàng |
|---|---|---|
| Bên mua bảo hiểm | Ai phát sinh nghĩa vụ tạm ứng, ai có quyền hoàn trả hoặc nhận giá trị hợp đồng? | Trừ nhầm nghĩa vụ của một quan hệ khác |
| Người được bảo hiểm | Sự kiện nào thuộc ai; quyền lợi nào có hiệu lực? | Đổi đối tượng tính quyền lợi theo người nộp tiền |
| Người có quyền hưởng | Quyền lợi này thuộc người được bảo hiểm, bên mua hay người thụ hưởng? | Chia tiền theo danh sách không đúng loại quyền lợi |
| Người nhận thay | Căn cứ đại diện hoặc ủy quyền cho việc nhận tiền đến đâu? | Người nhận thay bị coi là chủ nợ hoặc chủ quyền lợi |
| Người nộp tiền hoàn trả | Tiền có thật, trả cho khoản nào, chỉ dẫn và thẩm quyền ra sao? | Nhìn tên chuyển khoản rồi tự thay đổi quyền hợp đồng |
| Người xét và người duyệt | Ai xác minh nợ; ai chốt phương án có ảnh hưởng đến người hưởng? | Một người tự sửa nợ, tự trừ và tự đóng hồ sơ |

### 3.1. Ma trận cho phép đối trừ phải đủ hẹp

Ma trận tối thiểu nên có các cột: phiên bản sản phẩm, hợp đồng, loại quyền lợi, loại nghĩa vụ, căn cứ, người có nghĩa vụ, thứ tự xử lý, giới hạn được dùng, ngày áp dụng và tuyến phê duyệt ngoại lệ.

| Tình huống | Kết quả đặc tả nên yêu cầu |
|---|---|
| Tạm ứng đã giải ngân của đúng hợp đồng; điều khoản cho đối trừ từ quyền lợi đang xét | Tính số dư hợp lệ, kiểm tra phần chưa bị dùng và đưa vào phương án |
| Tạm ứng mới được duyệt nhưng chưa xác nhận giải ngân | Xác minh trạng thái cuối; không tự cộng thành nợ gốc |
| Một khoản phí còn nợ nhưng đã nằm trong số quyền lợi đầu vào | Đánh dấu đã phản ánh; không trừ thêm |
| Nợ của hợp đồng khác có cùng bên mua | Không tự kéo vào; chuyển xác minh căn cứ và phạm vi riêng |
| Dòng phí đang tranh chấp | Tách tranh chấp, người xử lý, hạn và phần tiền liên quan; không mặc định được trừ |
| Người hưởng khác người phát sinh nợ | Đối chiếu quyền khấu trừ theo hợp đồng và pháp luật; không suy ra trách nhiệm cá nhân mới |
| Quyền lợi bổ trợ có điều kiện riêng | Dùng điều kiện riêng, không tự áp cơ chế của sản phẩm chính |

Bảng là mô hình ra quyết định của BA, không phải một danh mục nghĩa vụ được luật cho phép tự động bù trừ. Căn cứ từng ô phải được chuyên trách sản phẩm và pháp lý xác nhận trước triển khai.

### 3.2. Chia quyền lợi và chia số thực nhận là hai quyết định

Nếu có hai người thụ hưởng 70/30, cần đặc tả việc đối trừ ở cấp hợp đồng trước rồi chia ròng, hay phân bổ một nghĩa vụ theo cách khác đã được chấp thuận. Không được âm thầm để người nhận thứ hai gánh toàn bộ nợ chỉ vì họ được thanh toán sau.

Thông báo nên thể hiện tổng quyền lợi, tổng đối trừ đủ căn cứ, tỷ lệ áp dụng và số dành cho người nhận. Mức chi tiết về người khác phải phù hợp quyền được biết; không gửi toàn bộ giấy tờ tạm ứng và thông tin tài khoản của mọi người cho tất cả người hưởng.

## 4. Chuẩn hóa nợ: từ lịch sử giao dịch đến số dư còn được xử lý

Không bắt đầu bằng số dư cuối kỳ rồi tự trừ theo cảm giác. Bắt đầu bằng từng nguồn tạo nợ và các sự kiện làm thay đổi nó.

### 4.1. Vòng đời tối thiểu của một khoản gốc

```text
Đề nghị tạm ứng
→ Được chấp thuận
→ Chờ giải ngân
→ Giải ngân có bằng chứng
→ Còn nợ một phần/toàn bộ
→ Được hoàn trả hoặc đối trừ
→ Tất toán có đối chiếu
```

Một lệnh giải ngân thất bại xác định không tạo cùng lượng gốc như một lệnh đã thành công. Ngược lại, hai lệnh giải ngân thật không được gộp thành một chỉ vì giống số tiền; phải xác minh cả hai và xử lý sai sót theo tuyến riêng.

Mỗi khoản gốc nên có mã độc lập, liên kết yêu cầu, hợp đồng, tiền tệ, bằng chứng chi, ngày nghiệp vụ bắt đầu chịu lãi, lịch sử trả và các giao dịch đối trừ. Một khoản vay gộp hiển thị cho khách hàng vẫn phải truy ra được các phần cấu thành.

### 4.2. Phương trình bảo toàn theo từng loại nghĩa vụ

```text
Gốc còn lại
= gốc phát sinh hợp lệ
+ điều chỉnh tăng có căn cứ
- hoàn trả đã phân bổ vào gốc
- đối trừ gốc đã chốt
- điều chỉnh giảm có căn cứ
```

Lãi cần một phương trình tương tự nhưng không nhập vào gốc nếu điều khoản chưa cho phép vốn hóa. “Tổng nợ” có thể bằng gốc cộng lãi cộng các nghĩa vụ khác; cộng để trình bày không có nghĩa cho phép tính lãi tiếp trên toàn bộ tổng đó.

Ví dụ, nợ gốc 60 triệu và lãi 300 nghìn không tự thành cơ sở 60,3 triệu cho ngày kế tiếp. BA phải biết lãi đơn hay có nhập lãi, thời điểm nhập, quy định làm tròn và phạm vi từng sản phẩm. Nếu nguồn chưa xác nhận, không tự chọn phương pháp tạo kết quả có vẻ hợp lý.

### 4.3. Hoàn trả bên ngoài và đối trừ nội bộ cùng giảm một nghĩa vụ

Hai đường này phải gặp nhau tại kiểm soát số dư:

- Một khoản chuyển tiền của khách có thể đã đến ngân hàng nhưng đang chờ xác định đúng khoản vay.
- Một phương án chi trả có thể đã giữ quyền đối trừ nhưng chưa chốt.
- Một giao dịch đối trừ có thể đã có hiệu lực dù tiền còn lại chưa được ngân hàng trả xong.

Trước khi cam kết cuối cùng, phải đọc lại các thay đổi liên quan. Không giữ ảnh chụp nợ từ hôm trước rồi bỏ qua khoản hoàn trả đã xác minh hôm nay.

Không tự áp tiền chưa rõ mục đích vào nợ chỉ để giảm số đối trừ. Hãy xác minh chỉ dẫn, phạm vi và nguồn; nếu chưa đủ, ghi số tiền chờ cùng người xử lý. Quyền lợi không liên quan cần được xem xét tiếp theo thẩm quyền và thời hạn, thay vì cả hồ sơ bị bỏ quên trong một hàng chờ chung.

## 5. Lãi: năm câu hỏi quyết định kết quả

### 5.1. Tính trên cơ sở nào?

Cơ sở có thể là gốc chưa trả, dư nợ theo một định nghĩa sản phẩm hoặc một số khác được thỏa thuận. Không chọn tổng số đã từng tạm ứng khi gốc đã giảm. Cũng không đưa khoản phí khác vào cơ sở tính chỉ vì tất cả cùng xuất hiện trong tổng nợ.

### 5.2. Lãi suất nào có hiệu lực trong từng đoạn?

Nguồn lãi suất cần có loại, đơn vị, kỳ áp dụng và mốc bắt đầu. Trang Prudential công bố riêng lãi suất tạm ứng và lãi suất đối với quyền lợi định kỳ để lại tích lũy, kèm các giai đoạn áp dụng. Điều này minh họa vì sao không dùng lãi khách được hưởng để tính lãi khách phải trả, hoặc dùng một mức đang hiển thị để tính ngược cho toàn bộ lịch sử. Bài không lấy mức công bố đó làm tham số của ca giả lập. [Prudential, thông báo lãi suất trong thông tin quỹ chủ hợp đồng](https://www.prudential.com.vn/vi/cham-soc-khach-hang/thong-tin-cac-quy-dau-tu/quy-chu-hop-dong/).

### 5.3. Bao nhiêu ngày được tính?

Đặc tả phải nói rõ cơ sở năm, cách bao gồm ngày đầu/cuối, thời điểm hoàn trả tác động và cách xử lý ngày có nhiều giao dịch. Một dấu thời gian nhập liệu không tự quyết định ngày bắt đầu giảm gốc. Ngày có giá trị nghiệp vụ cần được xác minh và lưu tách ngày hệ thống nhận tin.

Trong ví dụ bài này, dùng lãi đơn, năm 365 ngày và khoảng **[ngày bắt đầu, ngày kết thúc)**: có ngày đầu, không có ngày cuối. Đây là quy ước giả lập, không phải mặc định bắt buộc cho thị trường.

### 5.4. Dừng tại mốc nào?

Mốc sự kiện, ngày đủ hồ sơ, ngày phê duyệt, ngày chốt nợ và ngày thanh toán có thể khác nhau. Điều khoản có thể gắn từng thành phần với một mốc riêng; BA không tự chọn mốc tạo số tiền lớn nhất hoặc dễ lấy dữ liệu nhất.

Nếu hợp đồng quy định dừng lãi vào mốc sự kiện áp dụng, một lệnh chuyển khoản đi chậm không tự làm lãi nợ tiếp tục chạy. Nếu mốc tính nợ khác mốc xác định phạm vi bảo hiểm, phải lưu được cả hai, không dùng một trường “ngày tính” để ghi đè lịch sử.

### 5.5. Làm tròn tại đâu?

Nêu rõ làm tròn từng đoạn hay cộng giá trị chưa làm tròn rồi làm tròn một lần. Lưu kết quả chưa làm tròn hoặc dữ liệu đủ để tái lập theo quy định. Chênh một đồng có thể làm tổng người nhận không khớp và dẫn đến phát sinh một giao dịch điều chỉnh vô nghĩa nếu đặc tả không thống nhất.

Một công thức chỉ dùng khi các giả định trên đã được chốt:

```text
Lãi một đoạn = gốc chịu lãi của đoạn × lãi suất năm × số ngày / 365

Lãi còn phải xử lý
= tổng lãi phát sinh đến mốc được phép
- lãi đã hoàn trả
- lãi đã đối trừ
± điều chỉnh lãi được duyệt
```

## 6. Từ quyền lợi gộp đến số được thanh toán

### 6.1. Đầu vào phải mang quy ước đã trừ gì

Một dịch vụ trả về `84.700.000` và nhãn “giá trị nhận” chưa đủ. Phải biết đó là trước hay sau phí hủy, sau nợ gốc hay chỉ sau phí sản phẩm. Nếu đầu vào đã trừ nợ thì bước chi chỉ đối chiếu và ghi nhận, không trừ lại số nợ cùng nguồn.

| Đầu vào | Việc cần làm |
|---|---|
| Quyền lợi trước đối trừ, có cấu phần rõ | Tính khoản nợ đủ điều kiện chưa phản ánh |
| Giá trị ròng đã trừ nợ, có liên kết từng dòng | Kiểm tra dòng nợ đã xử lý; không lặp phép trừ |
| Số ròng không giải thích được thành phần | Trả yêu cầu làm rõ đầu vào trước khi cam kết |
| Quyền lợi tăng thêm do bổ sung chứng từ | Tính chênh lệch được hưởng rồi xét nợ còn lại, không dùng lại toàn bộ nợ đã tất toán |
| Báo giá chưa chốt | Kiểm tra thời hạn và biến động; không coi là nghĩa vụ phải trả đã phê duyệt |

### 6.2. Công thức cho một quyết định chi

Khi đầu vào là quyền lợi trước đối trừ và mọi loại nợ đã được xác nhận:

```text
Nợ đủ điều kiện còn có thể đối trừ
= số dư nợ hợp lệ đã phản ánh hoàn trả và đối trừ có hiệu lực
- phần đang được một cam kết hợp lệ khác giữ quyền sử dụng

Đối trừ đề xuất ≤ quyền lợi còn có thể sử dụng cho đối trừ
Đối trừ đề xuất ≤ nợ đủ điều kiện chưa được xử lý

Phải trả sau đối trừ
= quyền lợi của quyết định
- đối trừ được chốt cho quyết định này
```

Số dư ở công thức trên là số còn nợ, không phải tổng phát sinh ban đầu; không trừ các khoản hoàn trả hoặc đối trừ đã phản ánh thêm lần nữa. Không cộng “giữ quyền” vào số nợ thực tế. Giữ quyền là ràng buộc chống sử dụng đồng thời, không phải một nghĩa vụ mới.

Nếu nợ lớn hơn phần quyền lợi có thể dùng, không tạo số chuyển khoản âm. Tách số có thể đối trừ, quyền lợi còn phải trả và dư nợ còn lại. Dư nợ được tiếp tục, miễn, xóa hoặc xử lý thế nào phải có căn cứ riêng; kết quả bằng không ở màn hình chi không tự xóa toàn bộ phần nợ còn lại.

### 6.3. Bất biến để kiểm tra

Với cùng một quyết định và không có thành phần điều chỉnh khác:

```text
Quyền lợi gộp được quyết định
= đối trừ nợ đã có hiệu lực
+ tiền thanh toán ròng cho người nhận
+ nghĩa vụ tiền còn phải thanh toán
```

Khi có tiền quay lại, tiền thanh toán ròng giảm và nghĩa vụ chưa thanh toán tăng tương ứng. Không tự khôi phục nợ đã được đối trừ hợp lệ, vì thất bại của phần chuyển khoản không đồng nghĩa giao dịch đối trừ nội bộ bị hủy.

Nếu nghiệp vụ thật yêu cầu hủy cả quyết định, đó là một luồng đảo có phê duyệt, kiểm tra những phần đã chi và ảnh hưởng liên quan. Không thực hiện bằng cách đổi trạng thái một lệnh chi từ thành công thành thất bại để mong các sổ khác tự cân.

## 7. Luồng xử lý và điểm chốt không được bỏ qua

```mermaid
flowchart TD
    A["Nhận quyết định quyền lợi hoặc yêu cầu tính chi"] --> B["Xác định hợp đồng, người và loại quyền lợi"]
    B --> C{"Đủ căn cứ quyền lợi và người hưởng?"}
    C -- "Chưa" --> D["Bổ sung có mục tiêu và giao người xử lý"]
    D --> B
    C -- "Đủ" --> E["Lấy nợ, hoàn trả và lịch sử đối trừ"]
    E --> F{"Nợ được phép đối trừ từ khoản này?"}
    F -- "Không hoặc chưa rõ" --> G["Tách khoản không đủ căn cứ, chuyển xác minh"]
    G --> H["Lập phương án trong phạm vi đã đủ căn cứ"]
    F -- "Có" --> I["Tính gốc, lãi theo mốc và từng thành phần"]
    I --> H
    H --> J["Kiểm tra phần đã phản ánh và số dư chưa cam kết"]
    J --> K{"Có biến động hoặc xung đột nguồn?"}
    K -- "Có" --> L["Tính lại, xử lý xung đột rồi duyệt lại"]
    L --> H
    K -- "Không" --> M["Duyệt và chốt đối trừ cùng khoản phải trả"]
    M --> N["Ghi giảm đúng dòng nợ, lập phần tiền cho từng người"]
    N --> O["Gửi lệnh chi có liên kết duy nhất"]
    O --> P{"Kết quả cuối đã được đối soát?"}
    P -- "Chưa hoặc tiền quay lại" --> Q["Tra soát, chỉ chi thay thế khi đủ điều kiện; không trừ nợ lần nữa"]
    Q --> O
    P -- "Đã rõ" --> R["Đối chiếu các sổ và đóng phần việc đủ điều kiện"]
```

Nhánh “chưa rõ” về nợ không được hiểu là bỏ qua mọi khoản nợ rồi trả ngay. Người có thẩm quyền phải quyết định phần nào có thể tiếp tục, phần nào cần chờ và hạn xử lý. Nhánh không có xung đột cũng không bỏ qua phê duyệt quyền lợi, người nhận hoặc thẩm quyền thanh toán.

### 7.1. Chốt đối trừ và tạo nghĩa vụ tiền phải là một kết quả nhất quán

Ở điểm cam kết, hệ thống phải bảo đảm không tồn tại trạng thái cuối kiểu “nợ đã giảm nhưng không có khoản chi liên quan”, hoặc “người nhận bị trừ nhưng nợ vẫn còn nguyên để thu lần nữa”. Cách triển khai kỹ thuật tùy kiến trúc, nhưng đặc tả nghiệm thu phải nêu trạng thái hợp lệ, cơ chế phát hiện và chủ thể xử lý lỗi dở dang.

Nếu dịch vụ trả lời chậm sau khi chốt, lần thử lại phải tra cứu giao dịch theo mã quyết định và phiên bản. Không tạo giao dịch tất toán nợ mới chỉ vì người dùng bấm nút một lần nữa.

### 7.2. Khóa hẹp và kiểm tra lại

Đối tượng cần bảo vệ thường là khoản nợ, phần nợ và quyết định dùng nó, không phải toàn bộ mã khách hàng vô thời hạn. Một hồ sơ không liên quan có thể tiếp tục theo quy trình nếu không dùng cùng nghĩa vụ, cùng nguồn hoặc cùng hạn mức.

Khóa/giữ quyền phải có chủ sở hữu, trạng thái, điều kiện giải phóng và cách phục hồi khi luồng gián đoạn. Hết thời gian chờ kỹ thuật không có nghĩa mặc nhiên chưa có giao dịch tài chính; phải xác minh kết quả trước khi cấp lại quyền cho một luồng khác.

## 8. Bộ dữ liệu để giải thích được từng dòng khấu trừ

| Nhóm dữ liệu | Nội dung cần giữ |
|---|---|
| Định danh | Hợp đồng, phiên bản sản phẩm, quyền lợi, hồ sơ, sự kiện, quyết định và phiên bản quyết định |
| Chủ thể | Bên mua, người được bảo hiểm, người hưởng, người nhận thay và căn cứ từng vai trò |
| Gốc | Mã khoản tạm ứng, số thực giải ngân, ngày tác động, số còn nợ |
| Lãi | Cơ sở tính, lịch sử lãi suất, các đoạn ngày, mốc dừng, cách làm tròn, phần đã trả |
| Nợ khác | Loại, nguồn, căn cứ phát sinh, điều kiện cho đối trừ và phần đã phản ánh |
| Hoàn trả | Khoản tiền thực, chỉ dẫn, ngày giá trị, ngày ghi nhận, phân bổ vào gốc/lãi/nghĩa vụ khác |
| Cam kết | Mã giữ quyền, số giữ, đối tượng đang dùng, kết quả chốt, mã đối trừ |
| Quyền lợi | Giá trị trước đối trừ, phép tính khấu trừ/giới hạn, quỹ dùng chung và phần sử dụng |
| Chi trả | Khoản phải trả theo người, tỷ lệ, làm tròn, lệnh chi, kết quả, tiền quay lại, chi thay thế |
| Kiểm soát | Người lập/duyệt, thời điểm, bằng chứng, lý do điều chỉnh và liên kết phiên bản trước |

Đừng chỉ lưu một ảnh tổng nợ. Khi có khiếu nại “tôi đã trả rồi”, vận hành phải tìm được khoản tiền nào đã được phân bổ vào đâu và vì sao ảnh nợ tại mốc chi vẫn còn số dư đó.

Đồng thời không đưa toàn bộ bệnh án vào bản ghi nợ. Liên kết hồ sơ có kiểm soát quyền truy cập; bộ phận quản lý khoản tạm ứng thường chỉ cần thông tin đủ để biết mốc và khoản quyền lợi được duyệt, không cần mọi dữ liệu y tế để tính lãi.

## 9. Ví dụ hoàn chỉnh: chi quyền lợi 1,2 tỷ khi còn tạm ứng và phí chưa thanh toán

### 9.1. Dữ kiện và quy tắc giả lập

| Mục | Dữ kiện của ca chính |
|---|---|
| Hợp đồng | `HD-807`, sản phẩm giả lập `SP-GT`, phiên bản `2026.2` |
| Bên mua | Ông Minh |
| Người được bảo hiểm | Bà Lan |
| Sự kiện | Bà Lan tử vong ngày 01/12/2026; đã xác nhận thuộc phạm vi bảo hiểm áp dụng |
| Quyền lợi trước đối trừ nợ | 1.200.000.000 đồng theo quyết định `QD-807-V1` |
| Người thụ hưởng | Bà Hạnh 70%, ông Khoa 30%; chỉ định hợp lệ áp dụng cho sự kiện |
| Nợ gốc ban đầu | `TU-807-A`: 80.000.000 đồng, thực giải ngân ngày 01/09/2026 |
| Lãi suất giả lập | 6%/năm từ 01/09 đến trước 01/10; 6,6%/năm từ 01/10 trở đi |
| Cách tính | Lãi đơn trên gốc chưa trả; năm 365 ngày; khoảng ngày có đầu, không có cuối; làm tròn từng đoạn đến đồng gần nhất |
| Hoàn trả | Ngày 01/11, thực nhận 20.842.959 đồng; đã xác minh chỉ dẫn và phân bổ lãi trước, gốc sau |
| Nghĩa vụ khác | `PHI-807-11`: 2.400.000 đồng đến hạn 15/11, chưa đóng; phiên bản giả lập cho đối trừ khoản này từ quyền lợi đang xét |
| Mốc dừng lãi | Dừng ngay trước ngày 01/12 theo quy tắc riêng của ca; không tính lãi nợ từ ngày sự kiện đến ngày chuyển tiền |
| Cách chia | Đối trừ ở cấp hợp đồng trước, chia ròng 70/30; làm tròn phần của Hạnh đến đồng, phần của Khoa là số còn lại |
| Giới hạn giả định | Không có khoản nợ khác, không có lãi chậm trả hoặc thuế/phí chuyển tiền trong số liệu; quyền lợi đầu vào chưa trừ các khoản nợ trên |

Hợp đồng có thể mang nghĩa vụ của bên mua nhưng quyền lợi thuộc người thụ hưởng. Ca **đã giả định** căn cứ cho việc khấu trừ ở cấp hợp đồng được xác nhận, không đặt nghĩa vụ trả nợ cá nhân mới cho Hạnh hoặc Khoa. Đối với hợp đồng thật, phải chứng minh căn cứ này trước khi tính.

### 9.2. Tái lập gốc và lãi đến mốc sự kiện

| Đoạn | Gốc chịu lãi | Số ngày | Lãi suất | Lãi đã làm tròn |
|---|---:|---:|---:|---:|
| 01/09 đến trước 01/10 | 80.000.000 | 30 | 6% | 394.521 |
| 01/10 đến trước 01/11 | 80.000.000 | 31 | 6,6% | 448.438 |
| Tổng lãi đến trước hoàn trả 01/11 | | | | **842.959** |

Khoản hoàn trả 20.842.959 đồng được xử lý:

```text
Trả lãi còn nợ:                         842.959
Trả gốc:                            20.000.000
Tổng phân bổ hoàn trả:               20.842.959
Gốc sau hoàn trả:                    60.000.000
Lãi chưa trả ngay sau phân bổ:                 0
```

Từ 01/11 đến trước 01/12 có 30 ngày. Lãi đoạn cuối:

```text
60.000.000 × 6,6% × 30 / 365
= 325.479,452... đồng
→ làm tròn: 325.479 đồng
```

Không cộng lại 842.959 vào nợ lãi tại ngày 01/12: phần đó đã được thanh toán ngày 01/11. Cũng không tiếp tục lấy 80 triệu làm gốc tháng 11.

| Cấu phần tại mốc chốt | Còn nợ | Căn cứ đưa vào phương án |
|---|---:|---|
| Gốc `TU-807-A` | 60.000.000 | Đã giải ngân; đã giảm 20 triệu từ hoàn trả |
| Lãi còn lại | 325.479 | Chỉ đoạn tháng 11; dừng theo mốc giả lập |
| Phí `PHI-807-11` | 2.400.000 | Còn nợ, được phép đối trừ trong ca, chưa phản ánh ở đầu vào |
| Tổng | **62.725.479** | Không có phần bị một quyết định khác dùng |

### 9.3. Chốt phương án và chia số phải nhận

```text
Quyền lợi trước đối trừ:          1.200.000.000
Gốc đối trừ:                        60.000.000
Lãi đối trừ:                           325.479
Phí còn nợ đối trừ:                   2.400.000
Tổng đối trừ:                       62.725.479
Phải trả sau đối trừ:             1.137.274.521
```

Bản ghi `DSET-807-1` được chốt cùng việc tạo khoản phải trả vào ngày 05/12 sau kiểm tra lại biến động. Sổ gốc, lãi và phí đều được giảm đúng cấu phần, không chỉ thay tổng nợ hiển thị. Ngày này không tạo thêm bốn ngày lãi vì quy tắc giả lập đã dừng tại mốc sự kiện.

| Người có quyền nhận | Cách phân bổ | Số phải trả |
|---|---|---:|
| Hạnh | 70% × 1.137.274.521, làm tròn đến đồng | 796.092.165 |
| Khoa | Phần còn lại để tổng khớp tuyệt đối | 341.182.356 |
| Tổng | | **1.137.274.521** |

Có thể phân tích 70/30 để giải thích kết quả, nhưng không tách lại khoản nợ thành hai khoản tạm ứng đứng tên người hưởng. Giao dịch giảm nợ vẫn gắn với nghĩa vụ hợp đồng ban đầu.

### 9.4. Thanh toán mất phản hồi rồi chuyển lại

| Mốc | Đối trừ nợ đã chốt | Tiền trả ròng | Tiền còn phải thanh toán | Điều cần hiểu |
|---|---:|---:|---:|---|
| 05/12 chốt quyết định | 62.725.479 | 0 | 1.137.274.521 | Nợ đã giảm theo giao dịch nội bộ; người hưởng chưa nhận tiền |
| 06/12 Hạnh nhận thành công, lệnh Khoa mất phản hồi | 62.725.479 | 796.092.165 | 341.182.356 | Phần của Khoa đang được giữ cho lệnh đang xác minh |
| 08/12 xác minh lệnh Khoa bị từ chối, chưa có tiền đến | 62.725.479 | 796.092.165 | 341.182.356 | Giải phóng lệnh cũ theo kết quả cuối, không trừ nợ lại |
| 10/12 lệnh thay thế cho Khoa thành công | 62.725.479 | 1.137.274.521 | 0 | Chỉ đóng khi đối chiếu đủ các sổ |

Mỗi dòng đều thỏa:

```text
62.725.479 + tiền trả ròng + tiền còn phải thanh toán = 1.200.000.000
```

Lệnh thay thế chỉ dùng khoản phải trả cho Khoa đã có. Không chạy lại toàn bộ công thức “quyền lợi trừ tổng nợ” trên dữ liệu lịch sử, không gọi lại `DSET-807-1` như một đối trừ mới, không chia tiếp 70/30 lên phần của Khoa.

### 9.5. Ba quyết định thiết kế và lý do

1. **Giữ giá trị gộp và các cấu phần đối trừ thay vì chỉ lưu ròng.** Nhờ vậy, người duyệt chứng minh được không trừ lãi đã trả và không lấy 1,137 tỷ thay cho quyền lợi 1,2 tỷ ở báo cáo quyền lợi.
2. **Đối trừ một lần ở cấp quyết định, sau đó quản lý khoản phải trả theo người.** Cách này tránh người nhận sau bị tính lại nợ hoặc phải gánh chênh lệch vì một lệnh chi trước đã hoàn tất.
3. **Tách ngày dừng lãi khỏi ngày xử lý và trạng thái tiền.** Việc thanh toán của Khoa trễ hoặc bị từ chối không được tự động tạo thêm lãi tạm ứng trong ca; lãi do chậm trả, nếu phát sinh, là một nghĩa vụ khác cần xét riêng.

### 9.6. Ba nhánh ngoại lệ độc lập

Các nhánh dưới đây **thay thế một phần dữ kiện của ca chính để luyện quyết định**, không cộng dồn với nhau.

**Nhánh A — Phí đã được trả nhưng bằng chứng đến muộn.** Trước điểm chốt 05/12, xác minh được một khoản 2.400.000 đồng có giá trị nghiệp vụ ngày 25/11, chỉ định thanh toán đúng `PHI-807-11`. Khoản này không trả gốc tạm ứng và không làm đổi lãi tháng 11. Nợ đủ đối trừ chỉ còn 60.325.479; ròng phải trả là **1.139.674.521 đồng**. Hủy đề xuất cũ, cập nhật phiên bản và duyệt lại; không vừa giữ tiền hoàn trả vừa trừ thêm phí vào quyền lợi.

**Nhánh B — Quyền lợi chỉ có 30 triệu.** Thay quyền lợi 1,2 tỷ bằng một quyền lợi khác 30.000.000, được quy tắc riêng cho dùng toàn bộ để xử lý nợ. Thứ tự giả lập là lãi, phí rồi gốc. Đối trừ lãi 325.479, phí 2.400.000 và gốc 27.274.521; tiền chuyển bằng 0; gốc còn **32.725.479 đồng**. Không tạo khoản chuyển âm và không tự xóa số gốc này. Hướng xử lý phần nợ còn phải được xác nhận theo điều kiện của quyền lợi thay thế.

**Nhánh C — Một nghĩa vụ đã được khấu trừ ở đầu vào.** Dịch vụ quyền lợi cung cấp 1.197.600.000, kèm bằng chứng đã phản ánh phí 2.400.000 trong kết quả. Không lấy số đó rồi trừ tiếp cả 62.725.479. Phải thống nhất lại giao diện: hoặc lấy gộp 1,2 tỷ và đối trừ đầy đủ; hoặc dùng đầu vào đã trừ phí và chỉ xử lý 60.325.479 còn chưa phản ánh. Cả hai cách, nếu lưu đủ liên kết và không đếm lặp, đều cho ròng **1.137.274.521 đồng**.

## 10. Hồ sơ bổ sung và hạn mức dùng chung: số chuyển khoản không đo mức sử dụng quyền lợi

Xét **một ca độc lập**, không cộng vào khoản tử vong của `HD-807`. Hợp đồng giả lập `HD-SK-808` có quyền lợi sức khỏe với hạn mức năm 100 triệu, khấu trừ 2 triệu cho mỗi đợt điều trị. C1 có cùng đợt điều trị khi bổ sung chứng từ; C2 là đợt khác. Các số chi phí dưới đây đã được xác nhận thuộc phạm vi.

| Bước | C1 | C2 | Hạn mức năm đã dùng |
|---|---:|---:|---:|
| C1 lần đầu: chi phí 34 triệu trừ khấu trừ 2 | 32 triệu | 0 | 32 triệu |
| C1 bổ sung: tổng chi phí của cùng đợt tăng thành 50 triệu | Tổng quyền lợi C1 là 48 triệu; phát sinh thêm 16 triệu | 0 | Sau chốt C1 bổ sung: 48 triệu |
| Xét C2: chi phí 70 triệu trừ khấu trừ 2 | 48 triệu | Kết quả trước hạn mức là 68 triệu nhưng chỉ còn 52 triệu | 100 triệu |

Không áp mức khấu trừ 2 triệu lần thứ hai cho phần bổ sung C1. Cũng không tính hồ sơ bổ sung thành một quyền lợi 48 triệu mới bên cạnh 32 triệu đã chi.

Giả định riêng của `HD-SK-808`: có khoản nợ đủ điều kiện 5 triệu được phép đối trừ từ C2; nợ này không thuộc `HD-807` và chưa được xử lý nơi khác. Khi đó:

```text
Quyền lợi được ghi nhận cho C2 theo hạn mức: 52.000.000
Đối trừ nợ hợp lệ:                          5.000.000
Tiền phải chuyển cho người hưởng C2:       47.000.000
Hạn mức C2 sử dụng:                        52.000.000
Hạn mức năm đã dùng:                      100.000.000
```

Sai lầm là cho rằng chỉ chuyển 47 triệu nên quỹ năm còn 5 triệu. Năm triệu đó đã thực hiện một phần quyền lợi bằng đối trừ nợ, không còn để chi cho một hồ sơ khác.

Nếu C1 bổ sung và C2 cùng xử lý khi quỹ còn 68 triệu, phải quản lý phần cam kết/giữ quyền của cả hai tại điểm chốt. Không để C1 dùng 16 triệu và C2 dùng 68 triệu rồi mới phát hiện tổng vượt quỹ. Thứ tự và cách ưu tiên phải theo quy tắc được duyệt, không tùy người mở màn hình trước.

Khi một phụ lục thay đổi hạn mức có hiệu lực giữa năm, phải dùng phiên bản áp dụng tại sự kiện theo quy tắc sản phẩm, cùng lịch sử sử dụng liên tục tương ứng. Không chọn bản mới nhất tại ngày nhận hóa đơn bổ sung hoặc tạo lại 100 triệu chỉ vì có số phiên bản mới.

## 11. Các ngoại lệ cần mô tả trước khi vận hành

### 11.1. Hai hồ sơ cùng dùng một khoản nợ

Cả A và B đều đọc nợ 10 triệu. A giữ quyền đối trừ 8 triệu, B đề nghị 7 triệu. Nếu cả hai được duyệt và chốt mà không kiểm tra lại, khách bị giảm quyền lợi 15 triệu cho nghĩa vụ chỉ 10 triệu.

Đặc tả phải kiểm tra tổng phần đã xử lý và phần cam kết hợp lệ theo từng khoản nợ. Nếu A chốt trước 8 triệu, B chỉ còn cơ sở tối đa 2 triệu, nếu B vẫn được phép dùng. Phần tiền ròng và thông báo của B phải được tính lại, không giữ báo giá cũ.

### 11.2. Khách trả sau khi nợ đã được tất toán bằng đối trừ

Khoản tiền bên ngoài đến sau không làm sổ nợ âm. Xác minh ngày giá trị, kết quả đối trừ và mục đích khoản tiền. Nếu đúng là thanh toán trùng, tạo khoản tiền chờ xử lý/hoàn theo thẩm quyền và chỉ dẫn, có liên kết đến giao dịch gốc.

Không sửa lịch sử như thể đối trừ chưa từng xảy ra khi người hưởng đã được quyết định và nhận phần ròng. Nếu cần điều chỉnh thì lập quyết định và giao dịch bổ sung phù hợp, cho biết tiền phải trả thêm cho ai và khoản khách đã gửi thuộc ai.

### 11.3. Hoàn trả có ngày giá trị trước mốc chốt nhưng hạch toán sau

Đây không chỉ là một khoản tiền đến muộn. Nó có thể thay đổi gốc chịu lãi của một giai đoạn trước. Cần xác minh căn cứ ngày giá trị, tính lại từ đoạn bị tác động, giữ phiên bản cũ và lý do hiệu chỉnh.

Không tự lấy ngày người dùng nhập chứng từ làm ngày giảm gốc, cũng không nhận một ngày hồi tố không có bằng chứng. Nếu phần quyền lợi đã chi, chuyển sang quy trình điều chỉnh chứ không xóa quyết định cũ.

### 11.4. Lãi suất thay đổi sau khi đã lập báo giá

Một báo giá có mốc hiệu lực không đảm bảo kết quả còn đúng tại lần chốt sau đó. Kiểm tra quy tắc chốt và loại sản phẩm: có trường hợp cần tính lại, có trường hợp mốc nợ đã cố định nên không đổi. Không sửa mọi quyết định lịch sử theo lãi suất mới.

Giao diện nên thể hiện “ước tính tại”, “mốc dừng theo quy tắc”, “hạn dùng đề xuất” và lý do tính lại. Không chỉ đổi số mà giữ nguyên chữ “đã duyệt”.

### 11.5. Khiếu nại một dòng nợ nhưng quyền lợi có phần đã rõ

Lưu dòng tranh chấp, căn cứ chưa đủ, người xử lý và phần tiền ảnh hưởng. Xem xét khả năng xử lý phần độc lập theo thẩm quyền, điều khoản và thời hạn áp dụng. Không tự giải phóng mọi tiền; cũng không giữ vô thời hạn toàn bộ quyền lợi chỉ vì một dòng vài trăm nghìn chưa đối chiếu.

### 11.6. Tiền quay lại sau khi từng được ghi nhận thành công

Phân biệt thông báo kỹ thuật đảo với tiền thực quay lại. Khi tiền đã về lại doanh nghiệp có bằng chứng, giảm số trả ròng, tăng phần còn phải trả đúng người. Giữ lịch sử thành công và hoàn trả, không đổi dấu vết gốc thành “chưa từng gửi”.

Việc khôi phục khoản phải trả không tự khôi phục nợ gốc đã đối trừ. Nếu người nhận thay đổi tài khoản, xác minh kênh và thẩm quyền riêng, không coi một email trong phiếu tra soát là đủ để đổi người hưởng.

## 12. Thông báo và bàn giao: giải thích số ròng mà không che khuất quyền lợi

Một thông báo tốt cho ca chính có thể viết theo cấu trúc:

> Quyền lợi được xác định cho sự kiện của hợp đồng HD-807 là 1.200.000.000 đồng. Theo phương án đã được xác nhận, tổng 62.725.479 đồng được dùng để xử lý các nghĩa vụ còn lại của hợp đồng, gồm gốc tạm ứng 60.000.000 đồng, lãi 325.479 đồng tính đến mốc quy định và phí còn nợ 2.400.000 đồng. Tổng còn phải thanh toán cho những người có quyền nhận là 1.137.274.521 đồng; phần dành cho bà Hạnh là 796.092.165 đồng theo tỷ lệ áp dụng. Trạng thái thanh toán của phần này được thông báo riêng theo kết quả đối soát.

Đây là **mẫu giả lập** về cấu trúc, không phải thông báo thật gửi khách. Khi dùng trong nghiệp vụ, phạm vi số liệu và người được nhận thông báo phải qua kiểm tra quyền truy cập, cách giải thích được phê duyệt và yêu cầu bảo mật.

Gói bàn giao nên trả lời được:

- Quyền lợi nào, sự kiện nào và phiên bản nào tạo ra giá trị gộp?
- Người có quyền nhận và người nhận thay đã được xác minh thế nào?
- Từng khoản nợ đến từ đâu, dừng lãi khi nào, đã phản ánh khoản hoàn trả nào?
- Dòng nào không được đối trừ hoặc còn tranh chấp; ai xử lý, hạn xem lại?
- Giao dịch đối trừ nào đã chốt; nó giảm gốc, lãi, nghĩa vụ khác bao nhiêu?
- Phải trả theo người bao nhiêu; lệnh nào thành công, đang chờ hoặc tiền quay lại?
- Hồ sơ bổ sung hoặc hồ sơ khác có sử dụng cùng nợ, cùng nguồn hoặc cùng hạn mức không?
- Điều gì cho phép đóng phần quyết định, phần nợ và phần chi tiền; phần nào còn mở?

Báo cáo quản trị cũng cần tách các chỉ tiêu. “Tổng quyền lợi được giải quyết”, “tổng nợ đối trừ”, “tổng tiền chuyển ròng” và “nghĩa vụ tiền chưa hoàn tất” có ý nghĩa khác nhau. Không dùng tiền chuyển ròng để làm nhỏ số quyền lợi đã xác nhận, rồi dùng số liệu đó kết luận sản phẩm còn nhiều hạn mức chưa dùng.

## 13. Tiêu chí nghiệm thu minh họa

Các tiêu chí dưới đây áp dụng cho quy tắc giả lập của bài; sản phẩm thật phải điều chỉnh tham số và căn cứ tương ứng.

**AC1 — Đúng phạm vi nợ**
- Given: hợp đồng A có nợ tạm ứng 10 triệu; cùng bên mua có hợp đồng B.
- When: chi một quyền lợi của B mà không có căn cứ đối trừ chéo.
- Then: không tự đưa nợ A vào B; lưu kết quả kiểm tra và tuyến xác minh nếu có đề nghị ngoại lệ.

**AC2 — Không dùng khoản chưa giải ngân**
- Given: tạm ứng 20 triệu được duyệt nhưng lệnh giải ngân chưa rõ kết quả cuối.
- When: tính nợ để đối trừ.
- Then: không mặc định toàn bộ 20 triệu là gốc đã phát sinh; xác minh giao dịch và tách phần chưa rõ.

**AC3 — Hoàn trả làm giảm đúng cấu phần**
- Given: hoàn trả 20.842.959 ngày 01/11 trong ca chính đã được xác minh.
- When: lập ảnh nợ sau phân bổ.
- Then: lãi cũ 842.959 bằng 0, gốc còn 60 triệu; không tính lãi tháng 11 trên 80 triệu.

**AC4 — Lãi theo từng phân đoạn**
- Given: hai mức lãi suất và cơ sở ngày của ca chính.
- When: tái lập lãi đến trước ngày 01/11.
- Then: hai đoạn lần lượt là 394.521 và 448.438; tổng 842.959, kèm dữ liệu ngày và làm tròn.

**AC5 — Đúng mốc dừng lãi**
- Given: ca chính dừng lãi tại mốc sự kiện 01/12.
- When: duyệt ngày 05/12 và chuyển lại cho Khoa ngày 10/12.
- Then: lãi tạm ứng vẫn là 325.479 cho đoạn cuối; các nghĩa vụ lãi do chậm chi nếu có được xét riêng, không gộp tự động.

**AC6 — Không trừ lại phần đầu vào đã phản ánh**
- Given: đầu vào 1.197.600.000 đã phản ánh phí 2.400.000 có liên kết nguồn.
- When: tính phần nợ chưa phản ánh của ca chính.
- Then: chỉ xử lý thêm 60.325.479, hoặc chuyển về gộp để tính thống nhất; ròng không bị trừ phí lần hai.

**AC7 — Chốt nhất quán các sổ**
- Given: quyết định được duyệt nhưng lần gọi chốt mất phản hồi.
- When: vận hành thử lại cùng mã quyết định và phiên bản.
- Then: tra cứu kết quả đã có; không tạo hai lần giảm nợ hoặc hai nghĩa vụ chi cho cùng phần quyền lợi.

**AC8 — Hai hồ sơ không dùng quá nợ**
- Given: nợ 10 triệu; A giữ quyền 8 triệu; B đề nghị 7 triệu.
- When: A chốt 8 triệu.
- Then: B kiểm tra lại và chỉ còn tối đa 2 triệu đủ cơ sở, nếu điều khoản cho phép; phương án ròng của B phải được cập nhật trước cam kết.

**AC9 — Chia ròng khớp tổng**
- Given: ròng 1.137.274.521 và tỷ lệ 70/30 theo ca chính.
- When: tạo khoản phải trả.
- Then: Hạnh 796.092.165, Khoa 341.182.356; tổng khớp chính xác và không đổi tỷ lệ để xử lý chênh làm tròn tùy ý.

**AC10 — Lệnh thay thế không đối trừ lần nữa**
- Given: `DSET-807-1` đã chốt; lệnh của Khoa bị từ chối xác định.
- When: gửi lệnh thay thế sau xác minh.
- Then: chỉ dùng khoản phải trả 341.182.356 của Khoa; không khôi phục hoặc trừ thêm nợ đã tất toán.

**AC11 — Không có tiền chi âm**
- Given: quyền lợi thay thế 30 triệu, nợ 62.725.479 và thứ tự xử lý của nhánh B.
- When: chốt phương án.
- Then: đối trừ 30 triệu, tiền chuyển 0, gốc còn 32.725.479; việc xử lý phần còn lại được tách riêng.

**AC12 — Bổ sung không làm mới quyền lợi và nợ**
- Given: C1 đã có 32 triệu, hồ sơ bổ sung nâng tổng được hưởng lên 48 triệu.
- When: xét bổ sung.
- Then: chỉ thêm 16 triệu, không khấu trừ quyền lợi lần hai và không dùng lại nợ đã đối trừ ở quyết định trước.

**AC13 — Hạn mức theo gộp quyền lợi, không theo tiền ròng**
- Given: C2 được 52 triệu, đối trừ hợp lệ 5 triệu, chuyển tiền 47 triệu.
- When: cập nhật quỹ của `HD-SK-808`.
- Then: ghi sử dụng 52 triệu cho C2, tổng quỹ năm đã dùng 100 triệu; không tạo lại 5 triệu khả dụng.

**AC14 — Hoàn trả đến muộn trước cam kết**
- Given: trước điểm chốt xác minh được phí 2.400.000 đã thanh toán đúng khoản và đúng ngày của nhánh A.
- When: kiểm tra ảnh nợ cuối.
- Then: hủy đề xuất cũ, bỏ khoản phí khỏi nợ được đối trừ, duyệt phiên bản mới và không giữ đồng thời quyền xử lý theo cả hai phiên bản.

## 14. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa cụ thể |
|---|---|---|
| Lấy tổng tạm ứng lịch sử làm gốc hiện tại | Tiền đã trả gốc vẫn tiếp tục sinh lãi và bị trừ tiếp | Tái lập theo từng khoản giải ngân và sự kiện giảm gốc; đối chiếu với phân bổ hoàn trả |
| Gộp lãi vào gốc mặc định | Tạo lãi trên lãi không có căn cứ | Ghi phương pháp, thời điểm vốn hóa nếu được phép; giữ riêng gốc/lãi khi chưa có điều kiện đó |
| Dùng lãi suất đang niêm yết cho cả quá khứ | Sai các đoạn trước ngày đổi lãi | Giữ lịch sử mốc áp dụng và tính từng đoạn theo quy tắc sản phẩm |
| Tiếp tục tính lãi nợ đến ngày ngân hàng chuyển xong trong mọi trường hợp | Người hưởng gánh thêm lãi dù điều khoản có mốc dừng khác | Xác nhận riêng mốc nợ; tách lãi chậm chi khỏi lãi tạm ứng |
| Trừ nợ vào số đầu vào vốn đã ròng | Một nghĩa vụ bị thu hai lần | Bắt buộc cấu phần đã phản ánh và mã nguồn; thống nhất giao diện gộp/ròng |
| Trừ nợ của mọi hợp đồng cùng khách hàng | Xâm phạm phạm vi quyền lợi và quyền người hưởng | Ma trận theo hợp đồng/loại quyền lợi/căn cứ, không nối chỉ bằng mã khách |
| Chia tiền trước rồi dồn nợ cho người nhận sau | Thay đổi phân bổ người hưởng vì thứ tự vận hành | Chốt quy tắc phân bổ có căn cứ trước khi tạo các khoản phải trả |
| Coi lệnh gửi thành công là người nhận đã có tiền | Đóng hồ sơ trong khi tiền chờ hoặc quay lại | Dùng bằng chứng cuối và theo dõi khoản phải trả còn lại, liên kết lệnh thay thế |
| Chi lại bằng cách chạy lại cả công thức quyền lợi trừ nợ | Đối trừ lặp hoặc chia sai phần còn lại | Chi thay thế từ khoản phải trả đã chốt, giữ mã đối trừ gốc |
| Lấy tiền ròng để cập nhật hạn mức | Quỹ còn dư giả và các hồ sơ sau được chi quá giới hạn | Cập nhật mức sử dụng từ quyền lợi được ghi nhận trước đối trừ nợ |
| Cộng giữ quyền vào tổng nợ hoặc xóa giữ quyền khi timeout | Tăng nợ giả hoặc cho phép hai hồ sơ cùng dùng nghĩa vụ | Tách số dư/giữ quyền/đã chốt; xác minh kết quả trước giải phóng |
| Sửa số dư cũ để che khoản hoàn trả đến muộn | Mất khả năng giải thích với người hưởng và kiểm toán | Tạo điều chỉnh có liên kết, nêu ngày giá trị, phiên bản và ảnh hưởng gốc/lãi/chi |
| Chuyển khoản phải trả âm sang một lệnh thu tự động | Phát sinh thu ngoài phạm vi được cho phép | Chặn tiền âm; tách dư nợ và quy trình xử lý riêng có thẩm quyền |
| Để dòng nợ tranh chấp giữ cả hồ sơ không có thời hạn | Chậm chi và không ai chịu trách nhiệm xử lý | Tách khoản ảnh hưởng, người xử lý, hạn xem lại và phần độc lập có thể tiếp tục theo căn cứ |

## 15. Bài thực hành

Các bài dưới đây độc lập với nhau và với ca chính. Mỗi bài dùng đúng quy tắc được nêu, không nhập lãi, nợ hoặc hạn mức từ bài khác.

### Bài 1 — Hoàn trả giữa kỳ và lãi còn lại

**Dữ kiện:** Tạm ứng 36.500.000 đồng, lãi đơn 8%/năm, cơ sở 365 ngày. Sau đúng 25 ngày, khách trả đủ lãi 25 ngày và trả 6.500.000 đồng gốc. Sau đó có thêm 10 ngày đến mốc dừng; không có nợ khác. Quyền lợi trước đối trừ là 90.000.000 đồng. Làm tròn từng đoạn đến đồng.

**Yêu cầu:** Tính số khách đã hoàn trả, gốc/lãi ở mốc dừng, tổng đối trừ và tiền còn phải thanh toán. Nêu một kiểm tra để không trừ lại lãi đã trả.

<details>
<summary>Gợi ý đối chiếu bài 1</summary>

Lãi đoạn đầu là 36.500.000 × 8% × 25 / 365 = **200.000 đồng**. Khoản hoàn trả bằng 6.500.000 + 200.000 = **6.700.000 đồng**. Gốc còn 30.000.000, lãi ngay sau hoàn trả bằng 0.

Lãi 10 ngày sau là 30.000.000 × 8% × 10 / 365 = 65.753,424... → **65.753 đồng**. Tổng nợ đủ điều kiện là **30.065.753 đồng**, tiền còn phải trả **59.934.247 đồng**.

Bản ghi phân bổ 6,7 triệu phải cho thấy 200.000 vào lãi và 6,5 triệu vào gốc. Ảnh nợ tại điểm chi chỉ có lãi 65.753, không cộng lại 200.000. Tổng kiểm tra: 30.065.753 + 59.934.247 = 90.000.000.

</details>

### Bài 2 — Đầu vào đã phản ánh một khoản nợ

**Dữ kiện:** Quyền lợi gộp theo quyết định là 200.000.000 đồng. Nợ gốc 18.000.000, lãi 900.000, phí còn nợ 1.100.000; tất cả được phép xử lý. Dịch vụ nguồn trả về 198.900.000 và cấu phần xác nhận đã trừ phí 1.100.000. Chưa có đối trừ gốc/lãi hoặc thanh toán nào.

**Yêu cầu:** Tính số còn cần đối trừ trên đầu vào đó và số phải trả. Đề xuất cách lưu để báo cáo vẫn khớp quyền lợi gộp. Nêu kết quả sai nếu tiếp tục trừ toàn bộ 20 triệu nợ.

<details>
<summary>Gợi ý đối chiếu bài 2</summary>

Nợ tổng cộng là 18.000.000 + 900.000 + 1.100.000 = **20.000.000 đồng**; nhưng phí 1.100.000 đã phản ánh. Trên đầu vào 198.900.000 chỉ xử lý thêm **18.900.000 đồng**, số phải trả **180.000.000 đồng**.

Lưu quyền lợi gộp 200 triệu, phí đã phản ánh 1,1 triệu với mã nguồn, đối trừ gốc/lãi 18,9 triệu và khoản phải trả 180 triệu. Tổng thực hiện quyền lợi là 20 triệu đối trừ cộng 180 triệu tiền, không chỉ 198,9 triệu.

Nếu lấy 198.900.000 trừ tiếp 20.000.000, hệ thống chỉ trả 178.900.000, thiếu đúng **1.100.000 đồng** vì đếm lặp phí. Không được sửa bằng cách xóa khoản phí khỏi sổ nợ mà không giữ liên kết nguồn đã xử lý nó.

</details>

### Bài 3 — Hai hồ sơ và một khoản trả nợ đang tới

**Dữ kiện:** Một nghĩa vụ còn 12.000.000 đồng. Hồ sơ A đề nghị đối trừ 8.000.000, hồ sơ B đề nghị 7.000.000. Một khoản khách trả 3.000.000 đã được xác minh và chốt vào nghĩa vụ trước khi A và B cam kết. A được chốt trước. Không có lãi hoặc khoản nợ khác; cả hai hồ sơ đều có quyền lợi đủ lớn và được phép đối trừ.

**Yêu cầu:** Tính tổng nợ còn có thể xử lý và phần tối đa cho A/B theo thứ tự đã cho. Nêu cách xử lý đề xuất cũ của B và điều phải tra cứu nếu lời gọi chốt A mất phản hồi.

<details>
<summary>Gợi ý đối chiếu bài 3</summary>

Sau hoàn trả, nợ thực còn **9.000.000 đồng**. A chốt 8.000.000, B chỉ còn tối đa **1.000.000 đồng**. Tổng giảm nghĩa vụ: 3 triệu hoàn trả + 8 triệu A + 1 triệu B = 12 triệu.

B phải tính lại tiền ròng và duyệt lại theo quy trình; không được giữ đối trừ 7 triệu vì ảnh nợ cũ từng có 12 triệu. Đề xuất và giữ quyền cũ cần được thay thế có liên kết, tránh cả bản cũ và mới cùng cam kết.

Nếu chốt A mất phản hồi, tra cứu mã giao dịch và phiên bản quyết định để biết 8 triệu đã có hiệu lực hay chưa. Không mặc định thất bại rồi cấp toàn bộ 9 triệu cho B hoặc gửi A thêm lần nữa như giao dịch mới.

</details>

### Bài 4 — Tiền quay lại không làm sống lại nợ đã đối trừ

**Dữ kiện:** Quyền lợi gộp 120.000.000 đồng; đối trừ nợ hợp lệ 15.000.000 đã chốt một lần. Phần ròng 105.000.000 chia cho An 60%, Bình 40%. An nhận thành công; Bình có kết quả chi thành công ban đầu nhưng toàn bộ tiền của Bình thực quay lại, đã có bằng chứng. Chưa có lệnh thay thế.

**Yêu cầu:** Tính phần từng người, tiền trả ròng hiện tại, nghĩa vụ chưa thanh toán và dư nợ của khoản đã tất toán. Nêu giá trị lệnh thay thế cho Bình và phương trình đối chiếu.

<details>
<summary>Gợi ý đối chiếu bài 4</summary>

An được **63.000.000 đồng**, Bình **42.000.000 đồng**. Sau khi tiền của Bình thực quay lại, tiền trả ròng còn 63 triệu và nghĩa vụ chưa thanh toán cho Bình là 42 triệu. Khoản nợ 15 triệu đã đối trừ vẫn bằng **0**, trừ khi có một quyết định đảo toàn bộ riêng có căn cứ; dữ kiện không có quyết định đó.

Lệnh thay thế của Bình là **42 triệu**, sau khi xác minh người/tài khoản nhận và điều kiện chi. Không trừ thêm 15 triệu, không chia 60/40 lần nữa.

Đối chiếu: 15.000.000 + 63.000.000 + 42.000.000 = 120.000.000. Sau lệnh thay thế thành công, tiền trả ròng 105 triệu, nghĩa vụ chưa thanh toán 0; tổng vẫn khớp quyền lợi gộp.

</details>

### Bài 5 — Bổ sung chứng từ, mức khấu trừ và nợ chỉ được dùng một lần

**Dữ kiện:** Sản phẩm giả lập có hạn mức năm 80 triệu, khấu trừ 1 triệu mỗi đợt. C1 lần đầu có chi phí hợp lệ 21 triệu, đã ghi nhận quyền lợi 20 triệu, trong đó đối trừ nợ 3 triệu và chuyển 17 triệu. Chứng từ bổ sung của cùng đợt nâng tổng chi phí C1 lên 31 triệu. C2 là đợt khác, chi phí hợp lệ 61 triệu. Không có nợ mới hoặc quyền lợi khác. Theo thứ tự được duyệt, chốt bổ sung C1 trước C2.

**Yêu cầu:** Tính tổng C1, phần bổ sung, quyền lợi C2 và số tiền phải chuyển cho từng lần mới. Xác định hạn mức đã dùng sau cùng và lỗi nếu lặp đối trừ nợ 3 triệu ở C1 bổ sung.

<details>
<summary>Gợi ý đối chiếu bài 5</summary>

Tổng C1 sau bổ sung = 31 − 1 = **30 triệu**. Đã ghi nhận 20 triệu nên chỉ thêm **10 triệu**; không khấu trừ thêm 1 triệu cho hồ sơ bổ sung. Nợ 3 triệu đã hết từ lần đầu, vì vậy cả 10 triệu mới là tiền phải trả nếu không có khoản khác.

C2 sau khấu trừ đợt riêng = 61 − 1 = 60 triệu, nhưng quỹ còn 80 − 30 = **50 triệu**. Quyền lợi C2 là 50 triệu, tiền phải chuyển 50 triệu. Quỹ năm đã dùng 30 + 50 = **80 triệu**.

Đối chiếu toàn ca: quyền lợi gộp 80 triệu = nợ đã đối trừ 3 triệu + tiền lần đầu 17 triệu + tiền bổ sung 10 triệu + tiền C2 50 triệu. Trừ nợ thêm 3 triệu ở phần bổ sung sẽ làm khách nhận thiếu và tạo tổng thu hồi nợ 6 triệu cho nghĩa vụ chỉ 3 triệu. Không được bù bằng cách cho quỹ năm còn dư 3 triệu: đó là hai sai sót khác nhau.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao không thể lấy số quyền lợi trên màn hình rồi trừ mọi dòng công nợ cùng mã khách hàng?
2. Khoản tạm ứng được chấp thuận nhưng chưa rõ kết quả giải ngân có khác nợ gốc thực tế không?
3. Cần những mốc nào để tính lãi khi có hoàn trả giữa kỳ và thay đổi lãi suất?
4. Lãi tạm ứng và lãi do doanh nghiệp chậm chi có cùng chủ thể và chiều nghĩa vụ không?
5. Khi một người hưởng nhận tiền sau người khác, vì sao không tính lại nợ cho riêng phần còn lại?
6. Giao dịch đối trừ đã chốt nhưng lệnh chuyển khoản bị trả về thì những sổ nào thay đổi?
7. Hồ sơ bổ sung làm quyền lợi tăng thêm, có được dùng lại khoản nợ đã đối trừ trước đó không?
8. Nếu C2 được ghi nhận 52 triệu và chuyển 47 triệu sau đối trừ, mức sử dụng hạn mức là bao nhiêu?

<details>
<summary>Đối chiếu tự kiểm tra</summary>

1. Phải có căn cứ theo hợp đồng, loại quyền lợi, người có nghĩa vụ và phiên bản; cùng khách không tự cho phép đối trừ chéo. Cần biết đầu vào đã phản ánh khoản nào.
2. Có. Trạng thái duyệt không chứng minh tiền đã giải ngân; cần xác minh kết quả và ngày tác động trước khi coi là gốc phát sinh.
3. Cần ngày bắt đầu, các mốc lãi suất, ngày giá trị hoàn trả, phân bổ vào gốc/lãi, mốc dừng và quy tắc ngày/làm tròn. Ngày nhập liệu cần lưu riêng.
4. Không. Lãi tạm ứng là nghĩa vụ theo tạm ứng của bên mua; lãi chậm chi là nghĩa vụ của doanh nghiệp theo căn cứ áp dụng. Không bù lẫn bằng một trường lãi chung.
5. Nợ đã được xử lý ở cấp quyết định; các khoản theo người là nghĩa vụ tiền còn lại. Tính lại có thể đối trừ lặp hoặc phân bổ không đúng tỷ lệ/căn cứ.
6. Tiền trả ròng giảm khi thực quay lại, khoản còn phải trả tăng theo đúng người; nợ đã đối trừ không tự khôi phục. Cần giữ liên kết lệnh cũ và thay thế.
7. Không. Xác định phần quyền lợi tăng thêm và phần nợ thực còn lại. Không đưa cả nợ lịch sử vào quyết định mới.
8. Là 52 triệu. Năm triệu đã thực hiện quyền lợi bằng đối trừ; không phải phần quỹ chưa dùng.

</details>

## 17. Checklist nghiệm thu

- [ ] Đã xác định đúng hợp đồng, loại quyền lợi, sự kiện và phiên bản áp dụng tại mốc liên quan.
- [ ] Đã phân biệt bên mua, người được bảo hiểm, người hưởng và người nhận thay.
- [ ] Có căn cứ cho từng loại nợ được đối trừ từ đúng loại quyền lợi, không chỉ cùng mã khách.
- [ ] Tạm ứng được tính thành gốc chỉ khi có bằng chứng phát sinh hợp lệ.
- [ ] Các khoản hoàn trả được xác minh nguồn, chỉ dẫn, ngày giá trị và phân bổ cấu phần.
- [ ] Gốc, lãi và nghĩa vụ khác có số dư riêng, không mặc định vốn hóa lãi.
- [ ] Lãi suất được quản lý theo loại và giai đoạn áp dụng, không dùng một mức hiện tại cho quá khứ.
- [ ] Quy ước ngày, mốc dừng tính và cách làm tròn đã được ghi rõ.
- [ ] Đầu vào quyền lợi thể hiện phần nợ/phí đã phản ánh để tránh trừ hai lần.
- [ ] Giá trị gộp, từng đối trừ và số phải trả sau đối trừ đều có thể tái lập.
- [ ] Không có lệnh chi âm; phần nợ chưa xử lý được đưa sang luồng riêng có căn cứ.
- [ ] Giữ quyền và cam kết được kiểm tra lại khi có giao dịch đồng thời hoặc biến động nợ.
- [ ] Chốt đối trừ và tạo khoản phải trả không để lại trạng thái cuối bất nhất giữa các sổ.
- [ ] Mã quyết định/phiên bản giúp phát hiện thử lại và ngăn đối trừ trùng.
- [ ] Cách chia theo người có quyền nhận và quy tắc chênh lệch làm tròn đã được duyệt.
- [ ] Chi thay thế, mất phản hồi và tiền quay lại không tự trừ hoặc khôi phục nợ lần nữa.
- [ ] Hồ sơ bổ sung và hồ sơ trùng dùng kết quả lũy kế, không tạo lại quyền lợi hoặc khoản nợ.
- [ ] Mức sử dụng hạn mức lấy từ quyền lợi được ghi nhận, không từ tiền chuyển ròng.
- [ ] Thông báo, quyền truy cập, tranh chấp và thời hạn xử lý được chỉ rõ theo phần việc.
- [ ] Chỉ đóng khi quyền lợi, nợ, khoản phải trả và tiền đều đối chiếu được; phần còn mở có người nhận bàn giao.

## 18. Kết luận

Đối trừ khi chi trả chỉ an toàn khi chứng minh được **đúng nghĩa vụ, đúng quyền lợi, đúng số dư và đúng một lần**. BA phải giữ được đường đi từ sự kiện bảo hiểm đến giá trị gộp, từ giải ngân và hoàn trả đến số nợ còn lại, rồi từ quyết định đối trừ đến từng khoản phải trả và kết quả tiền thực tế.

Phép trừ cuối cùng thường rất ngắn. Phần khó là không để nợ của một hợp đồng đi theo một người hưởng không có căn cứ, lãi tiếp tục chạy qua mốc đã dừng, một khoản hoàn trả bị bỏ quên, hoặc hạn mức được làm mới vì tiền ròng nhỏ hơn quyền lợi. Những kiểm soát đó phải xuất hiện trong điều kiện chốt và tiêu chí nghiệm thu, không chỉ nằm trong lời nhắc vận hành.

## 19. Tài liệu tham khảo

1. [Văn phòng Quốc hội — Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH năm 2026](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=19). Điều 31 là căn cứ phân biệt thời hạn trả tiền bảo hiểm và lãi do chậm trả; không thay điều khoản cụ thể về đối trừ nợ.
2. [Sun Life Việt Nam — Quy tắc và Điều khoản Bảo hiểm Liên kết chung Bảo An Phú, bản điều chỉnh năm 2025](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/qtdk-ul3p-bao-an-phu-from12062024-updated-2025.pdf). Xem Điều 1.30, Điều 7–9 và Điều 16.1 để đối chiếu định nghĩa nợ, người nhận theo quyền lợi và cơ chế tạm ứng/hoàn trả/khấu trừ của riêng sản phẩm này; không gán tham số giả lập của bài cho sản phẩm.
3. [Prudential Việt Nam — Thông báo lãi suất tại trang thông tin quỹ chủ hợp đồng có tham gia chia lãi](https://www.prudential.com.vn/vi/cham-soc-khach-hang/thong-tin-cac-quy-dau-tu/quy-chu-hop-dong/). Minh họa việc công bố riêng loại lãi và mốc áp dụng theo thời gian; tra đúng kỳ và điều khoản khi xử lý hợp đồng, không dùng số liệu giả lập trong bài để báo giá thực.
