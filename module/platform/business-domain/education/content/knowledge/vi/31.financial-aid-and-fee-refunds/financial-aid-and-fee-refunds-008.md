# Hoàn hoặc bảo lưu khoản thu khi sinh viên rút học phần

> **Trọng tâm bài học:** phân tích quyết định giảm nghĩa vụ, hoàn tiền và bảo lưu khoản thu cho đúng lần đăng ký bị rút, thay vì tính một tỷ lệ chung trên tổng tiền sinh viên đã nộp. **Nguyên tắc cốt lõi:** chỉ xử lý số dư đã đối soát theo từng nguồn, trong giới hạn chính sách có phiên bản của cơ sở và không để một giá trị vừa được hoàn vừa còn khả dụng để bảo lưu.

## Mục tiêu học tập

- Phân biệt kết quả rút học vụ, giảm nghĩa vụ thu, hoàn tiền và bảo lưu khoản thu.
- Xác định đúng lần đăng ký, khoản phải thu, nguồn tiền và phiên bản chính sách dùng cho một hồ sơ rút.
- Tính nghĩa vụ còn lại, số dư có thể xử lý hoặc công nợ sau điều chỉnh trong trường hợp một nguồn tiền.
- Thiết kế phương án xử lý nhiều nguồn, tách trạng thái phê duyệt khỏi trạng thái chi hoàn hoặc cấp quyền bảo lưu.
- Kiểm chứng hồ sơ sát hạn, yêu cầu trùng, giao dịch chưa rõ kết quả và sử dụng bảo lưu đồng thời bằng các điều kiện nghiệm thu cụ thể.

## 1. Phạm vi nghiệp vụ và kết quả cần phân biệt

Trong quản lý đào tạo từ tuyển sinh đến tốt nghiệp, một lần rút học phần tác động đồng thời đến kế hoạch học tập và nghĩa vụ tài chính. Bài này tập trung vào khoản thu gắn với lần đăng ký bị rút: khoản nào được điều chỉnh, phần tiền nào có thể trả lại hoặc giữ để sử dụng sau, ai có quyền quyết định và cần lưu dấu vết gì.

Ba kết quả phải được xác định riêng:

1. **Kết quả học vụ:** lần đăng ký vào một lớp học phần được rút hay vẫn còn hiệu lực.
2. **Kết quả nghĩa vụ thu:** sinh viên còn phải chịu bao nhiêu học phí, phí dịch vụ hoặc khoản thu khác sau quyết định.
3. **Kết quả xử lý số dư:** có tiền trả lại, có số dư được bảo lưu, có khoản phải trả cho nhà tài trợ, hay vẫn còn nợ.

Việc rút được chấp thuận về học vụ chưa đủ để kết luận sinh viên được nhận lại tiền. Ngược lại, bộ phận tài chính không tự hủy lần đăng ký chỉ vì đã trả một khoản tiền.

> Các tên cơ sở, phiên bản, thời hạn, tỷ lệ và số tiền trong bài là dữ liệu minh họa. Không xem đây là quy định chung của các trường hoặc quy định pháp luật đang có hiệu lực. Khi áp dụng thực tế, phải dùng chính sách được cơ sở phê duyệt cho đúng đối tượng và thời kỳ.

### Hoàn tiền khác bảo lưu khoản thu

| Kết quả | Ý nghĩa | Điều không được suy diễn |
|---|---|---|
| Giảm nghĩa vụ thu | Giảm khoản phải thu của lần đăng ký | Không bảo đảm sẽ phát sinh tiền trả lại |
| Hoàn tiền | Chi tiền từ cơ sở cho bên có quyền nhận sau khi đối chiếu | Không mặc nhiên trả toàn bộ cho người học nếu nguồn tiền thuộc nhà tài trợ |
| Bảo lưu khoản thu | Chuyển phần số dư đủ điều kiện sang một quyền sử dụng về sau | Không tự động giữ chỗ lớp, giữ mức học phí hoặc bảo lưu kết quả học tập |
| Bù trừ công nợ | Dùng số dư được phép để thanh toán nghĩa vụ khác | Không tự động được phép chỉ vì cùng mã sinh viên |
| Không điều chỉnh | Giữ nghĩa vụ thu theo chính sách | Có thể vẫn rút học phần thành công về học vụ |

“Bảo lưu khoản thu” trong bài là quyền sử dụng một giá trị tiền, với phạm vi và điều kiện cụ thể. Nó khác “bảo lưu học tập”, “bảo lưu kết quả” và “chuyển sang lớp học phần khác”.

## 2. Định danh đúng đối tượng trước khi tính tiền

### 2.1. Các đối tượng không được gộp

| Đối tượng | Ví dụ minh họa | Vai trò trong xử lý hoàn hoặc bảo lưu |
|---|---|---|
| Cơ sở đào tạo | Cơ sở A | Chủ thể ban hành chính sách và chịu trách nhiệm khoản thu |
| Học phần | HP-KT101, 3 tín chỉ | Định nghĩa nội dung học, không xác định một khoản thu duy nhất |
| Lớp học phần | LHP-KT101-01 | Đợt tổ chức giảng dạy, gắn kỳ và đơn vị tổ chức |
| Kỳ học | HK1-2027 | Xác định lịch học, đợt thu, phạm vi chính sách |
| Lần đăng ký | DK-731 | Liên kết một sinh viên với một lớp học phần tại một lần đăng ký cụ thể |
| Lần thi | THI-731-02 | Một lần tham gia đánh giá; có thể có khoản thu riêng |
| Khoản phải thu | PT-731-HP | Nghĩa vụ thu phát sinh cho DK-731 theo phiên bản giá áp dụng |
| Giao dịch thu | THU-908 | Bằng chứng tiền thực nhận và phân bổ vào các nghĩa vụ |
| Yêu cầu rút | RUT-116 | Hồ sơ xác định việc rút, thời điểm và lý do |
| Hồ sơ xử lý tài chính | XLTC-116 | Quyết định điều chỉnh, hoàn, bảo lưu và thực hiện |

Sinh viên rút DK-731 rồi đăng ký học phần HP-KT101 ở kỳ sau phải có một lần đăng ký mới. Không đổi đích của khoản thu cũ sang lần đăng ký mới để làm như chưa từng rút. Nếu chính sách cho dùng số dư bảo lưu cho lần đăng ký mới, phải ghi một lần sử dụng số dư có liên kết hai hồ sơ.

Khoản lệ phí thi lại của THI-731-02 không tự động được hoàn khi rút DK-731. Cần xác định khoản lệ phí đó còn thuộc một lần thi hợp lệ không, dịch vụ đã thực hiện chưa và chính sách nào điều chỉnh. Tránh lấy mọi khoản có chung mã học phần để hoàn cùng một tỷ lệ.

### 2.2. Khóa truy nguyên tối thiểu

Một dòng điều chỉnh cần truy được:

- Cơ sở chịu trách nhiệm, sinh viên, kỳ học, lớp học phần và lần đăng ký.
- Khoản phải thu gốc và các dòng thành phần bị tác động.
- Các giao dịch thu, nguồn tiền và phần đã phân bổ.
- Yêu cầu rút, quyết định học vụ và mốc thời gian dùng để xét.
- Phiên bản chính sách hoàn hoặc bảo lưu, phiên bản mức thu.
- Quyết định tài chính, người có thẩm quyền, kết quả thực hiện và các lần đảo điều chỉnh.

Mã sinh viên cộng mã học phần là chưa đủ: một sinh viên có thể học lại nhiều kỳ, đổi lớp hoặc có nhiều lần thi.

Khi số dư được dùng cho kỳ sau, lưu chương trình áp dụng cho khóa của người học và phiên bản quy chế học vụ tương ứng với lần đăng ký mới. Có tiền bảo lưu không chứng minh đã đạt điều kiện tiên quyết, không trùng lịch hay đã giành được suất cuối; người trong danh sách chờ chưa được coi là đăng ký thành công. Việc học lại, phúc khảo hoặc công nhận tín chỉ phải có kết quả học vụ riêng trước khi xác định khoản thu đích; một quyết định tài chính không tự sửa điểm, lần thi hoặc tín chỉ đã công nhận.

## 3. Chốt chính sách theo cơ sở và phiên bản

### 3.1. Xác định phạm vi áp dụng

Bộ quy tắc phải chỉ rõ ít nhất các chiều sau:

| Chiều xét | Câu hỏi phải trả lời |
|---|---|
| Cơ sở và đơn vị thu | Cơ sở nào ban hành và đơn vị nào đang giữ khoản tiền? |
| Chương trình, hệ đào tạo | Quy định có phân biệt chính quy, vừa học vừa làm hoặc khóa đào tạo ngắn hạn không? |
| Kỳ và đợt học | Dùng lịch chung của kỳ hay lịch riêng của lớp học phần? |
| Nhóm người học | Có điều kiện riêng theo hợp đồng đào tạo, diện hỗ trợ hoặc bên tài trợ không? |
| Loại khoản thu | Học phí, học liệu, thực hành, bảo hiểm hay lệ phí thi? |
| Nguyên nhân rút | Tự nguyện, hoàn cảnh đặc biệt, sai sót của cơ sở hay lớp bị hủy? |
| Thời điểm | Mốc tiếp nhận, thời điểm hồ sơ hợp lệ hay ngày quyết định? |
| Lựa chọn xử lý | Hoàn tiền, bảo lưu, bù trừ hoặc chỉ giảm công nợ? |

Rút tự nguyện và cơ sở hủy lớp là hai sự kiện nghiệp vụ khác nhau. Dù cùng kết quả “không học lớp này”, chúng có thể dẫn đến quyền tài chính khác nhau. Không chọn loại lý do chỉ để khớp mức hoàn mong muốn.

### 3.2. Ví dụ một phiên bản chính sách

Giả sử Cơ sở A ban hành **GHP-A-v3.2**, áp dụng cho học phí các lần đăng ký thuộc HK1-2027 của chương trình minh họa. Phiên bản được chốt cho lần đăng ký; khi xét rút dùng lịch và quy tắc của phiên bản này, trừ khi có quyết định chuyển tiếp được phê duyệt.

| Thời điểm hồ sơ rút được tiếp nhận hợp lệ | Phần nghĩa vụ học phí được giảm |
|---|---:|
| Trước mốc T0 | 100% |
| Từ T0 đến trước T1 | 60% |
| Từ T1 trở đi | 0% |
| Trường hợp ngoại lệ | Theo quyết định riêng trong thẩm quyền quy định |

Các ranh giới trên có nghĩa chính xác: tại T0 thuộc mức 60%; tại T1 thuộc mức 0%. T0 và T1 phải là thời điểm cụ thể của lớp học phần hoặc lịch được chính sách chỉ định, kèm múi giờ. “Tuần đầu”, “đến ngày cuối” hoặc chỉ một ngày không có giờ là chưa đủ để xử lý hồ sơ ở sát hạn.

Trong ví dụ này:

- Tỷ lệ áp dụng cho **nghĩa vụ học phí gốc đủ điều kiện**, không trực tiếp nhân lên mọi khoản đã thu.
- Hồ sơ được nhận hợp lệ trước T1 vẫn giữ mốc xét đó khi người duyệt xử lý sau T1.
- Hồ sơ nộp trước hạn nhưng thiếu tài liệu không tự động được tính là hợp lệ trước hạn. Chính sách phải quy định việc bổ sung và mốc có giá trị.
- Phí dịch vụ đã thực hiện, phí thi và khoản do bên thứ ba thu phải xét riêng.
- Việc được chọn bảo lưu và phạm vi dùng số dư phải được quy định riêng, không suy từ tỷ lệ giảm.

Nếu sau đó có GHP-A-v3.3, không lấy quy tắc mới tính lại mọi hồ sơ cũ. Phải lưu căn cứ chuyển tiếp nếu phiên bản mới có tác động đến đăng ký hoặc hồ sơ đã phát sinh. Cần phân biệt **ngày ký chính sách**, **khoảng thời gian có hiệu lực** và **phạm vi đăng ký chịu tác động**.

### 3.3. Xử lý thiếu căn cứ và xung đột

Khi thiếu phiên bản áp dụng, có hai văn bản xung đột hoặc lịch lớp chưa chốt, hồ sơ phải ở trạng thái chờ xác minh chính sách. Không dùng “quy định hiện tại” làm giá trị mặc định âm thầm.

Nếu được duyệt ngoại lệ, lưu quyết định, lý do, phạm vi, số tiền và người duyệt. Không sửa tỷ lệ của cả phiên bản chính sách để giải quyết một sinh viên. Người xử lý phải thấy rõ kết quả nào được tính theo quy tắc chung và phần nào đến từ ngoại lệ.

## 4. Tính nghĩa vụ trước, xác định số dư sau

### 4.1. Chuỗi tính cho một khoản học phí

Với một dòng học phí đơn giản, chưa có học bổng hoặc nguồn tài trợ, quy trình là:

1. Xác định số tiền gốc của dòng học phí.
2. Xác định phần cơ sở được phép giảm theo sự kiện rút.
3. Ghi nhận nghĩa vụ còn lại sau điều chỉnh.
4. Đối chiếu tiền đã thu thực sự, giao dịch đã hoàn, khoản đã phân bổ hoặc bảo lưu trước đó.
5. Xác định số dư có thể xử lý và người có quyền nhận.
6. Chọn hoàn, bảo lưu hoặc bù trừ trong giới hạn chính sách.

Trong ví dụ không có điều chỉnh trước đó:

```text
G = Nghĩa vụ học phí gốc đủ điều kiện
r = Tỷ lệ giảm nghĩa vụ theo chính sách
D = G × r
N = G − D

P = Tiền đã thu hợp lệ, thực nhận và đang phân bổ cho dòng học phí
Số dư sau điều chỉnh = P − N

Nếu số dư > 0: có số dư để xét xử lý, chưa tự động là tiền được hoàn
Nếu số dư = 0: hết nghĩa vụ, không phát sinh số dư
Nếu số dư < 0: còn nợ bằng trị tuyệt đối của số dư
```

Công thức trên chỉ dành cho trường hợp minh họa đã nêu. Hồ sơ thực tế có hoàn trước, phân bổ nhiều dòng, học bổng, miễn giảm, công nợ khác hoặc tín dụng bảo lưu phải được đối soát theo từng nguồn và lịch sử phát sinh. Không lấy tổng tiền thu của cả kỳ thay cho P.

Nếu đã điều chỉnh một lần, phải so sánh nghĩa vụ đích với nghĩa vụ hiện được ghi nhận để tính **phần chênh lệch cần ghi thêm**. Không áp dụng lại D lên số dư mỗi khi hồ sơ được mở lại.

### 4.2. Cùng một quyết định giảm, ba kết quả khác nhau

Giả sử học phí DK-731 là 3 tín chỉ × 1.000.000 đồng = **3.000.000 đồng**. Hồ sơ thuộc khoảng giảm 60%, nên:

- D = 1.800.000 đồng.
- N = 1.200.000 đồng.

Các hàng dưới là **ba ca độc lập**, không cộng dồn:

| Tiền đã thực thu cho dòng học phí | Nghĩa vụ sau rút | Số dư | Kết quả ban đầu |
|---:|---:|---:|---|
| 3.000.000 | 1.200.000 | 1.800.000 | Xét hoàn hoặc bảo lưu tối đa 1.800.000 |
| 2.000.000 | 1.200.000 | 800.000 | Xét hoàn hoặc bảo lưu tối đa 800.000 |
| 1.000.000 | 1.200.000 | -200.000 | Còn nợ 200.000, không có tiền hoàn |

Trong cả ba ca, quyết định giảm là 1.800.000 đồng. Chỉ ca đầu có số dư đúng bằng mức giảm đó. Nếu hệ thống luôn chi 1.800.000 đồng sau khi thấy mức giảm 60%, hai ca còn lại sẽ trả vượt số tiền thực có thể xử lý.

Nếu sinh viên đã đóng riêng 100.000 đồng phí học liệu không được giảm theo chính sách minh họa, dòng phí này giữ nguyên. Không đưa 100.000 đồng vào cơ sở nhân 60%, cũng không đưa vào P của học phí.

### 4.3. Làm tròn, chốt số và bù trừ

Chính sách cần nêu đơn vị làm tròn, làm tròn từng dòng hay cuối hồ sơ và cách xử lý phần chênh lệch. Dòng điều chỉnh phải cộng được về tổng quyết định, tổng quyết định phải khớp các phương án phân bổ.

Bù trừ khoản nợ khác là một hành động riêng. Cần biết loại nợ được bù, thứ tự ưu tiên, cơ sở có quyền bù hay cần người học đồng ý, nguồn tiền nào được sử dụng và chứng từ nào thể hiện. Không tự lấy tiền tài trợ có mục đích để trả khoản nợ cá nhân không liên quan.

Khi đã bù trừ hoặc bảo lưu một phần, phần đó không còn đồng thời sẵn sàng để chi hoàn. Số dư đang bị giữ cho một lệnh thanh toán chưa có kết quả cũng phải được thể hiện riêng để tránh chi lặp.

## 5. Bảo lưu khoản thu: tạo quyền có điều kiện, không tạo tiền mới

### 5.1. Thông tin của một khoản bảo lưu

Một khoản bảo lưu cần có:

- Mã khoản bảo lưu và hồ sơ rút tạo ra nó.
- Chủ thể được quyền dùng, nguồn tiền và cơ sở chịu trách nhiệm.
- Giá trị được cấp, đã sử dụng, đang giữ chỗ để sử dụng và còn khả dụng.
- Ngày bắt đầu, hạn sử dụng nếu có, điều kiện gia hạn.
- Phạm vi: chương trình, loại học phí, kỳ học, lớp hoặc cơ sở được dùng.
- Quy tắc chuyển nhượng, hoàn lại thành tiền và xử lý hết hạn, nếu có.
- Phiên bản chính sách và quyết định phê duyệt tạo quyền.
- Lịch sử sử dụng, hủy sử dụng, điều chỉnh và thông báo.

Không mặc định số dư hết hạn sẽ bị xóa hoặc chuyển thành thu nhập. Cần xử lý theo căn cứ được phê duyệt và quy định áp dụng; nếu chưa có căn cứ, hồ sơ phải chờ xử lý thay vì tự đặt quyền lợi của người học về không.

### 5.2. Ví dụ sử dụng qua kỳ sau

Đây là phương án giả định độc lập với Ca A trong Sản phẩm mẫu, nơi sinh viên chia số dư thành bảo lưu 1.000.000 và hoàn 800.000. Hai phương án không được thực hiện đồng thời dù dùng cùng bộ mã minh họa.

Với ca đã thu đủ 3.000.000 đồng ở trên, sinh viên chọn bảo lưu toàn bộ 1.800.000 đồng. Sau khi quyền bảo lưu được ghi nhận:

- Nghĩa vụ cuối cùng của DK-731 vẫn là 1.200.000 đồng.
- 1.800.000 đồng trở thành số dư bảo lưu BL-116 theo GHP-A-v3.2.
- Hệ thống không đồng thời ghi 1.800.000 đồng là khoản hoàn đang chờ chi.

Kỳ sau, sinh viên có **DK-904**, học phí 3.300.000 đồng. Nếu BL-116 được phép sử dụng cho DK-904 và còn đủ khả dụng, sinh viên dùng 1.800.000 đồng từ BL-116 và cần thanh toán thêm 1.500.000 đồng. Đây là áp dụng số dư vào nghĩa vụ mới; không phải đăng ký lại miễn phí hay giữ nguyên giá 3.000.000 đồng của kỳ trước.

Nếu DK-904 tiếp tục bị rút, phải truy nguồn 1.800.000 đồng đã dùng từ BL-116. Quyết định xử lý cần xác định khoản đủ điều kiện quay về nguồn bảo lưu, được chuyển sang tiền hoàn hay bị hạn chế theo chính sách. Không coi phần thanh toán bằng bảo lưu là tiền mới do sinh viên vừa nộp.

### 5.3. Khi nào quyền được xem là đã có?

Phải tách ba thời điểm: sinh viên đề nghị bảo lưu, cơ sở phê duyệt và hệ thống ghi nhận quyền khả dụng. Màn hình chỉ được cho phép sử dụng khi quyền đã ghi nhận thành công và không bị khóa.

Nếu người học thay đổi lựa chọn từ bảo lưu sang hoàn, cần kiểm tra số dư chưa sử dụng và quyền chuyển đổi. Không cho chuyển đổi cả giá trị gốc khi một phần đã được dùng để thanh toán đăng ký khác.

## 6. Xử lý học bổng, tài trợ và người nộp tiền

Số tiền có trong tài khoản sinh viên không luôn đồng nghĩa người học có quyền nhận bằng tiền. Cần phân biệt:

| Nguồn | Việc phải xác định khi rút |
|---|---|
| Sinh viên tự nộp | Giao dịch đã thực nhận, phần còn lại và người nhận được xác minh |
| Phụ huynh hoặc người khác nộp hộ | Quy định và ủy quyền về người có quyền nhận, không suy chỉ từ tài khoản chuyển vào |
| Doanh nghiệp tài trợ | Hợp đồng cho phép hoàn cho ai, có chuyển kỳ hoặc bù trừ được không |
| Học bổng dưới dạng giảm nghĩa vụ | Có cần thu hồi mức giảm khi không còn đủ điều kiện không; đây có thể không phải tiền đã nhận |
| Học bổng được chuyển tiền vào cơ sở | Khoản nào được trả lại nhà tài trợ, bảo lưu hay tiếp tục dành cho người học |
| Khoản vay hoặc hỗ trợ có điều kiện | Đối tượng nhận hoàn và nghĩa vụ thông báo theo thỏa thuận áp dụng |
| Bảo lưu từ kỳ trước | Quy tắc quay về nguồn và phạm vi dùng tiếp |

Ví dụ học phí gốc 3.000.000 đồng, sinh viên chỉ tự nộp một phần và phần còn lại được tài trợ. Khi rút, không được áp dụng công thức một nguồn rồi trả toàn bộ số dư cho sinh viên. Trước hết phải xác định phần tài trợ là tiền đã thu hay giảm học phí, điều kiện tài trợ và thứ tự phân bổ sau điều chỉnh.

Nếu các nguồn có quy định không thống nhất, hồ sơ chuyển sang xác minh thay vì mặc định phân bổ theo tỷ lệ đóng góp. Chính sách phải quyết định ưu tiên phân bổ hoặc cách chia; người xử lý không tự lựa chọn theo kết quả thuận tiện nhất.

Thông tin tài khoản nhận hoàn chỉ cần được thu thập và hiển thị trong phạm vi xử lý. Người duyệt học vụ thường không cần thấy toàn bộ thông tin ngân hàng hoặc dữ liệu của nhà tài trợ.

## 7. Luồng xử lý từ rút học phần đến đóng hồ sơ

### 7.1. Trình tự nghiệp vụ

1. **Tiếp nhận yêu cầu rút:** ghi DK đích, lớp, kỳ, lý do, mốc nộp và chứng cứ.
2. **Xác minh học vụ:** người học có quyền rút không, hồ sơ hợp lệ khi nào, trạng thái cuối của đăng ký là gì.
3. **Chốt căn cứ tài chính:** cơ sở, phiên bản chính sách, phiên bản mức thu và từng thành phần.
4. **Đối soát số dư:** tiền thực nhận, nguồn tài trợ, điều chỉnh cũ, bảo lưu, khoản đang giữ và giao dịch có tranh chấp.
5. **Lập phương án:** giảm nghĩa vụ bao nhiêu, hoàn cho ai, bảo lưu bao nhiêu, bù trừ gì, còn nợ gì.
6. **Phê duyệt:** đúng thẩm quyền theo loại trường hợp và giá trị; ghi rõ ngoại lệ nếu có.
7. **Ghi nhận điều chỉnh nghĩa vụ:** cập nhật số dư có căn cứ, không sửa mất khoản thu gốc.
8. **Thực hiện phương án:** phát hành lệnh hoàn hoặc cấp quyền bảo lưu; đối chiếu kết quả.
9. **Thông báo và đóng hồ sơ:** nêu số tiền, trạng thái thực hiện, lý do giữ lại, điều kiện bảo lưu và cách khiếu nại theo cơ sở.

Bước học vụ và tài chính có thể diễn ra bất đồng bộ. Tuy nhiên, không đưa khoản hoàn ra chi khi hồ sơ học vụ đích chưa có căn cứ cuối cùng cần thiết theo chính sách.

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu rút theo lần đăng ký"] --> B["Xác minh kết quả học vụ và mốc hợp lệ"]
    B --> C{"Đủ căn cứ học vụ và phiên bản chính sách?"}
    C -->|Không| D["Chờ xác minh, chưa chi hoàn hoặc cấp bảo lưu"]
    D --> B
    C -->|Có| E["Tính nghĩa vụ đích và đối soát từng nguồn"]
    E --> F{"Có số dư đủ điều kiện xử lý?"}
    F -->|Không| G["Ghi nghĩa vụ còn nợ hoặc số dư bằng không"]
    F -->|Có| H["Lập phương án hoàn, bảo lưu hoặc bù trừ"]
    H --> I["Duyệt và giữ số dư cho phương án"]
    I --> J["Thực hiện theo mã lệnh hoặc mã bảo lưu"]
    J --> K{"Kết quả đã xác định?"}
    K -->|Chưa rõ| L["Giữ số dư, đối soát mã cũ, không chi lặp"]
    L --> K
    K -->|Thành công| M["Thông báo kết quả và đóng hồ sơ"]
    K -->|Thất bại đã xác nhận| N["Xử lý thử lại có kiểm soát theo quyết định"]
    N --> J
    G --> M
```

Sơ đồ rút gọn nhánh phê duyệt tại bước I. Nếu bị từ chối hoặc cần sửa phương án, hồ sơ quay về khâu lập phương án; chỉ giữ số dư và thực hiện khi phương án đã được duyệt đúng thẩm quyền, không đi tiếp chỉ vì kết quả rút học vụ đã được duyệt.

### 7.2. Ba nhóm trạng thái độc lập

| Nhóm | Trạng thái minh họa | Ý nghĩa cần giữ rõ |
|---|---|---|
| Yêu cầu rút | Đã tiếp nhận, thiếu hồ sơ, được duyệt, bị từ chối, bị hủy | Cho biết kết quả học vụ |
| Quyết định tài chính | Chờ đối soát, chờ xác minh chính sách, chờ duyệt, đã duyệt, bị từ chối, bị thay thế | Cho biết căn cứ và quyền xử lý tiền |
| Thực hiện | Chưa thực hiện, đã giữ số dư, đang chuyển, thành công, thất bại, chờ xác minh | Cho biết tiền hoặc quyền đã thực sự dịch chuyển chưa |

“Đã duyệt hoàn” chưa phải “đã nhận tiền”. “Đã tạo lệnh chuyển” chưa phải “đã hoàn thành”. Khi ngân hàng chưa phản hồi rõ, cần chờ đối soát thay vì cho phép tạo thêm một lệnh tương đương.

Với bảo lưu, “đã duyệt” cũng chưa phải “số dư đã khả dụng”. Hồ sơ cần có kết quả ghi nhận quyền và giá trị còn khả dụng sau cấp.

### 7.3. Trách nhiệm và phân tách thẩm quyền

- **Người học:** cung cấp yêu cầu, căn cứ, lựa chọn phương án trong phạm vi được phép và thông tin nhận tiền.
- **Đơn vị đào tạo:** xác nhận lần đăng ký và hiệu lực rút; không tự cam kết mức hoàn ngoài thẩm quyền.
- **Bộ phận thu hoặc tài chính:** xác nhận nguồn tiền, nghĩa vụ còn lại, số dư và thực hiện xử lý.
- **Đơn vị hỗ trợ hoặc tài trợ:** xác nhận điều kiện của nguồn hỗ trợ khi cần.
- **Người phê duyệt:** phê duyệt trong hạn mức và ghi nhận ngoại lệ.
- **Đơn vị kiểm tra, đối soát:** xác minh kết quả chi, tổng số dư và dấu vết xử lý.

Một đơn vị có thể kiêm nhiều vai trò tùy quy mô cơ sở, nhưng quyết định ngoại lệ, thay đổi người nhận và thực hiện chi cần có kiểm soát phù hợp. Cơ chế khẩn cấp cũng phải để lại dấu vết.

## 8. Tình huống biên dễ làm sai

| Tình huống | Cách xử lý cần có |
|---|---|
| Nộp sát hạn, duyệt sau hạn | Dùng mốc chính sách quy định; lưu cả mốc nộp, hợp lệ và duyệt |
| Sinh viên gửi yêu cầu trùng qua hai kênh | Liên kết cùng DK và sự kiện rút, không tạo hai quyền hoàn |
| Thanh toán đang chờ quyết toán | Chưa coi là tiền thực nhận có thể hoàn; xác minh kết quả trước |
| Giao dịch thu bị hoàn trả hoặc tranh chấp sau khi đã duyệt | Giữ thực hiện, đối soát và điều chỉnh phương án nếu cần theo thẩm quyền |
| Lệnh hoàn báo lỗi nhưng chưa rõ đã trừ tiền chưa | Đối soát bằng mã lệnh trước khi chi lại |
| Một phiếu thu trả cho nhiều học phần | Tách phần phân bổ của DK bị rút, không hoàn cả phiếu |
| Rút một học phần trong gói học phí cố định | Tính lại theo quy tắc gói; không mặc định chia bình quân theo tín chỉ |
| Giảm số tín chỉ hoặc chuyển lớp | Xác định là điều chỉnh đăng ký hay rút rồi đăng ký mới; liên kết các nghĩa vụ liên quan |
| Cơ sở hủy lớp sau khi sinh viên đã đề nghị rút | Xác định sự kiện chi phối và quyết định thay thế; không xử lý cả hai độc lập |
| Sinh viên xin rút lại yêu cầu khi tiền đã hoàn | Không khôi phục âm thầm; xem xét đăng ký còn khả năng phục hồi và phát sinh nghĩa vụ mới |
| Phát hiện hoàn vượt sau khi đóng hồ sơ | Mở hồ sơ điều chỉnh có liên kết, nêu căn cứ thu hồi; không xóa giao dịch gốc |
| Bảo lưu được dùng đồng thời ở hai yêu cầu | Giữ và trừ số dư theo từng lần sử dụng; không cho khả dụng xuống âm |

Với học phí tính theo ngưỡng, gói hoặc mức tối thiểu kỳ, rút một học phần có thể không làm giảm đúng “số tín chỉ × đơn giá”. Cần dùng cấu trúc giá thực sự của chương trình. Công thức ở mục 4 không thay thế quy tắc giá đó.

## 9. Dữ liệu, thông báo và kiểm soát đối soát

### 9.1. Kết quả tính cần giải thích được

Một bảng tính hoặc quyết định nên thể hiện từng dòng:

| Nhóm thông tin | Nội dung |
|---|---|
| Đối tượng | DK, học phần, lớp, kỳ, cơ sở |
| Căn cứ | Sự kiện, mốc xét, phiên bản chính sách, phiên bản mức thu |
| Nghĩa vụ | Gốc, điều chỉnh đã có, chênh lệch lần này, nghĩa vụ cuối |
| Nguồn và số dư | Tiền đã thực nhận, tài trợ, nguồn bảo lưu, phần bị giữ, số dư đủ điều kiện |
| Phương án | Hoàn, bảo lưu, bù trừ, trả nhà tài trợ, còn nợ |
| Thực hiện | Mã lệnh hoặc mã bảo lưu, giá trị, trạng thái, thời điểm đối soát |
| Thẩm quyền | Người lập, người duyệt, ngoại lệ và quyết định thay thế |

Giữ các giao dịch gốc và thêm điều chỉnh liên kết. Một quyết định bị thay thế không còn quyền tạo lần chi mới, nhưng vẫn phải đọc được để giải thích lịch sử.

### 9.2. Những bất biến nghiệp vụ quan trọng

- Tổng các phương án sử dụng số dư không vượt phần đủ điều kiện của từng nguồn.
- Một giá trị tiền không vừa được chi hoàn vừa tồn tại dưới dạng bảo lưu khả dụng.
- Tiền đã sử dụng bảo lưu hoặc đang giữ cho giao dịch khác không được dùng lại.
- Tổng học phí gốc cộng các điều chỉnh hợp lệ phải ra nghĩa vụ hiện tại.
- Mỗi lệnh hoàn có thể truy về một quyết định còn hiệu lực và một đối tượng nhận được xác minh.
- Mỗi lần sử dụng bảo lưu có thể truy về quyền gốc và nghĩa vụ đích.
- Lần thử lại cùng một yêu cầu không tạo thêm hiệu lực tài chính.
- Không thay đổi phiên bản chính sách đã dùng mà không lưu quyết định tính lại.

Các bất biến này phải được kiểm tra ở cả cấp hồ sơ và cấp sổ theo dõi số dư. Kiểm tra một màn hình yêu cầu riêng lẻ có thể bỏ sót số tiền đang bị xử lý ở nơi khác.

### 9.3. Nội dung thông báo cho người học

Thông báo nên trả lời đủ:

1. Lần đăng ký nào đã được rút và có hiệu lực khi nào?
2. Nghĩa vụ được giảm bao nhiêu, khoản nào không giảm và căn cứ nào được áp dụng?
3. Sau đối soát còn nợ hay có số dư, số dư thuộc nguồn nào?
4. Khoản hoàn đang được duyệt hay đã thực hiện? Khoản bảo lưu đã khả dụng chưa?
5. Nếu bảo lưu: dùng được cho đâu, đến khi nào, hạn chế nào cần biết?
6. Nếu chưa hoàn tất: đang chờ điều gì và đầu mối nào tiếp nhận phản hồi?

Không gửi “được hoàn 1.800.000 đồng” nếu thực chất mới giảm nghĩa vụ 1.800.000 đồng nhưng sinh viên chỉ có số dư 800.000 đồng. Cũng không ghi “đã hoàn tiền” chỉ dựa vào trạng thái phê duyệt.

## Sản phẩm mẫu: hồ sơ hoàn và bảo lưu sau rút học phần

### Bối cảnh và dữ kiện

Cơ sở A áp dụng GHP-A-v3.2 cho lớp LHP-KT101-01 của HK1-2027. Quy tắc của ví dụ này:

- Học phí của mỗi lần đăng ký là 3.000.000 đồng, không có học bổng hay tài trợ.
- Hồ sơ hợp lệ từ T0 đến trước T1 được giảm 60% nghĩa vụ học phí.
- Tại T1 hoặc sau T1, không giảm theo quy tắc chung.
- Cho phép hoàn hoặc bảo lưu phần số dư từ tiền tự nộp sau điều chỉnh.
- Không bù trừ công nợ khác; không có điều chỉnh hoặc hoàn trước đó.
- T1 là 17:00:00 ngày 20/08/2027, múi giờ Asia/Ho_Chi_Minh.
- Có một phí học liệu 100.000 đồng đã thực hiện, đã thu riêng và không được giảm.
- Bảo lưu nếu chọn chỉ được dùng cho học phí chương trình này tại Cơ sở A, theo hạn ghi trong quyết định.

Hai ca độc lập:

**Ca A:** DK-731 đã nộp đủ 3.000.000 đồng học phí. Hồ sơ hợp lệ lúc 16:59:59 ngày 20/08/2027 và sau T0. Quyết định được ký ngày 23/08/2027. Sinh viên chọn bảo lưu 1.000.000 đồng và nhận hoàn phần số dư còn lại.

**Ca B:** DK-732 đã nộp 2.000.000 đồng học phí. Hồ sơ hợp lệ đúng 17:00:00 ngày 20/08/2027. Không có quyết định ngoại lệ.

Hồ sơ đầu ra cho từng ca phải giải thích được:

1. Mức giảm nghĩa vụ và nghĩa vụ học phí còn lại.
2. Số dư hoặc công nợ sau điều chỉnh.
3. Số tiền được hoàn, được bảo lưu và khoản phí giữ nguyên.
4. Trạng thái nào chưa thể gọi là “đã hoàn tiền”?
5. Những mã định danh, phiên bản và mốc thời gian cần lưu để giải thích kết quả.

### Kết quả tính của hai ca độc lập

**Ca A**

- Mốc hợp lệ trước T1, nên giảm 3.000.000 × 60% = **1.800.000 đồng**.
- Nghĩa vụ học phí còn **1.200.000 đồng**.
- Đã thu 3.000.000 đồng, nên số dư học phí là **1.800.000 đồng**.
- Phương án: bảo lưu **1.000.000 đồng**, hoàn **800.000 đồng**.
- Phí học liệu 100.000 đồng giữ nguyên; không cộng vào số dư học phí.
- Ngày ký sau T1 không làm đổi tỷ lệ vì quy tắc dùng mốc hồ sơ hợp lệ.
- Trước khi kết quả chuyển tiền được đối soát thành công, chỉ báo “đã duyệt” hoặc “đang thực hiện hoàn”. Trước khi ghi nhận quyền, chưa báo số dư bảo lưu khả dụng.

Kiểm tra số: 1.200.000 giữ lại cho học phí + 1.000.000 bảo lưu + 800.000 hoàn = 3.000.000 đồng học phí đã thu. Phí học liệu là dòng độc lập, được giữ nguyên 100.000 đồng.

**Ca B**

- Hồ sơ hợp lệ đúng T1, nên mức giảm là **0 đồng**.
- Nghĩa vụ học phí vẫn **3.000.000 đồng**.
- Đã thu 2.000.000 đồng, nên còn nợ **1.000.000 đồng**.
- Không có số dư để hoàn hay bảo lưu. Phí học liệu 100.000 đồng đã thu riêng giữ nguyên.
- Rút học vụ được chấp thuận, nếu có, không làm mất khoản nợ này theo quy tắc minh họa.

Cả hai ca phải lưu cơ sở A, GHP-A-v3.2, phiên bản mức thu, HK1-2027, LHP-KT101-01, DK tương ứng, yêu cầu rút, các mốc có múi giờ, giao dịch thu và quyết định tài chính. Ca A còn cần mã bảo lưu, mã lệnh hoàn và kết quả thực hiện.

### Bộ quyết định và điều kiện nghiệm thu hoàn chỉnh

Bổ sung định danh minh họa cho sản phẩm mẫu: chương trình áp dụng cho khóa là CT-KT-K2027-v1, mức thu MTH-A-2027.1. Ca A dùng RUT-116, XLTC-116, BL-116 và lệnh hoàn HOAN-116; Ca B dùng RUT-117 và XLTC-117. Đây là hai hồ sơ khác nhau, không dùng chung số dư.

| Thành phần quyết định | Ca A: DK-731 | Ca B: DK-732 |
|---|---|---|
| Căn cứ | Cơ sở A, CT-KT-K2027-v1, HK1-2027, GHP-A-v3.2, MTH-A-2027.1 | Cùng phạm vi chính sách, nhưng mốc hợp lệ khác |
| Mốc xét | 20/08/2027 16:59:59, Asia/Ho_Chi_Minh | 20/08/2027 17:00:00, Asia/Ho_Chi_Minh |
| Học vụ | Rút được duyệt, liên kết RUT-116 | Giả định rút được duyệt, liên kết RUT-117 |
| Nghĩa vụ và nguồn | Gốc 3.000.000; điều chỉnh -1.800.000; còn 1.200.000; tự nộp 3.000.000 | Gốc 3.000.000; điều chỉnh 0; còn 3.000.000; tự nộp 2.000.000 |
| Phương án | Hoàn 800.000 cho người nhận được xác minh; bảo lưu 1.000.000 | Không hoàn, không cấp bảo lưu; ghi còn nợ 1.000.000 |
| Phí học liệu | Nghĩa vụ 100.000, đã thu đủ, giữ nguyên | Nghĩa vụ 100.000, đã thu đủ, giữ nguyên |
| Ràng buộc bảo lưu | BL-116 dùng cho học phí chương trình này tại Cơ sở A; hạn minh họa 31/12/2028 23:59:59, Asia/Ho_Chi_Minh | Không phát sinh quyền bảo lưu |
| Đóng hồ sơ | Sau khi BL-116 ghi nhận khả dụng và HOAN-116 được đối soát thành công | Sau khi ghi nghĩa vụ và gửi thông báo công nợ; đóng hồ sơ rút không có nghĩa đã tất toán nợ |

Luồng đầu-cuối của Ca A: hồ sơ hợp lệ trước T1 → ngày 23/08/2027 ký XLTC-116 → ghi điều chỉnh giảm 1.800.000 → giữ riêng 800.000 cho HOAN-116 và 1.000.000 cho BL-116 → ghi nhận BL-116 thành công → nhận kết quả chuyển HOAN-116 thành công và đối soát → thông báo và đóng hồ sơ. Trước bước đối soát cuối, thông báo chỉ ghi trạng thái hoàn đang thực hiện. Quyền học vụ ở kỳ sau vẫn cần được xét riêng theo CT-KT-K2027-v1 và quy chế có hiệu lực.

| Mã nghiệm thu | Given | When | Then |
|---|---|---|---|
| AC-01 | Ca A thực thu đủ, không điều chỉnh trước | Lập XLTC-116 theo mốc hợp lệ | Nghĩa vụ 1.200.000, hoàn 800.000, bảo lưu 1.000.000; tổng ba phần bằng 3.000.000 |
| AC-02 | Ca B hợp lệ đúng T1, không ngoại lệ | Tính theo GHP-A-v3.2 | Giảm 0; còn nợ 1.000.000, không phát sinh lệnh hoàn hoặc bảo lưu |
| AC-03 | HOAN-116 đang xử lý, đã giữ 800.000 | Sinh viên gửi lại RUT-116 qua kênh khác | Trả lại hồ sơ đang có; không giảm thêm nghĩa vụ, không tạo quyền chi mới |
| AC-04 | Đã gửi HOAN-116 nhưng chưa rõ kết quả ngân hàng | Nhận thông báo lỗi kết nối | Giữ 800.000, chờ đối soát bằng mã HOAN-116; chưa gọi là đã hoàn và chưa phát lệnh tương đương |
| AC-05 | BL-116 đã cấp 1.000.000 và chưa sử dụng | Kết quả HOAN-116 được xác nhận thành công | Báo đã hoàn 800.000, bảo lưu khả dụng 1.000.000 và điều kiện dùng; không báo đã hoàn 1.800.000 |

Ba lựa chọn thiết kế có chủ đích:

1. **Quyết định gắn lần đăng ký và phiên bản:** ngăn dùng giá hoặc tỷ lệ của kỳ sau cho DK-731, đồng thời giải thích được vì sao Ca A và Ca B khác nhau dù cùng lớp.
2. **Giữ số dư theo phương án trước khi thực hiện:** tổng hoàn và bảo lưu không vượt 1.800.000; khoản chờ ngân hàng không đồng thời trở lại số dư khả dụng.
3. **Trạng thái học vụ, quyết định và thực hiện độc lập:** lỗi chuyển tiền không khôi phục đăng ký, còn phê duyệt học vụ không tự xác nhận tiền đã đến người nhận.

Nhánh ngoại lệ AC-04 chỉ được thoát khi có kết quả đối soát rõ ràng. Nếu thực sự thất bại và chưa chi, bộ phận có thẩm quyền cho phép thử lại, liên kết với HOAN-116 và giữ nguyên tổng quyền 800.000; nếu đã chi, chỉ cập nhật kết quả của mã cũ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Hoàn 60% của tổng tiền đã nộp trong kỳ | Gộp nhiều đăng ký và phí không giảm; chi sai cả phạm vi lẫn số tiền | Tách từng dòng phải thu của DK đích. Ví dụ G = 3.000.000, P = 2.000.000, giảm 60% thì số dư chỉ 800.000, không phải 1.200.000 |
| Lấy ngày ký sau hạn để từ chối Ca A | Nhầm mốc phê duyệt với mốc hồ sơ hợp lệ; người học mất quyền do thời gian xử lý nội bộ | Lưu các mốc riêng có múi giờ, chọn đúng mốc GHP-A-v3.2 quy định; 16:59:59 vẫn thuộc khoảng trước T1 |
| Dùng chính sách mới nhất cho tất cả đăng ký cũ | Không chốt phạm vi và phiên bản; kết quả cũ thay đổi không có căn cứ | Dùng phiên bản gắn cơ sở, khóa/chương trình và đăng ký; muốn tính lại phải lưu quyết định chuyển tiếp hoặc ngoại lệ |
| Bảo lưu 1.800.000 rồi vẫn phát lệnh hoàn 1.800.000 | Không trừ phần đã cấp quyền hoặc đang giữ; cùng tiền được dùng hai lần | Tách giá trị được cấp, đã dùng, đang giữ và khả dụng; Ca A chỉ chia tổng 1.800.000 thành 1.000.000 bảo lưu và 800.000 hoàn |
| Hoàn toàn bộ số dư cho sinh viên dù có tài trợ | Đồng nhất người học với chủ sở hữu nguồn tiền; vi phạm điều kiện tài trợ | Truy nguồn và người được nhận, dùng thứ tự phân bổ được phê duyệt; nếu thiếu điều khoản thì chờ xác minh, không tự chia tỷ lệ |
| Báo đã hoàn hoặc tạo lệnh mới khi ngân hàng chưa trả kết quả rõ | Gộp duyệt với thực hiện; vừa gây hiểu nhầm vừa dễ chi lặp | Thông báo đang đối soát, giữ số dư và truy mã lệnh cũ; chỉ thử lại sau khi xác nhận thất bại chưa chi theo thẩm quyền |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với sản phẩm mẫu. Mọi tỷ lệ đều là chính sách minh họa được ghi rõ trong đề, không áp dụng như quy định chung cho cơ sở thật.

### Bài 1. Tính số dư một nguồn

Cơ sở B, chương trình CT-B-K2027-v1, HK1-2027, chính sách HP-B-v1: DK-B01 có học phí gốc 3.000.000 đồng, được giảm 60% do hồ sơ rút hợp lệ trong khoảng cho phép. Tiền tự nộp thực nhận cho học phí là 2.000.000 đồng; phí học liệu 100.000 đồng đã thu riêng, không giảm. Không có nợ khác hay điều chỉnh trước; được hoàn toàn bộ số dư học phí cho người nhận đã xác minh.

**Đầu ra:** bảng gồm mức giảm, nghĩa vụ học phí cuối, số dư, tiền hoàn và nghĩa vụ/số dư phí học liệu; thêm một phép kiểm tra cân bằng tiền.

### Bài 2. Mốc sát hạn và chính sách mới

Cơ sở C, CT-C-K2027-v1, DK-C01 có học phí 4.000.000 đồng, tự nộp đủ. Chính sách đã chốt HP-C-v2 quy định giảm 50% khi hồ sơ hợp lệ trước 17:00:00 ngày 01/09/2027, Asia/Ho_Chi_Minh, tại hoặc sau mốc này giảm 0. Hồ sơ nộp lúc 16:59:00 nhưng thiếu chứng cứ, chỉ hợp lệ lúc 17:00:00. HP-C-v2 dùng mốc hợp lệ và không cho hồi tố ngày bổ sung; HP-C-v3 có hiệu lực cho đăng ký mới từ 02/09/2027, không có chuyển tiếp. Duyệt rút ngày 03/09/2027, không có ngoại lệ, phí khác hay bù trừ.

**Đầu ra:** chọn phiên bản, mốc xét, mức giảm, số dư được hoàn; liệt kê ba chứng cứ bắt buộc để giải thích vì sao không dùng thời điểm gửi đơn hoặc phiên bản mới.

### Bài 3. Yêu cầu trùng và kết quả chi chưa rõ

Cơ sở D đã duyệt QD-D01 cho DK-D01 theo HP-D-v1: số dư từ tiền tự nộp 1.800.000 đồng được chia thành bảo lưu 1.000.000 và hoàn 800.000. Bảo lưu BL-D01 đã cấp thành công, chưa dùng. Lệnh HOAN-D01 giữ 800.000 và đã gửi ngân hàng nhưng bị ngắt kết nối, chưa biết đã chi chưa. Sinh viên gửi lại yêu cầu qua hai kênh. Không có thay đổi quyền hoặc số tiền được duyệt.

**Đầu ra:** bảng trạng thái của bảo lưu, khoản hoàn và số dư chưa phân bổ; nêu xử lý hai yêu cầu trùng và hai nhánh đối soát ngân hàng: đã chi hoặc xác nhận thất bại chưa chi. Viết một thông báo ngắn không khẳng định quá kết quả đã biết.

### Bài 4. Thiết kế quyết định cho hai nguồn tiền

Cơ sở E, CT-E-K2026-v2, HK2-2027, DK-E01 có học phí 4.000.000 đồng; thực thu tiền sinh viên 2.500.000 và tiền tài trợ 1.500.000. Chính sách HP-E-v4 giảm 50% nghĩa vụ học phí trong trường hợp rút này. Hợp đồng TT-E-v2 yêu cầu phân bổ nghĩa vụ cuối cho tài trợ trước, tối đa 1.500.000; phần nghĩa vụ còn lại mới dùng tiền sinh viên. Phần tài trợ không dùng phải trả nhà tài trợ, không chuyển sang bảo lưu cá nhân. Phí thực hành 200.000 đồng đã thực hiện, sinh viên đã nộp riêng, không giảm. Không có bù trừ hoặc điều chỉnh trước. Sinh viên chọn bảo lưu 800.000 từ phần tiền mình còn dư, phần còn lại nhận hoàn; bảo lưu chỉ dùng cho học phí CT-E-K2026-v2 tại Cơ sở E đến 31/12/2028 23:59:59, Asia/Ho_Chi_Minh. Rút đã được duyệt, người nhận tiền và nguồn thu đã xác minh, chưa thực hiện phương án.

**Đầu ra:** quyết định theo từng nguồn gồm nghĩa vụ sau giảm, phần giữ cho nghĩa vụ, phần hoàn/bảo lưu và số dư chưa phân bổ; kiểm tra tổng từng nguồn; viết ba điều kiện Given–When–Then cho phân bổ, giới hạn sử dụng bảo lưu và chống xử lý trùng.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

**Bài 1.** Mức giảm 3.000.000 × 60% = 1.800.000; nghĩa vụ học phí cuối 1.200.000. Số dư 2.000.000 − 1.200.000 = 800.000, hoàn 800.000 vì đề cho phép hoàn và đã xác minh người nhận. Phí học liệu có nghĩa vụ 100.000, đã thu 100.000, số dư 0. Kiểm tra học phí: 1.200.000 giữ cho nghĩa vụ + 800.000 hoàn = 2.000.000 thực thu; không cộng phí vào cơ sở tính giảm.

**Bài 2.** Dùng HP-C-v2 và mốc hợp lệ 17:00:00 ngày 01/09/2027, không dùng mốc gửi đơn 16:59:00. Tại hạn thuộc mức giảm 0, nghĩa vụ 4.000.000, số dư 0, không hoàn. Ba chứng cứ: lịch sử nộp/bổ sung thể hiện khi nào đủ hồ sơ; bản HP-C-v2 quy định mốc hợp lệ và ranh giới; bằng chứng DK-C01 thuộc phạm vi v2 và v3 không chuyển tiếp. Ngày duyệt không chuyển hồ sơ sang v3 vì phiên bản mới chỉ áp dụng đăng ký mới.

**Bài 3.** BL-D01 đã cấp, khả dụng 1.000.000; HOAN-D01 đang đối soát, giữ 800.000; số dư chưa phân bổ 0. Hai yêu cầu mới liên kết cùng DK-D01 và sự kiện rút, trả lại hồ sơ cũ thay vì tạo quyết định hoặc lệnh mới. Nếu ngân hàng xác nhận đã chi thì ghi thành công cho HOAN-D01, không chi thêm; nếu xác nhận thất bại chưa chi thì xử lý thử lại trong cùng quyền 800.000 theo thẩm quyền và liên kết mã cũ. Ví dụ thông báo: “Khoản bảo lưu 1.000.000 đồng đã khả dụng theo BL-D01. Khoản hoàn 800.000 đồng đang được đối soát với ngân hàng theo HOAN-D01, chưa xác nhận hoàn tất.” Cách này bảo vệ quyền đã cấp mà không tái sử dụng phần đang giữ.

**Bài 4.** Nghĩa vụ giảm 2.000.000, còn 2.000.000. Phân bổ như sau:

| Nguồn | Thực thu | Giữ cho nghĩa vụ | Hoàn | Bảo lưu | Chưa phân bổ |
|---|---:|---:|---:|---:|---:|
| Tài trợ học phí | 1.500.000 | 1.500.000 | 0 | 0 | 0 |
| Sinh viên nộp học phí | 2.500.000 | 500.000 | 1.200.000 | 800.000 | 0 |
| Sinh viên nộp phí thực hành | 200.000 | 200.000 | 0 | 0 | 0 |

Tài trợ được ưu tiên dùng cho nghĩa vụ theo TT-E-v2 nên không có tiền trả nhà tài trợ trong ca này. Tiền sinh viên còn dư 2.000.000, đủ cho bảo lưu 800.000 và hoàn 1.200.000. Tổng từng hàng bằng thực thu của chính nguồn đó; tổng 4.200.000 = 2.200.000 giữ cho nghĩa vụ + 1.200.000 hoàn + 800.000 bảo lưu. Quyết định lưu Cơ sở E, CT-E-K2026-v2, HK2-2027, DK-E01, HP-E-v4, TT-E-v2, chứng từ phân bổ và người duyệt. Trạng thái mới là phương án chờ thực hiện, chưa báo đã hoàn hoặc bảo lưu khả dụng.

- **Given** các nguồn và TT-E-v2 đã xác minh, **When** tính nghĩa vụ cuối 2.000.000, **Then** giữ 1.500.000 từ tài trợ, 500.000 từ sinh viên, không tạo bảo lưu cá nhân từ nguồn tài trợ vì hợp đồng cấm.
- **Given** bảo lưu 800.000 đã cấp, **When** đề nghị dùng cho chương trình khác, cơ sở khác hoặc sau hạn 31/12/2028 23:59:59, **Then** không tự động cho sử dụng; chỉ xử lý theo căn cứ điều chỉnh hợp lệ, không mặc định xóa số dư khi hết hạn.
- **Given** phương án đã giữ 1.200.000 cho lệnh hoàn và cấp 800.000 bảo lưu, **When** nhận lại cùng yêu cầu rút, **Then** trả kết quả đang có, không tạo quyền hoàn hoặc bảo lưu mới vì số dư đã được phân bổ hết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao rút học phần được duyệt chưa đủ để kết luận có tiền hoàn?
2. Một sinh viên học lại cùng học phần ở kỳ sau cần liên kết những đối tượng nào khi dùng bảo lưu?
3. Vì sao phải tách học bổng giảm nghĩa vụ khỏi học bổng là tiền đã chuyển vào cơ sở?
4. Khi cùng một quyết định giảm được mở lại, vì sao chỉ ghi chênh lệch thay vì áp dụng lại tỷ lệ giảm?
5. Điều gì xảy ra nếu hai yêu cầu cùng dùng một số dư bảo lưu mà chỉ kiểm tra số dư trước khi duyệt?
6. Tại sao không dùng một trạng thái “hoàn tất” chung cho rút học vụ, quyết định tài chính và chuyển tiền?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Rút chỉ xác định hiệu lực đăng ký; phải tính lại nghĩa vụ và đối chiếu tiền thực nhận mới biết có dư hay còn nợ. Người chưa nộp đủ có thể được giảm nghĩa vụ nhưng vẫn không có tiền hoàn.
2. Cần lần đăng ký mới, lớp học phần mới, kỳ mới, chương trình áp dụng cho khóa cùng quyền bảo lưu gốc và lần sử dụng của nó. Không đổi đích lịch sử của đăng ký cũ, vì điều kiện học vụ và mức thu của kỳ sau phải xét độc lập.
3. Giảm nghĩa vụ không tạo tiền thực nhận để chi; tiền học bổng đã nhận lại có chủ thể và điều kiện tài trợ. Gộp hai dạng có thể hoàn tiền chưa từng thu hoặc trả sai người.
4. Nghĩa vụ hiện tại đã chứa điều chỉnh trước. So sánh nghĩa vụ đích với nghĩa vụ đang ghi nhận giúp không giảm lặp khi đọc lại hoặc xử lý lại cùng sự kiện.
5. Cả hai có thể cùng thấy đủ rồi dùng vượt số dư. Phải giữ phần được dùng khi chấp nhận giao dịch, tính khả dụng sau các khoản giữ và chỉ giải phóng phần giữ theo kết quả có căn cứ.
6. Ba quá trình có thể hoàn thành khác thời điểm hoặc thất bại riêng. Tách trạng thái giúp không báo đã nhận tiền khi mới duyệt và không đảo kết quả học vụ chỉ vì lỗi chuyển tiền.

</details>

## Checklist nghiệm thu

- [ ] Truy từ yêu cầu rút đến đúng cơ sở, sinh viên, học phần, lớp, kỳ, lần đăng ký và từng dòng khoản thu; phí theo lần thi được xét riêng.
- [ ] Lưu chương trình áp dụng cho khóa, phiên bản chính sách, mức thu và căn cứ chuyển tiếp hoặc ngoại lệ nếu có.
- [ ] Phân biệt mốc gửi, mốc hợp lệ và mốc duyệt có múi giờ; kiểm thử ngay trước, đúng và sau hạn theo quy tắc đóng/mở khoảng.
- [ ] Tính nghĩa vụ đích trước số dư và chỉ ghi chênh lệch với điều chỉnh đã có; không dùng tổng tiền cả kỳ để tính hoàn một đăng ký.
- [ ] Đối soát từng nguồn thực nhận, điều kiện tài trợ và người được nhận; hồ sơ thiếu căn cứ phải chờ xác minh.
- [ ] Tổng phần giữ cho nghĩa vụ, hoàn, bảo lưu, bù trừ và chưa phân bổ khớp tiền của từng nguồn, không âm hoặc chi vượt.
- [ ] Bảo lưu ghi rõ chủ thể, nguồn, phạm vi, hạn và số khả dụng sau các khoản đã dùng/đang giữ; không suy ra quyền giữ lớp hay giữ giá.
- [ ] Yêu cầu gửi trùng, mở lại hồ sơ hoặc thử lại cùng lệnh không tạo hiệu lực tài chính lặp; kết quả chưa rõ phải đối soát trước khi chi lại.
- [ ] Phê duyệt, ghi nhận điều chỉnh, chi hoàn và cấp quyền bảo lưu có dấu vết riêng; người dùng chỉ thấy dữ liệu nhạy cảm cần cho vai trò.
- [ ] Thông báo phản ánh đúng khoản còn nợ, đang duyệt, đang đối soát, đã chi và bảo lưu khả dụng; đóng hồ sơ không xóa công nợ chưa trả.

## Tóm tắt

Hoàn hoặc bảo lưu khi rút học phần cần bắt đầu từ **đúng lần đăng ký, đúng khoản thu và đúng phiên bản chính sách của cơ sở**. Tách giảm nghĩa vụ khỏi xử lý tiền thực có; tách tiền của người học khỏi nguồn có điều kiện; tách bảo lưu tiền khỏi quyền học tập.

Một hồ sơ hoàn chỉnh phải giải thích được vì sao tính ra số tiền đó, ai có quyền nhận hoặc dùng, phần nào đã thực hiện và phần nào còn chờ. Giữ được các liên kết này giúp cơ sở xử lý rút học phần mà không làm sai công nợ, chi lặp hoặc tạo quyền bảo lưu vượt số dư.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để đối chiếu cách cơ sở công bố điều kiện và tổ chức quy trình, không phải căn cứ thay thế GHP-A-v3.2 hay chính sách của cơ sở triển khai. Cần kiểm tra đúng phiên bản và phạm vi áp dụng trước khi dùng quy tắc thực tế.

1. **RMIT Vietnam, [How to apply for a refund](https://www.rmit.edu.vn/students/my-studies/fees-and-payments/how-to-apply-for-a-refund).** Tra cứu mối liên hệ giữa thay đổi đăng ký, số dư có, hồ sơ hoàn và việc xác minh người nộp/người nhận tiền tại RMIT Vietnam.
2. **The University of Melbourne, [Fee credits and refunds](https://students.unimelb.edu.au/fees-finances/fees/fee-credits-refunds).** Tra cứu phân biệt điều chỉnh nghĩa vụ trong hoàn cảnh đặc biệt, số dư tài khoản, dùng cho phí tương lai và yêu cầu hoàn; đây là các bước khác nhau.
3. **UCL, [Fee liability for interrupting and withdrawing students](https://www.ucl.ac.uk/study/current-students/student-status/changes-your-studies/withdrawing-your-studies/you-withdraw-your-studies/fee-liability-interrupting-and-withdrawing-students).** Tra cứu cách xác định nghĩa vụ theo thời điểm và loại chương trình, sau đó mới xem phần đã nộp thừa có thể yêu cầu hoàn tại UCL.

