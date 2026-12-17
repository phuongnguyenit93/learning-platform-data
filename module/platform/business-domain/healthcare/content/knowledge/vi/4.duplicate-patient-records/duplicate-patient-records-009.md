# Gộp nhầm hồ sơ và quy trình tách lại có đối chiếu từng dữ liệu

> **Trọng tâm bài học:** Tách lại sau gộp nhầm là quá trình xác minh và đối chiếu từng lịch hẹn, lượt khám, chỉ định, kết quả và chứng từ, không chỉ đổi tên ở đầu hồ sơ. **Nguyên tắc cốt lõi:** Chỉ thực hiện phần có bằng chứng và phê duyệt đúng thẩm quyền; giữ lịch sử, chặn quyền xem sai và đối chiếu tiền cùng quyền lợi của từng người trước khi nghiệm thu.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và chứng từ khi khoanh vùng một ca gộp nhầm.
- Lập bảng đối chiếu từng đối tượng với bằng chứng, liên kết đúng, trạng thái chờ và người phê duyệt tương ứng.
- Thiết kế trình tự tách theo phạm vi đã duyệt, phát hiện dữ liệu phát sinh mới và tiếp tục sau lỗi mà không lặp tác động.
- Xử lý bản kết quả sai nhân thân bằng phiên bản có lưu vết và kiểm chứng quyền xem của cả hai tài khoản.
- Tính và đối chiếu dịch vụ còn hiệu lực, phần từng bên chịu, tiền đã thu và khoản chờ hoàn mà không coi bảo hiểm dự kiến là tiền đã nhận.
- Xây dựng tiêu chí nghiệm thu bằng dữ liệu giả lập, bao gồm lịch bị đánh dấu trùng sai, tài liệu chưa rõ chủ thể và cập nhật chưa hoàn tất ở nơi nhận.

## 1. Tách lại là một nghiệp vụ sửa sai có kiểm soát

Gộp hồ sơ đúng giúp cơ sở y tế nhìn thấy thông tin của một người bệnh tại một định danh thống nhất. Gộp nhầm làm điều ngược lại: dữ liệu của hai người bị trình bày như của một người. Sai sót không chỉ nằm ở tên trên màn hình. Nó có thể lan tới lịch hẹn, lượt khám, chỉ định, kết quả, thu tiền, yêu cầu thanh toán bảo hiểm và quyền xem thông tin trên cổng người bệnh.

**Tách lại không phải khôi phục cơ sở dữ liệu về một thời điểm cũ.** Sau khi gộp, cơ sở có thể đã tiếp nhận lượt khám mới, thực hiện dịch vụ, phát hành kết quả hoặc thu tiền hợp lệ. Khôi phục toàn bộ sẽ làm mất những sự kiện này. Nghiệp vụ cần tạo một chuỗi sửa sai có lưu vết: xác định đúng hai người, khôi phục liên kết phù hợp cho từng dữ liệu, xử lý các sự kiện phát sinh và đối chiếu các bên liên quan.

Bài học tập trung vào yêu cầu nghiệp vụ vận hành trong cơ sở y tế, không hướng dẫn chẩn đoán, điều trị hoặc đánh giá chuyên môn của kết quả. Mọi tên, mã hồ sơ, thời điểm và số tiền bên dưới đều là **dữ liệu giả lập**. Các nguyên tắc phân bổ bảo hiểm trong ví dụ là quy ước của bài tập, không phải mức hưởng theo pháp luật hay hợp đồng thực tế.

Khuyến nghị an toàn về phát hiện và khắc phục hồ sơ trùng hoặc dữ liệu lẫn người có thể tra cứu trong [ONC SAFER Patient Identification](https://healthit.gov/wp-content/uploads/2025/01/Safer-Guide-6.-Patient-Identification-Final.pdf), đặc biệt thực hành 3.2. Quy trình và bảng bên dưới là thiết kế nghiệp vụ minh họa cần được cơ sở thẩm định, không phải một quy trình pháp lý áp dụng chung.

Sau bài học, người học cần lập được bản đối chiếu cho một ca gộp nhầm, chỉ ra dữ liệu nào được trả về hồ sơ nào, dữ liệu nào phải chờ xác minh, ai được phép phê duyệt và bằng chứng nào xác nhận việc sửa sai đã hoàn tất.

## 2. Phân biệt đối tượng trước khi quyết định tách

Một người bệnh có thể có nhiều lịch hẹn, nhiều lượt khám và nhiều dịch vụ. Không được coi tất cả các đối tượng này là một “hồ sơ” rồi chuyển đồng loạt.

| Đối tượng | Ý nghĩa nghiệp vụ | Khi gộp nhầm cần đối chiếu gì? |
|---|---|---|
| Hồ sơ người bệnh | Định danh và thông tin nhân thân phục vụ quản lý người bệnh | Hai người thực sự khác nhau; mã gốc, thông tin nhân thân, nguồn xác minh, người đại diện |
| Lịch hẹn | Cam kết về thời gian, nguồn lực hoặc loại dịch vụ dự kiến | Người đặt, người được hẹn, nguồn lực, trạng thái; có bị gắn cờ trùng hoặc hủy do gộp nhầm không |
| Lượt khám | Một lần tiếp nhận và xử lý dịch vụ trong bối cảnh cụ thể | Người đã đến, chứng từ tiếp nhận, mã lượt, đơn vị phục vụ; không tạo lượt mới chỉ để thay mã người bệnh |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ gắn với lượt và người bệnh | Nguồn tạo, mã lượt, mã dịch vụ, trạng thái thực hiện, liên kết thu tiền |
| Kết quả | Sản phẩm ghi nhận sau thực hiện dịch vụ | Chỉ định nguồn, mẫu hoặc lần thực hiện tương ứng, phiên bản, người xác nhận, nơi đã nhận |
| Chứng từ tài chính | Khoản tính phí, thu tiền, hoàn tiền, phân bổ người chịu phí | Người thực sự nộp, khoản được thanh toán, trạng thái hoàn và bên chịu phí; không chỉ nhìn tên hiện tại |
| Hồ sơ quyền lợi bảo hiểm | Thông tin xác minh và đề nghị bên bảo hiểm chi trả | Người được bảo hiểm, hiệu lực, phạm vi dịch vụ, số đề nghị và phản hồi của bên thanh toán |
| Quyền truy cập | Quan hệ cho phép cá nhân hoặc tài khoản xem, sửa, nhận thông tin | Tài khoản người bệnh, người đại diện, nhân viên, đường dẫn chia sẻ và thông báo đã gửi |

Cần tách hai khái niệm:

- **Liên kết hiện hành:** dữ liệu được trình bày dưới người bệnh nào sau sửa sai.
- **Lịch sử sự kiện:** ai tạo, tạo lúc nào, dưới định danh nào ở thời điểm đó, sự kiện gộp và sự kiện sửa sai nào đã xảy ra.

Sửa liên kết hiện hành không được làm mất lịch sử. Ngược lại, giữ lịch sử không có nghĩa là tiếp tục cho người bệnh A xem dữ liệu của B trong cổng thông tin.

Ở góc độ chuẩn dữ liệu, Patient.link trong [HL7 FHIR R4 Patient](https://www.hl7.org/fhir/R4/patient.html) mô tả quan hệ giữa các bản ghi về cùng người. Mục 8.1.9 nêu R4 không quy định chức năng gộp và không bắt buộc máy chủ tự di chuyển dữ liệu theo liên kết. Vì vậy, thiết kế tách lại ở cơ sở phải quy định riêng cách đối chiếu và sửa từng quan hệ; không coi xóa một liên kết là đã xử lý hết hệ quả.

## 3. Những điều phải giữ đúng trong mọi phương án

1. **Không mất dữ liệu và không nhân bản sai:** mỗi đối tượng đang hiệu lực có một người bệnh chịu trách nhiệm liên kết rõ ràng, hoặc một trạng thái chờ xác minh rõ ràng. Không sao chép dữ liệu chưa rõ chủ thể sang cả hai hồ sơ để “an toàn”.
2. **Không đổi chủ thể chỉ vì giống thông tin:** tên gần giống, dùng chung số điện thoại hoặc chung địa chỉ chỉ là tín hiệu cần xem xét. Một gia đình có thể dùng chung số liên hệ.
3. **Không tự suy từ người nộp tiền:** người thân có thể trả tiền thay. Chủ thể của chỉ định hoặc kết quả phải dựa trên chuỗi bằng chứng của dịch vụ.
4. **Không xóa sự kiện gộp:** phải truy vết được mã gộp, hai mã nguồn, mã được giữ, phạm vi ảnh hưởng và ca sửa sai tương ứng.
5. **Không tự thay trạng thái vận hành:** tách lại không biến dịch vụ đã hủy thành đang thực hiện, không biến kết quả đã phát hành thành chưa phát hành và không thu tiền lại.
6. **Không tạo tiền bằng việc chuyển mã:** khoản thu, hoàn, công nợ và phân bổ bảo hiểm phải đối chiếu được trước và sau. Điều chỉnh tài chính cần nghiệp vụ riêng, không dùng sửa tên người bệnh để che sai lệch.
7. **Không dùng thao tác hành chính thay phê duyệt chuyên môn:** nhân viên quản lý hồ sơ không được sửa nội dung hay xác nhận lại kết quả thay người có thẩm quyền tại đơn vị thực hiện.
8. **Không đóng ca khi còn liên kết sai đang được sử dụng:** nếu có dữ liệu chưa phân định, phải có người phụ trách, phạm vi hạn chế và điều kiện xử lý tiếp; không ghi toàn bộ ca là “đã tách xong”.

## 4. Nhận diện sự cố và khoanh vùng sử dụng

Các dấu hiệu thường gặp gồm người bệnh thấy lượt khám không phải của mình, thông tin nhân thân mâu thuẫn sau gộp, hai người đang được phục vụ ở hai vị trí nhưng có cùng mã hiển thị, hoặc thu ngân thấy khoản thu không khớp với lượt thực tế.

Khi tiếp nhận phản ánh, cần mở **ca gộp nhầm** có mã riêng. Không yêu cầu nhân viên tự sửa từng màn hình trước rồi mới ghi nhận sự cố. Ca cần ghi tối thiểu:

- Mã gộp nghi vấn, hai hồ sơ nguồn, mã đang hiển thị và thời điểm gộp.
- Người báo, dấu hiệu phát hiện, dữ liệu bị nghi ngờ; hạn chế đưa thông tin nhạy cảm không cần thiết vào phần mô tả chung.
- Những lượt đang hoạt động, dịch vụ chưa hoàn thành, kết quả đã phát hành, khoản thu và giao dịch bảo hiểm liên quan.
- Hệ thống hoặc kênh đã nhận dữ liệu: tiếp nhận, dịch vụ, viện phí, cổng người bệnh, tích hợp và bản in.
- Người điều phối và phạm vi thao tác tạm hạn chế.

### Khoanh vùng không đồng nghĩa với ngừng phục vụ

Tạm dừng gộp tiếp, sửa định danh hàng loạt, chuyển các dữ liệu nghi vấn và phát hành tiếp những tài liệu chưa xác minh đúng chủ thể. Các màn hình liên quan cần có cảnh báo đủ rõ cho người được phân quyền, nhưng không hiển thị dữ liệu của người kia cho người bệnh.

Nếu cơ sở vẫn phải tiếp nhận hoặc phục vụ, quy trình ngoại lệ phải xác minh người thực tế, sử dụng mã hoặc lượt tạm được kiểm soát và ghi rõ quan hệ với ca sự cố. Không ép nhân viên tiếp tục dùng định danh đang sai, cũng không để một lệnh khóa chung làm mất khả năng tiếp nhận. Việc tổ chức phục vụ và quyết định chuyên môn tuân theo người có thẩm quyền của cơ sở; bài học chỉ mô tả kiểm soát định danh và luồng dữ liệu.

Phạm vi hạn chế phải có người phê duyệt, thời hạn rà soát và điều kiện mở lại. Tránh để hồ sơ bị khóa vô thời hạn chỉ vì một tài liệu chưa phân định được.

## 5. Lập bản đối chiếu cho từng dữ liệu

### 5.1. Bắt đầu từ danh sách ảnh hưởng đầy đủ

Danh sách không chỉ bao gồm những dữ liệu tồn tại trước lúc gộp. Phải tìm cả:

- Dữ liệu có sẵn được chuyển sang mã giữ lại.
- Dữ liệu tạo mới sau gộp dưới mã chung.
- Dữ liệu nhập muộn nhưng phản ánh một lần phục vụ trước gộp.
- Bản in, tệp đã tải, thông báo, yêu cầu bảo hiểm và hệ thống ngoài đã nhận bản sai.
- Liên kết bắc cầu: một kết quả nằm dưới chỉ định, chỉ định dưới lượt khám; một khoản thu có thể thanh toán nhiều dòng dịch vụ.

Không chọn hàng loạt theo quy tắc “trước giờ gộp thuộc A, sau giờ gộp thuộc B”. Thời gian chỉ giúp khoanh vùng, không chứng minh danh tính.

### 5.2. Mẫu hàng đối chiếu

| Trường | Nội dung cần có |
|---|---|
| Mã đối tượng và loại | Mã lượt, chỉ định, kết quả, dòng phí hoặc chứng từ; không chỉ ghi tên tài liệu |
| Liên kết trước gộp / hiện tại | Mã người bệnh, mã lượt và đối tượng cha, nếu có |
| Thời điểm tạo / thời điểm nghiệp vụ | Phân biệt ngày nhập với ngày phục vụ thực tế |
| Bằng chứng chủ thể | Phiếu tiếp nhận đã xác minh, lịch sử tạo chỉ định, mã mẫu/lần thực hiện, chứng từ nguồn |
| Đích đề nghị | Hồ sơ A, hồ sơ B, hoặc chờ xác minh; không ép chọn khi chưa đủ căn cứ |
| Cách xử lý | Sửa liên kết, lập phiên bản thay thế, điều chỉnh phân bổ, giữ nguyên hoặc xác minh tiếp |
| Ảnh hưởng dây chuyền | Đối tượng con, quyền xem, tài chính, tích hợp, bản đã gửi |
| Người xác nhận và phê duyệt | Vai trò, thời điểm, căn cứ phê duyệt |
| Kết quả thực hiện | Thành công, bị từ chối, chờ hệ thống nhận, lỗi cần xử lý; có mã thao tác để đối chiếu |

### 5.3. Cân nhắc bằng chứng và xung đột

Bằng chứng mạnh là chuỗi sự kiện nhất quán từ người đã được xác minh tại tiếp nhận đến lượt, chỉ định và lần thực hiện. Một nhãn in lại sau gộp có thể đã mang tên sai nên không được mặc nhiên xem là nguồn đáng tin hơn hồ sơ nguồn.

Nếu các nguồn mâu thuẫn, ghi rõ mâu thuẫn và giao đúng đơn vị kiểm tra. Ví dụ, mã chỉ định trỏ tới lượt của B nhưng phiếu bàn giao lại trỏ tới A thì nhân viên hồ sơ không tự chọn một nguồn để chuyển kết quả. Đối tượng đó ở trạng thái chờ xác minh, chưa được phát hành tiếp cho một trong hai người.

Việc liên kết lại một chỉ định phải kéo theo rà soát các kết quả và dòng phí liên quan, nhưng **không tự động kết luận** rằng mọi đối tượng con đều đúng. Cần kiểm tra liên kết chéo hoặc nhập sai độc lập. Khoản thanh toán nhiều dịch vụ được tách theo phân bổ của từng dòng, không nhân đôi chứng từ thu.

## 6. Quy trình tách lại có phê duyệt và kiểm soát phát sinh

```mermaid
flowchart TD
    A["Phát hiện và mở ca gộp nhầm"] --> B["Khoanh vùng sử dụng và xác minh hai người"]
    B --> C["Lập danh sách ảnh hưởng và bản đối chiếu từng đối tượng"]
    C --> D{"Đủ bằng chứng cho phần đề nghị?"}
    D -- Chưa --> E["Chờ xác minh, giao người phụ trách và hạn chế phù hợp"]
    E --> C
    D -- Có --> F["Phê duyệt kế hoạch tách và xử lý hệ quả"]
    F --> G["Kiểm tra phát sinh mới, thực hiện theo phần được duyệt"]
    G --> H["Đối chiếu dữ liệu, quyền xem, tài chính và nơi nhận"]
    H --> I{"Đủ điều kiện nghiệm thu?"}
    I -- Chưa --> J["Giữ trạng thái đang khắc phục, xử lý chênh lệch"]
    J --> H
    I -- Có --> K["Mở lại sử dụng và đóng ca có bằng chứng"]
```

### Bước 1. Xác nhận là hai người khác nhau

Bộ phận tiếp nhận hoặc quản lý định danh kiểm tra theo phương thức xác minh được cơ sở phê duyệt. Ghi kết luận và tham chiếu bằng chứng cần thiết, không thu thập thêm thông tin nhạy cảm ngoài nhu cầu. Nếu chưa khẳng định được, đây vẫn là ca nghi vấn, chưa đủ điều kiện thực hiện tách theo giả định hai người.

### Bước 2. Chốt phạm vi đề nghị và điểm kiểm tra

Lưu danh sách đối tượng bị ảnh hưởng cùng phiên bản hoặc mốc cập nhật gần nhất, trạng thái nghiệp vụ, tổng tiền và các nơi đã nhận. Có thể khôi phục các mã nguồn nếu hệ thống hỗ trợ; nếu phải cấp mã mới, phải có bảng ánh xạ và lý do. Mã nguồn cũ không được tái sử dụng cho người không liên quan.

Đọc trước kế hoạch thay đổi phải cho thấy dữ liệu nào sẽ chuyển, dữ liệu nào giữ nguyên, dữ liệu nào chưa xử lý, chứng từ nào cần thay thế và người bệnh nào mất hoặc nhận quyền xem. “Tách hồ sơ” không được là một nút bấm không có danh sách tác động.

### Bước 3. Phê duyệt đúng phạm vi

Người có thẩm quyền quản lý định danh phê duyệt ánh xạ hồ sơ. Đơn vị thực hiện xác nhận các chỉ định, kết quả thuộc phạm vi của mình. Tài chính phê duyệt điều chỉnh phân bổ, hoàn tiền và hồ sơ bảo hiểm. Bộ phận phụ trách quyền truy cập kiểm tra việc ngừng chia sẻ sai. Một người phê duyệt định danh không mặc nhiên có quyền phê duyệt tất cả các phần còn lại.

Có thể xử lý phần đã rõ trong khi phần khác chờ xác minh nếu hệ thống hỗ trợ tách theo phạm vi và không tạo liên kết mâu thuẫn. Phần chưa rõ phải được liệt kê riêng; trạng thái ca là “đang khắc phục” chứ chưa hoàn tất.

### Bước 4. Kiểm tra thay đổi mới trước khi thực hiện

Giữa lúc lập kế hoạch và thực hiện có thể có khoản thu mới, kết quả vừa phát hành hoặc lượt vừa tiếp nhận. Nếu dữ liệu thay đổi, phần liên quan phải được đối chiếu lại và phê duyệt lại khi vượt phạm vi đã duyệt. Không áp dụng một danh sách cũ chỉ vì nó đã được ký.

Trong giai đoạn thực hiện, nghiệp vụ cần ngăn thay đổi xung đột đối với những đối tượng đang sửa, đồng thời duy trì luồng ngoại lệ tiếp nhận đã xác định. Ghi người chịu trách nhiệm xử lý các phát sinh trong khoảng này.

### Bước 5. Thực hiện với khả năng tiếp tục khi lỗi

Nếu hệ thống gồm nhiều phân hệ, không giả định tất cả cập nhật cùng một thời điểm. Mỗi phần có trạng thái và kết quả xác nhận riêng. Ví dụ: quản lý hồ sơ đã đổi liên kết nhưng cổng người bệnh chưa cập nhật thì phải tiếp tục chặn hiển thị sai, chưa được báo hoàn tất.

Mỗi yêu cầu tách và mỗi điều chỉnh tài chính cần một mã duy nhất. Gửi lại sau lỗi phải nhận biết phần đã làm để không tách hai lần, phát hành hai phiên bản thay thế hoặc hoàn tiền hai lần. Đây là yêu cầu nghiệp vụ về **không lặp tác động**, dù cách triển khai kỹ thuật có thể khác nhau.

### Bước 6. Nghiệm thu trước khi mở lại

Đối chiếu theo từng hàng đã duyệt, không chỉ nhìn tên ở đầu hồ sơ. Kiểm tra các lượt đang hoạt động, dịch vụ, kết quả, khoản thu, phân bổ bảo hiểm và quyền xem thực tế. Chỉ mở lại phần đủ điều kiện. Hồ sơ kết thúc ca phải nêu rõ dữ liệu còn chờ và người phụ trách nếu có; trường hợp đó không được ghi “toàn bộ đã hoàn tất”.

## 7. Xử lý các hệ quả dễ bị bỏ sót

### 7.1. Lịch hẹn và lượt khám

Lịch hẹn của hai người có cùng thời gian không tự động là đặt trùng. Cần xét người được hẹn, nguồn lực, loại dịch vụ và quy tắc năng lực phục vụ. Nếu hệ thống đã đánh dấu hoặc hủy lịch của B do tưởng là lịch trùng của A, việc tách hồ sơ không tự khôi phục chỗ hẹn: phải kiểm tra chỗ còn trống và trạng thái tiếp nhận, sau đó xử lý theo quy trình lịch hẹn.

Một lượt đã được tiếp nhận cần được liên kết lại đúng người, giữ mã lượt và các sự kiện phục vụ. Không tạo bản sao lượt để tránh sửa liên kết, vì có thể sinh hai lượt tính phí hoặc hai bộ kết quả.

### 7.2. Chỉ định và kết quả đã trả

Nếu chỉ định và chuỗi thực hiện xác định rõ thuộc B nhưng bản kết quả đã hiển thị nhân thân A, cần phân biệt:

- Sửa liên kết chỉ định và kết quả về B.
- Đơn vị có thẩm quyền lập phiên bản hoặc chứng từ thay thế, nêu lý do sửa thông tin chủ thể và tham chiếu bản trước.
- Bản trước không còn được trình bày như bản đang hiệu lực; lịch sử được giữ trong khu vực phân quyền phù hợp.
- Nếu nội dung kết quả không thay đổi, ghi rõ chỉ sửa thông tin hành chính. Nếu cần thay đổi nội dung, phải qua quy trình chuyên môn riêng, không gộp ngầm vào thao tác tách hồ sơ.
- Xác định nơi đã nhận bản sai và xử lý thông báo, thay thế hoặc xác nhận tiếp nhận bản sửa theo thẩm quyền. Không hứa xóa được mọi bản đã tải hay bản giấy.

Nếu đã lộ thông tin của B cho A, xóa liên kết hiển thị hiện tại là chưa đủ. Ca phải được chuyển cho người phụ trách bảo mật/quyền riêng tư để đánh giá và xử lý theo quy trình cơ sở. Thông báo cho từng người không được vô tình tiết lộ thêm danh tính hoặc dữ liệu của người còn lại.

### 7.3. Dịch vụ đã thu tiền nhưng đã hủy

Cần tách ba trạng thái: dịch vụ đã hủy, dòng phí đã điều chỉnh và tiền đã hoàn. Chúng không phải một sự kiện duy nhất.

Ví dụ, người bệnh đã nộp 200.000 đồng cho dịch vụ chưa thực hiện, sau đó hủy hợp lệ. Tách hồ sơ cần đưa khoản phải hoàn về đúng hồ sơ/lượt, không làm sống lại dịch vụ và không tự tạo một lần hoàn mới nếu đã có giao dịch hoàn. Người nhận hoàn cũng cần kiểm tra theo chứng từ và quy trình, vì người nộp có thể là người thanh toán thay.

Nếu dịch vụ đã thực hiện, không được giả định có thể hủy hoàn toàn chỉ để giải quyết nhầm mã. Đơn vị phụ trách phải xác định nghiệp vụ điều chỉnh phù hợp, giữ dấu vết thực hiện và chứng từ liên quan.

### 7.4. Bảo hiểm và bên chịu viện phí

Không chuyển quyền lợi của A sang B khi chuyển chỉ định. Mỗi dòng dịch vụ phải kiểm tra người được bảo hiểm và điều kiện của lượt tương ứng. Cần ghi riêng phần người bệnh chịu, phần bên bảo hiểm dự kiến hoặc đã chấp nhận, phần bên thứ ba khác và phần chưa xác định.

Nếu yêu cầu thanh toán đã gửi dưới danh tính sai, phải ghi mã yêu cầu và trạng thái phản hồi, xử lý thu hồi/điều chỉnh theo kênh của bên thanh toán rồi đối chiếu xác nhận. Gửi một bản mới không tự làm bản cũ hết hiệu lực. Nếu chưa được chấp nhận thì không gọi đó là “bảo hiểm đã thanh toán”. Không mặc nhiên chuyển mọi phần bị từ chối sang người bệnh chỉ vì thao tác tách đã hoàn tất.

### 7.5. Thuốc và các dữ liệu phục vụ khác

Nếu có phiếu cấp phát, hoàn trả thuốc hoặc dịch vụ liên quan, đối chiếu định danh nguồn, lượt, chứng từ và trạng thái giao nhận tương tự các đối tượng khác. Không xóa một lần cấp phát đã xảy ra và không tự cấp phát lần nữa sau tách. Các quyết định liên quan chuyên môn được chuyển đến người có thẩm quyền; thao tác hành chính không đưa ra hướng dẫn sử dụng thuốc hay điều trị.

## 8. Phân quyền, nhật ký và bằng chứng kết thúc

### Ma trận trách nhiệm minh họa

| Vai trò | Được làm trong phạm vi phân công | Không được tự làm |
|---|---|---|
| Tiếp nhận | Báo sự cố, xác minh nhân thân, đối chiếu lịch hẹn/lượt | Gộp hoặc tách hàng loạt theo số điện thoại |
| Quản lý định danh | Lập ánh xạ, điều phối kế hoạch, thực hiện hoặc phê duyệt theo quyền | Kết luận chủ thể của kết quả khi bằng chứng mâu thuẫn |
| Đơn vị thực hiện dịch vụ | Xác nhận chuỗi chỉ định/thực hiện, xử lý phiên bản kết quả theo thẩm quyền | Sửa khoản thu hay quyền lợi bảo hiểm |
| Thu ngân/kế toán | Đối chiếu tiền, điều chỉnh phân bổ, hoàn theo quyền | Đổi người của chỉ định chỉ để khớp số tiền |
| Bộ phận bảo hiểm | Xác minh phần chi trả, xử lý yêu cầu sai với bên thanh toán | Gán quyền lợi từ hồ sơ A cho B |
| Quản trị hệ thống | Thực hiện thay đổi được duyệt, giám sát tích hợp và truy cập | Tự quyết dữ liệu chưa rõ thuộc người nào |
| Người phụ trách bảo mật/quyền riêng tư | Đánh giá truy cập sai, kiểm soát kênh chia sẻ và xử lý sự cố | Dùng thông báo sửa sai để tiết lộ thêm hồ sơ của người kia |

Nên tách người đề nghị và người phê duyệt đối với thay đổi định danh, kết quả hoặc tiền có rủi ro cao. Nếu quy mô cơ sở buộc một người kiêm nhiệm, phải có cơ chế phê duyệt hoặc hậu kiểm độc lập được quy định rõ, không bỏ qua vì nhân sự ít.

Quyền xem ca sửa sai cũng cần giới hạn. Người phụ trách một dịch vụ chỉ cần thấy phần liên quan và bằng chứng đủ dùng; không phải mọi nhân viên đều được mở toàn bộ hai hồ sơ. Nhật ký kỹ thuật và nhật ký nghiệp vụ không được trở thành bản sao hồ sơ nhạy cảm mà ai cũng đọc được.

Một nhật ký đủ dùng cần có mã ca, mã gộp, mã đối tượng, liên kết trước/sau, lý do, tham chiếu bằng chứng, người yêu cầu, người phê duyệt, người thực hiện, thời điểm, kết quả xử lý và mã liên quan ở hệ thống nhận. Truy cập, xuất dữ liệu và thay đổi quyền cũng phải có dấu vết phù hợp.

Có thể tham khảo [FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html) để phân biệt dấu vết nguồn tạo hoặc sửa một phiên bản với [FHIR R4 AuditEvent](https://www.hl7.org/fhir/R4/auditevent.html) phục vụ nhật ký sự kiện an ninh và truy cập. Đây là hai nhu cầu bổ sung nhau: biết ai lập bản thay thế không đủ chứng minh tài khoản A đã mất quyền tải, và nhật ký truy cập không thay thế căn cứ phân định chủ thể.

Bằng chứng đóng ca gồm bản đối chiếu đã thực hiện, số liệu tài chính trước/sau, phiên bản kết quả đang hiệu lực, xác nhận cập nhật từ nơi nhận và kiểm tra quyền xem. Cần kiểm tra các ánh xạ mã cũ: một hệ thống ngoài tiếp tục dùng ánh xạ gộp sai có thể lại đưa dữ liệu của B vào A ở lần đồng bộ sau.

## 9. Sản phẩm mẫu: ca SEP-017

### 9.1. Dữ kiện ban đầu

Ngày giả lập 15/06/2030, cơ sở ghi nhận hai người khác nhau theo quy trình xác minh nội bộ:

| Nội dung | Người A | Người B |
|---|---|---|
| Tên giả lập | Nguyễn Ngọc Mai | Trần Lan Anh |
| Năm sinh giả lập | 1990 | 1985 |
| Mã hồ sơ trước gộp | P-A | P-B |
| Số liên hệ | Cùng một số của người liên hệ gia đình, không dùng làm bằng chứng đồng nhất | Như A |
| Lịch hẹn | H-A, 09:00, bàn phục vụ 1 | H-B, 09:00, bàn phục vụ 2 |
| Lượt khám đã tiếp nhận | V-A | V-B |

Lúc 09:10, sự kiện M-017 gộp nhầm P-B vào P-A vì nhân viên dựa vào số liên hệ. Mã P-A trở thành mã hiển thị chung. Hai lịch hẹn đã được tiếp nhận, nhưng H-B bị gắn cờ “nghi trùng” sau gộp, chưa bị hủy. Không có quy tắc cấm hai người khác nhau dùng hai bàn phục vụ tại cùng thời điểm.

Lúc 10:00, cơ sở phát hiện và mở ca SEP-017. Các đơn vị xác nhận chắc chắn: V-A thuộc A; V-B thuộc B. Các dữ liệu dưới đây có mã gốc được giữ, dù màn hình hiện tại đều hiển thị P-A.

### 9.2. Danh sách dịch vụ và tiền cần đối chiếu

Đơn vị: đồng. Các phần chi trả đã được kiểm tra theo quy ước nội bộ của ca giả lập; bên bảo hiểm chưa nhận yêu cầu và chưa trả tiền.

| Chỉ định | Lượt đúng | Giá dịch vụ | Trạng thái | Phần bảo hiểm theo quy ước | Phần người bệnh khi còn hiệu lực | Thu thực tế |
|---|---|---:|---|---:|---:|---:|
| O-A-11 | V-A | 300.000 | Đã thực hiện | 180.000 | 120.000 | TX-A1: 120.000, A đã nộp |
| O-A-12 | V-A | 200.000 | Chưa thực hiện, đã hủy hợp lệ lúc 09:30 | 0 | 0 sau hủy | TX-A2: 200.000, A đã nộp trước hủy; chưa hoàn |
| O-B-21 | V-B | 500.000 | Đã thực hiện | 300.000 | 200.000 | TX-B1: 200.000, B đã nộp |
| O-B-22 | V-B | 400.000 | Đã thực hiện | 0 | 400.000 | TX-B2: 400.000, B đã nộp |

Dòng phí của O-A-12 đã có bút toán hủy tương ứng, nên giá trị tính phí còn hiệu lực bằng 0. Yêu cầu hoàn RF-A2 trị giá 200.000 đã được lập nhưng ở trạng thái chờ duyệt, chưa có giao dịch chi tiền. Không có phí hủy trong ca này. Việc tách không được tạo thêm yêu cầu hoàn thứ hai.

### 9.3. Kết quả và dữ liệu phát sinh sau gộp

- R-B-22 thuộc O-B-22. Chuỗi mã chỉ định và lần thực hiện được đơn vị dịch vụ xác nhận thuộc B. Bản kết quả phiên bản 1 phát hành lúc 09:40 mang nhân thân A do lấy từ mã hiển thị chung. Nội dung kết quả không thay đổi trong tình huống này. Tài khoản cổng của A đã xem bản đó; tài khoản của B chưa nhận được.
- Tài liệu DOC-X được nhập lúc 09:45 vào mã chung. Nguồn gửi không có mã lượt hoặc chỉ định đủ tin cậy. Chưa xác định được tài liệu thuộc A hay B. DOC-X không phải dịch vụ tính phí và không được cộng vào bảng tiền.
- Không có lần cấp phát thuốc trong ca này.
- Không có yêu cầu thanh toán bảo hiểm nào đã gửi ra ngoài. Không giả định có khoản hoàn hay khoản bảo hiểm đã nhận ngoài dữ kiện trên.

### 9.4. Yêu cầu đặt ra cho sản phẩm mẫu

1. Lập ánh xạ xử lý H-A, H-B, V-A, V-B, bốn chỉ định, bốn chứng từ thu, RF-A2, R-B-22 và DOC-X.
2. Chỉ ra phần có thể thực hiện sau phê duyệt và phần chưa đủ bằng chứng. Giải thích vì sao không chuyển mọi dữ liệu sau 09:10 về B.
3. Thiết kế cách thay thế bản kết quả sai nhân thân mà vẫn giữ dấu vết và chấm dứt quyền xem sai.
4. Tính giá trị dịch vụ còn hiệu lực, tiền người bệnh đã nộp, tiền phải hoàn và phần bảo hiểm của từng người sau tách. Phân biệt tiền đã thu với phần bảo hiểm chưa thu.
5. Đề xuất điều kiện đóng ca. Nếu DOC-X chưa xác minh được, trạng thái nào phản ánh trung thực công việc còn lại?

## 10. Sản phẩm đầu ra và phân tích thiết kế ca SEP-017

### 10.1. Ánh xạ và hành động mong đợi

Bảng dưới là kế hoạch đích và quy tắc xử lý mẫu, **không phải xác nhận đã thực thi**. Mỗi hàng cần bổ sung tham chiếu phê duyệt đúng phạm vi, người thực hiện và bằng chứng đọc lại theo mẫu ở mục 5.2; không đánh dấu thành công chỉ vì đích đề nghị đã rõ.

| Dữ liệu | Bằng chứng trong ca giả lập | Đích/liên kết đúng | Hành động và giới hạn sau phê duyệt |
|---|---|---|---|
| P-A | Kết luận xác minh A và mã nguồn | Hồ sơ riêng của A | Giữ mã; lưu quan hệ lịch sử M-017/SEP-017, không xóa sự kiện gộp |
| P-B | Kết luận xác minh B và mã nguồn | Hồ sơ riêng của B | Phục hồi quan hệ định danh; kiểm tra ánh xạ cũ không đẩy B trở lại A |
| H-A | Lịch của A, bàn 1, đã tiếp nhận | A | Giữ giờ 09:00 và trạng thái; không tạo lịch mới |
| H-B | Lịch của B, bàn 2, đã tiếp nhận | B | Giữ giờ 09:00; rà soát rồi gỡ cờ nghi trùng sai có lưu vết |
| V-A | Tiếp nhận đã xác minh A | A, giữ H-A nếu có liên kết nguồn | Giữ mã và lịch sử tiếp nhận |
| V-B | Tiếp nhận đã xác minh B | B, giữ H-B nếu có liên kết nguồn | Giữ mã; kiểm tra liên kết dịch vụ, không tạo bản sao lượt |
| O-A-11 | Chuỗi chỉ định thuộc V-A | V-A, A | Giữ trạng thái đã thực hiện; đối chiếu dòng phí và dữ liệu con |
| O-A-12 | Chuỗi chỉ định V-A và bút toán hủy | V-A, A | Giữ đã hủy; phí hiệu lực 0, không phục hồi dịch vụ |
| O-B-21 | Chuỗi chỉ định thuộc V-B | V-B, B | Giữ đã thực hiện; kiểm tra dữ liệu con trước xác nhận chuyển |
| O-B-22 | Chuỗi chỉ định và lần thực hiện của B | V-B, B | Giữ đã thực hiện; rà soát R-B-22 và dòng phí |
| TX-A1 | A nộp 120.000 cho O-A-11 | A, dòng phí O-A-11 | Giữ mã, số thu và dấu vết tên hiển thị tại lúc thu nếu có |
| TX-A2 | A nộp 200.000 trước hủy O-A-12 | A, tham chiếu O-A-12/RF-A2 | Không dùng bù cho B; giữ thu gốc và nghĩa vụ hoàn |
| TX-B1 | B nộp 200.000 cho O-B-21 | B, dòng phí O-B-21 | Sửa phân bổ theo chứng từ; không thu lại hoặc sao chép phiếu |
| TX-B2 | B nộp 400.000 cho O-B-22 | B, dòng phí O-B-22 | Giữ mã và số thu; không chuyển theo tên hiện tại của hồ sơ chung |
| RF-A2 | Một yêu cầu 200.000 đang chờ duyệt | A, TX-A2/O-A-12 | Tiếp tục yêu cầu đã có; chưa ghi đã chi, không tạo yêu cầu thứ hai |
| R-B-22 | O-B-22 và lần thực hiện xác nhận B | O-B-22, V-B, B | Đơn vị có thẩm quyền thay bản sai nhân thân; giữ phiên bản 1 trong lịch sử hạn chế truy cập |
| DOC-X | Nguồn thiếu mã lượt/chỉ định tin cậy | Chờ xác minh | Không vào cổng A hoặc B; giữ nguồn, thời điểm, người phụ trách và hạn xử lý; không xóa |

DOC-X là ví dụ cho thấy thời điểm tạo không đủ xác định chủ thể. Tương tự, O-A-12 hủy sau gộp vẫn thuộc A và việc hủy vẫn hợp lệ. Không đưa nó về B hay mở lại chỉ vì xảy ra trong khoảng mã hiển thị bị dùng chung.

Với R-B-22, kế hoạch cần nêu rõ phiên bản 1 bị thay thế do sai thông tin nhân thân; phiên bản 2 thuộc B và ghi nội dung không đổi. Không sửa đè phiên bản 1 như thể chưa từng trả sai. Phải dừng quyền xem bản của B từ tài khoản A, kiểm tra hiển thị và đường dẫn tải đang còn hiệu lực, xử lý thông tin đã lộ theo người phụ trách. Không chuyển cả lịch sử truy cập của A thành của B chỉ vì kết quả được liên kết lại.

### 10.2. Đối chiếu tiền sau tách, trước khi chi hoàn

| Chỉ tiêu | A | B | Tổng |
|---|---:|---:|---:|
| Giá trị dịch vụ còn hiệu lực | 300.000 | 900.000 | 1.200.000 |
| Phần bảo hiểm theo quy ước, chưa thu | 180.000 | 300.000 | 480.000 |
| Phần người bệnh chịu | 120.000 | 600.000 | 720.000 |
| Tiền người bệnh đã nộp | 320.000 | 600.000 | 920.000 |
| Khoản chờ hoàn | 200.000 | 0 | 200.000 |
| Tiền đã nộp sau khi trừ khoản phải hoàn | 120.000 | 600.000 | 720.000 |

Các phép kiểm tra:

```text
Dịch vụ còn hiệu lực = 300.000 + 0 + 500.000 + 400.000 = 1.200.000
Phân bổ chịu phí     = 480.000 bảo hiểm + 720.000 người bệnh = 1.200.000
Tiền đã thu          = 120.000 + 200.000 + 200.000 + 400.000 = 920.000
Tiền áp dụng ròng    = 920.000 - 200.000 phải hoàn = 720.000
```

“Tiền áp dụng ròng” là số kiểm tra phân bổ, không có nghĩa cơ sở đã chi hoàn. Trước khi RF-A2 thực sự được chi, quỹ vẫn ghi nhận đã thu 920.000 và chưa có khoản chi hoàn; đồng thời tồn tại nghĩa vụ hoàn 200.000. Sau khi hoàn thành đúng một lần, tổng chi hoàn bằng 200.000 và số tiền thu ròng bằng 720.000. Phải có chứng từ chi và xác nhận tương ứng mới được cập nhật trạng thái đã hoàn.

Khoản 480.000 là phần bảo hiểm dự kiến đề nghị theo quy ước đã xác minh của bài, **không phải tiền bảo hiểm đã nhận**. Tách hồ sơ không tạo yêu cầu mới hai lần hoặc làm mất căn cứ đề nghị của đúng người. Nếu quyền lợi thực tế chưa xác định, cần thể hiện phần chờ xác minh thay vì dùng bảng này như một kết luận được hưởng.

### 10.3. Trạng thái ca hợp lý

Sau khi phần đã rõ được xử lý và đối chiếu thành công, có thể mở lại sử dụng cho các đối tượng đã xác minh theo phê duyệt. Ca SEP-017 vẫn là **đang khắc phục** nếu DOC-X chưa phân định, việc xử lý lộ thông tin chưa được xác nhận hoặc các nơi nhận chưa hoàn tất thay thế bản sai.

Khoản hoàn đang chờ duyệt không được ghi là đã hoàn. Nếu cơ sở cho phép đóng phần sửa định danh trong khi quy trình hoàn tiền tiếp tục độc lập, phải có liên kết tới đầu việc tài chính còn mở, người phụ trách và trạng thái thật. Không tuyên bố “mọi hệ quả đã giải quyết”. Với tiêu chí đóng toàn bộ ca trong bài tập này, cần đối chiếu xong dữ liệu chờ, quyền xem, bản kết quả và các đầu việc tài chính liên quan.

### 10.4. Vì sao chọn thiết kế này?

1. **Một hàng cho mỗi đối tượng thay vì một lệnh chuyển cả hồ sơ:** 17 đối tượng trong bảng có căn cứ và trạng thái khác nhau. Cách này phát hiện được O-A-12 vẫn thuộc A dù hủy sau gộp, đồng thời không ép DOC-X về một người khi chưa có bằng chứng.
2. **Tách phiên bản hiệu lực khỏi lịch sử và quyền xem:** bản R-B-22 mới phục vụ đúng B; bản cũ giữ lý do thay thế trong phạm vi hạn chế. Nhật ký A đã xem không được đổi sang B, vì việc sửa liên kết không thay đổi sự kiện đã lộ thông tin.
3. **Tách phân bổ chịu phí khỏi luồng tiền:** tổng dịch vụ 1.200.000 không được so trực tiếp với thu tiền 920.000 rồi kết luận thiếu thu. Phải xét 480.000 bảo hiểm chưa thu và nghĩa vụ hoàn 200.000; điều này ngăn ghi bảo hiểm đã trả hoặc chi hoàn hai lần.
4. **Nghiệm thu theo phạm vi, không đóng ca theo tên hiển thị:** phần có bằng chứng được mở lại theo duyệt, nhưng DOC-X, quyền xem và tiền hoàn còn mở phải có người nhận trách nhiệm. Đây là nhánh ngoại lệ có thể theo dõi được, không phải bỏ qua dữ liệu khó xử lý.

Đầu ra bàn giao của ví dụ gồm bảng 17 đối tượng, bảng tiền trước chi hoàn, quy tắc thay phiên bản R-B-22, phân quyền ở mục 8 và các tình huống chấp nhận ở mục 11. Nhãn trạng thái mẫu sau khi chỉ xử lý phần đã rõ là **đang khắc phục**, kèm danh sách việc còn mở; chỉ dùng **đã hoàn tất** khi đạt tiêu chí đóng toàn bộ ca đã nêu.

## 11. Kiểm chứng yêu cầu bằng các tình huống chấp nhận

Các phép kiểm chứng dùng dữ liệu giả lập và vai trò thử nghiệm, không dùng hồ sơ thật để thử gộp rồi tách.

| Tình huống | Kỳ vọng cần quan sát |
|---|---|
| Hai người có cùng số liên hệ | Không được kết luận cùng người chỉ dựa vào số đó; yêu cầu xác minh và phê duyệt phù hợp |
| Hai lịch 09:00 ở hai bàn, hai người khác nhau | Không tự hủy một lịch vì cùng giờ; cờ trùng sai sau gộp được xử lý có dấu vết |
| Thêm một yêu cầu đặt lặp cho đúng cùng người, cùng lượt hẹn và cùng nguồn lực | Áp dụng quy tắc phát hiện trùng của cơ sở, cho thấy cảnh báo hoặc quyết định được phân quyền; không dùng tình huống này để xóa lịch của người còn lại |
| Tách chỉ định có kết quả và dòng phí | Màn hình liên quan không còn hiển thị dữ liệu chéo; mã kết quả, dòng phí và lịch sử vẫn truy vết đúng chuỗi |
| Kết quả đã phát hành sai nhân thân | Có bản thay thế được phê duyệt, bản cũ không còn hiệu lực, lịch sử được giữ; tài khoản A không còn mở dữ liệu của B |
| DOC-X không đủ bằng chứng | Không tự chuyển, không sao chép cho cả hai; có trạng thái chờ và người chịu trách nhiệm |
| O-A-12 đã hủy, RF-A2 chưa chi | Không mở lại dịch vụ; số phải hoàn vẫn 200.000; không xuất hiện yêu cầu hoàn mới |
| Gửi lại cùng yêu cầu tách hoặc hoàn sau lỗi | Phần đã làm được nhận biết; không nhân đôi lịch sử hiệu lực, tiền chi hoặc yêu cầu thanh toán |
| Có thu thêm tiền sau khi kế hoạch được duyệt | Phát hiện kế hoạch không còn khớp; yêu cầu đối chiếu lại phần bị ảnh hưởng trước thực hiện |
| Hồ sơ đã tách nhưng cổng chưa nhận cập nhật | Không thông báo hoàn tất; tiếp tục hạn chế hiển thị sai và theo dõi xác nhận |
| Tài khoản thu ngân thử sửa nội dung kết quả | Bị từ chối; sự kiện bị ghi nhận phù hợp, không có thay đổi nội dung |
| Hệ thống ngoài gửi lại mã đã gộp | Ánh xạ không đẩy dữ liệu B trở lại A; trường hợp chưa xác định được đưa vào luồng xử lý ngoại lệ |
| Đã chi hoàn rồi nhưng phiên làm việc bị ngắt | Khi tiếp tục, nhận biết chứng từ chi đã có và không hoàn thêm lần nữa |

Đối chiếu cần kiểm tra cả mặt đúng và mặt không được xảy ra: B nhìn thấy dữ liệu của B là chưa đủ nếu A vẫn tải được cùng dữ liệu qua một đường dẫn cũ. Tương tự, tổng tiền đúng là chưa đủ nếu khoản thu của A đang được dùng để thanh toán cho B mà không có căn cứ.

## 12. Hồ sơ bàn giao và các sai lầm cần tránh

Một bộ bàn giao nghiệp vụ nên đủ để đơn vị vận hành thực hiện và người kiểm tra tái hiện quyết định:

- Kết luận xác minh hai người và nguyên nhân gộp nhầm, không đưa thừa dữ liệu nhận dạng vào bản phổ biến rộng.
- Danh sách đối tượng trước/sau, phần chưa rõ, bằng chứng và người phê duyệt từng phạm vi.
- Quy tắc giữ lịch sử, thay thế tài liệu, sửa liên kết và xử lý thông tin đã gửi.
- Phân quyền thực hiện, phê duyệt, xem ca và mở lại sử dụng.
- Bảng đối chiếu tiền, khoản chờ hoàn, phần bảo hiểm và trạng thái thực thu/thực chi.
- Trạng thái ở từng phân hệ, nơi nhận, xử lý lỗi và cách tiếp tục không lặp tác động.
- Kết quả kiểm chứng bằng dữ liệu giả lập và bằng chứng nghiệm thu.

Các sai lầm quan trọng cần loại bỏ là xóa bản gộp khỏi lịch sử; chuyển tất cả dữ liệu theo thời gian; dùng khoản thu để suy ra người được phục vụ; sửa đè kết quả đã phát hành; tạo lượt, phiếu thu hoặc yêu cầu hoàn mới chỉ để tránh sửa liên kết; và đóng ca chỉ vì tên ở màn hình chính đã đúng.

**Điểm chốt:** một ca tách lại đạt yêu cầu khi từng dữ liệu có đích hoặc trạng thái chờ được kiểm soát, quyền truy cập không còn lẫn người, các chứng từ và phiên bản truy vết được, tiền và quyền lợi được đối chiếu theo đúng bên chịu, đồng thời công việc còn mở được ghi nhận trung thực. Hai mã hồ sơ xuất hiện trở lại chỉ là bước đầu, không phải bằng chứng rằng hậu quả của gộp nhầm đã được xử lý.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gộp hoặc phân tách dựa vào cùng số điện thoại | Nhầm thông tin liên hệ với danh tính; người trong một gia đình bị lẫn lịch, kết quả | Dùng phương thức xác minh được duyệt, ghi căn cứ cho từng người. Sai: cùng số nên cùng người → Đúng: cùng số chỉ mở nghi vấn |
| Chuyển tất cả dữ liệu tạo sau giờ gộp về B | Dùng thời gian thay chuỗi bằng chứng; cả dịch vụ hợp lệ của A cũng bị chuyển | Lập từng hàng với mã lượt, chỉ định và nguồn thực hiện; O-A-12 vẫn thuộc A, DOC-X vẫn chờ |
| Tạo lại lượt hoặc phiếu thu để tránh sửa liên kết | Bỏ mất quan hệ nguồn và tạo hai lần nghĩa vụ, dịch vụ hoặc thu tiền | Giữ mã gốc, sửa liên kết theo kế hoạch đã duyệt; kiểm tra trước/sau không tăng số lượt hay số chứng từ thu |
| Sửa đè kết quả sai nhân thân rồi xóa bản cũ | Không còn biết bản nào đã gửi cho ai; mất căn cứ xử lý lộ thông tin | Đơn vị được quyền lập bản thay thế nêu lý do, liên hệ phiên bản trước; kiểm tra cả quyền tải cũ và lịch sử truy cập |
| Coi hủy dịch vụ là đã hoàn tiền | Ba trạng thái dịch vụ, dòng phí và giao dịch chi bị gộp thành một; quỹ và công nợ sai | Đối chiếu riêng trạng thái hủy, bút toán phí và chứng từ chi; RF-A2 chờ duyệt không được ghi đã hoàn |
| Chuyển phần bảo hiểm theo mã hồ sơ đang hiển thị | Lấy danh tính sai để áp quyền lợi, hoặc coi khoản dự kiến là tiền đã nhận | Xác minh người được bảo hiểm và lượt, tách phần từng bên chịu với trạng thái gửi/chấp nhận/thực nhận; không tự đẩy phần bị từ chối sang người bệnh |
| Đóng ca khi màn hình chính đã có hai tên đúng | Không kiểm tra dữ liệu con, cổng hoặc ánh xạ tích hợp; dữ liệu có thể lại lẫn ở lần đồng bộ sau | Đọc lại từng đối tượng, thử quyền cho cả A/B bằng tài khoản giả lập và lấy xác nhận nơi nhận; có DOC-X chưa rõ thì giữ việc mở và trạng thái trung thực |

## Bài thực hành

Bốn ca dưới đây độc lập, đều dùng dữ liệu giả lập và không cộng giao dịch giữa các ca. Đầu ra là tài liệu yêu cầu và phép kiểm chứng, không thao tác gộp/tách trên hồ sơ thật.

### Bài 1. Ánh xạ danh tính và cờ trùng lịch

Ca ID-101 có P-M và P-N là hai người khác nhau đã được tiếp nhận xác minh, dùng chung số điện thoại gia đình. H-M lúc 08:00 ở bàn 1 thuộc M; H-N lúc 08:00 ở bàn 2 thuộc N. Hai lịch đều đã tiếp nhận, không vượt năng lực phục vụ. V-M thuộc M, V-N thuộc N; O-N1 có chuỗi tạo chỉ định xác nhận thuộc V-N. Sau gộp nhầm, mọi đối tượng hiển thị P-M và H-N bị gắn cờ nghi trùng, chưa hủy. Chưa có khoản thu hoặc kết quả phát hành.

**Đầu ra:** Lập bảng đích cho bảy đối tượng P-M, P-N, H-M, H-N, V-M, V-N, O-N1; nêu bằng chứng, người cần phê duyệt và hai phép kiểm chứng lịch/lượt không bị nhân đôi. Giải thích vì sao không hủy H-N.

### Bài 2. Hủy dịch vụ đã thu tiền và tiếp tục sau lỗi

Ca FIN-102 có P-K/V-K được xác minh. O-K1 giá 250.000 đồng, bảo hiểm bằng 0, chưa thực hiện và đã hủy hợp lệ, không phí hủy. Dòng phí đã điều chỉnh về 0; TX-K1 thu 250.000 từ K; RF-K1 cùng số tiền đang chờ duyệt. Sau tách có người đề xuất tạo yêu cầu hoàn mới. Ở mốc sau của **cùng ca**, kế toán xác nhận chứng từ CHI-K1 đã chi đúng 250.000 cho RF-K1 nhưng giao diện bị ngắt trước khi hiện thành công. Không có khoản thu hay chi nào khác.

**Đầu ra:** Lập trạng thái dịch vụ, phí, yêu cầu hoàn và tiền ở hai mốc trước chi/sau CHI-K1; xác định số đã thu, số đã chi, nghĩa vụ hoàn còn lại và tiền thu ròng tại mỗi mốc. Viết một tiêu chí Given–When–Then cho việc tiếp tục sau lỗi, chỉ rõ ai được phê duyệt và căn cứ để không chi hai lần.

### Bài 3. Bản kết quả sai chủ thể và tài liệu chưa rõ

Ca RPT-103 có P-U và P-W là hai người khác nhau đã xác minh. V-W/O-W1/lần thực hiện được đơn vị dịch vụ xác nhận thuộc W. R-W1 phiên bản 1 lấy tên U do gộp nhầm; nội dung không thay đổi trong bài. Tài khoản U đã tải bản đó, W chưa được nhận. DOC-Q nhập cùng ngày vào mã chung nhưng hai nguồn đang mâu thuẫn về chủ thể, chưa có kết luận xác minh. Không cung cấp dữ liệu tiền và không yêu cầu suy ra khoản thu.

**Đầu ra:** Lập bảng xử lý R-W1 và DOC-Q; mô tả quyền phê duyệt, quan hệ phiên bản và phạm vi xem sau sửa. Nêu ít nhất ba kiểm tra, gồm cả tài khoản không được xem và đường dẫn tải cũ; xác định trạng thái ca và đầu việc xử lý thông tin đã lộ.

### Bài 4. Tổng hợp tiền từng bên và kế hoạch hết hiệu lực một phần

Ca INT-104 có P-C/V-C và P-D/V-D được xác minh, cả hai trước đó bị hiển thị dưới P-C. Mọi số tiền tính bằng đồng:

| Chỉ định / lượt | Giá còn hiệu lực | Bên bảo hiểm chịu theo quy ước | Bên thứ ba khác chịu | Người bệnh chịu | Đã thu từ người bệnh |
|---|---:|---:|---:|---:|---|
| O-C1 / V-C | 600.000 | 360.000 | 0 | 240.000 | TX-C1: 240.000 từ C |
| O-D1 / V-D | 400.000 | 0 | 100.000 | 300.000 | TX-D1: 300.000 từ D |

Hai dịch vụ đã thực hiện. Các phần chi trả được xác minh theo quy ước giả lập, chưa gửi yêu cầu cho bảo hiểm/bên thứ ba và chưa nhận tiền từ họ. DOC-Z thiếu bằng chứng chủ thể. Kế hoạch được duyệt lúc 12:00; lúc 12:05 phát sinh TX-D2 thu thêm 50.000 từ D, đã xác nhận người nộp nhưng chưa xác định khoản được thanh toán. Chưa chi hoàn, không có dịch vụ hoặc nghĩa vụ phí mới.

**Đầu ra:** (1) Lập bảng đích/trạng thái cho mười đối tượng gồm hai hồ sơ, hai lượt, hai chỉ định, ba chứng từ thu và DOC-Z. (2) Tính tổng phí, phần từng bên chịu, thu tiền và khoản chưa phân bổ của từng người. (3) Nêu phần kế hoạch phải đối chiếu lại, người phê duyệt và điều kiện xử lý 50.000, không tự kết luận đã hoàn. (4) Viết hai tiêu chí chấp nhận về phát sinh mới và đóng ca.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### Bài 1

| Đối tượng | Đích | Căn cứ và xử lý |
|---|---|---|
| P-M | M | Kết luận xác minh M; giữ lịch sử gộp/sửa |
| P-N | N | Kết luận xác minh N; phục hồi quan hệ riêng sau duyệt |
| H-M | M | Lịch bàn 1 đã tiếp nhận, giữ 08:00 và mã lịch |
| H-N | N | Lịch bàn 2 đã tiếp nhận, gỡ cờ trùng sai có lưu vết |
| V-M | M | Tiếp nhận đã xác minh, không tạo lượt mới |
| V-N | N | Tiếp nhận đã xác minh, giữ chuỗi lịch/lượt |
| O-N1 | V-N, N | Chuỗi tạo chỉ định được xác nhận, rà soát dữ liệu con nếu phát sinh |

Quản lý định danh phê duyệt ánh xạ; người phụ trách lịch/tiếp nhận xác nhận trạng thái lịch và lượt; đơn vị dịch vụ xác nhận O-N1 trong phạm vi của mình. Hai phép kiểm chứng: giữ đúng hai lịch đã tiếp nhận với hai bàn và không phát sinh lịch thứ ba; giữ đúng hai mã lượt với O-N1 chỉ thuộc V-N, không có bản sao. H-N không bị hủy vì khác người, khác nguồn lực và không vượt năng lực, dù cùng giờ và cùng số liên hệ.

### Bài 2

| Chỉ tiêu | Trước chi | Sau CHI-K1 được xác nhận |
|---|---:|---:|
| Giá trị phí còn hiệu lực | 0 | 0 |
| Tiền đã thu theo TX-K1 | 250.000 | 250.000 |
| Tiền đã chi hoàn lũy kế | 0 | 250.000 |
| Nghĩa vụ hoàn còn lại | 250.000 | 0 |
| Tiền thu ròng thực tế | 250.000 | 0 |

O-K1 vẫn đã hủy và dòng phí vẫn bằng 0 ở cả hai mốc. RF-K1 ban đầu chờ duyệt, sau đó ghi đã chi theo CHI-K1 đã được kế toán xác nhận, không tạo RF mới. Tài chính phê duyệt hoàn theo quy trình, xác minh người nhận theo chứng từ; phê duyệt tách định danh không thay thế quyền đó.

**Given** RF-K1 có CHI-K1 đã xác nhận chi 250.000, **When** nhân viên tiếp tục cùng yêu cầu sau ngắt giao diện, **Then** hệ thống nhận diện giao dịch đã có, hiển thị kết quả đối chiếu và không phát sinh chứng từ chi hay yêu cầu hoàn thứ hai. Chứng từ thực chi quyết định trạng thái tiền, không phải màn hình báo lỗi.

### Bài 3

| Đối tượng | Đích / trạng thái | Xử lý và thẩm quyền |
|---|---|---|
| R-W1 | O-W1/V-W/W theo chuỗi thực hiện | Đơn vị có thẩm quyền phê duyệt phiên bản 2 sửa nhân thân, nội dung không đổi, có lý do và tham chiếu bản 1; quản lý định danh phê duyệt sửa liên kết |
| DOC-Q | Chờ xác minh, chưa gán cho U/W | Giữ nguồn mâu thuẫn, người phụ trách và hạn xử lý; giao đơn vị có căn cứ nguồn xác minh tiếp, không sao chép cho cả hai |

Bản R-W1 phiên bản 1 không còn hiệu lực nhưng còn trong lịch sử hạn chế; không sửa đè hoặc chuyển sự kiện U đã tải thành W đã tải. Sao chép DOC-Q vào cả hai hồ sơ không giải quyết xung đột mà tạo thêm hai nơi hiển thị có thể sai.

- Người quản lý quyền kiểm tra: W xem/tải đúng bản 2; U không truy cập được kết quả của W qua danh sách, tìm kiếm hoặc đường dẫn tải cũ; nhân viên không có nhiệm vụ không xem được bản lịch sử. Nơi nhận xác nhận phiên bản hiệu lực, không chỉ xác nhận đã nhận yêu cầu cập nhật.
- Bản U đã tải không thể bảo đảm thu hồi chỉ bằng xóa liên kết. Người phụ trách bảo mật/quyền riêng tư tiếp nhận đánh giá và xử lý theo quy trình; thông báo được duyệt không tiết lộ thêm dữ liệu của người kia. Ca vẫn đang khắc phục do DOC-Q và việc xử lý hệ quả còn mở, kể cả khi liên kết R-W1 đã đúng.

### Bài 4

| Đối tượng | Đích/trạng thái đề nghị | Căn cứ và giới hạn |
|---|---|---|
| P-C | C | Nhân thân đã xác minh, giữ lịch sử |
| P-D | D | Nhân thân đã xác minh, phục hồi riêng theo duyệt |
| V-C | C | Lượt nguồn đã xác minh |
| V-D | D | Lượt nguồn đã xác minh |
| O-C1 | V-C, C | Dịch vụ đã thực hiện, phí 600.000 |
| O-D1 | V-D, D | Dịch vụ đã thực hiện, phí 400.000 |
| TX-C1 | C, dòng O-C1 | Thu 240.000, giữ mã chứng từ |
| TX-D1 | D, dòng O-D1 | Thu 300.000, không chuyển sang C |
| TX-D2 | Khoản D nộp, chờ xác định phân bổ | Giữ thu 50.000, không gán cho dịch vụ C hoặc tự tăng phí D |
| DOC-Z | Chờ xác minh | Chưa gán cho C/D, có người phụ trách |

| Chỉ tiêu | C | D | Tổng |
|---|---:|---:|---:|
| Phí còn hiệu lực | 600.000 | 400.000 | 1.000.000 |
| Bảo hiểm chịu theo quy ước, chưa thu | 360.000 | 0 | 360.000 |
| Bên thứ ba chịu, chưa thu | 0 | 100.000 | 100.000 |
| Người bệnh chịu | 240.000 | 300.000 | 540.000 |
| Người bệnh đã nộp | 240.000 | 350.000 | 590.000 |
| Đã phân bổ vào phần người bệnh chịu | 240.000 | 300.000 | 540.000 |
| Tiền chưa phân bổ | 0 | 50.000 | 50.000 |

Kiểm tra: 360.000 + 100.000 + 540.000 = 1.000.000; 590.000 = 540.000 đã phân bổ + 50.000 chưa phân bổ. Chưa có chi hoàn và chưa nhận tiền bảo hiểm hoặc bên thứ ba. 50.000 không làm tăng nghĩa vụ phí của D; tài chính cần xác minh mục đích khoản nộp, quyết định phân bổ hợp lệ hoặc lập quy trình hoàn theo thẩm quyền, chưa được ghi đã hoàn.

Phần tài chính của D trong kế hoạch 12:00 đã lỗi thời vì thiếu TX-D2: đối chiếu lại chứng từ, số tiền và phạm vi tác động, xin phê duyệt lại phần thay đổi. Không phải tự động hủy toàn bộ phần C đã kiểm chứng nếu không bị ảnh hưởng. Quản lý định danh duyệt liên kết; tài chính duyệt phân bổ/hoàn; đơn vị phụ trách chi trả xác nhận phần bảo hiểm và bên thứ ba, không giả định một quyền duyệt bao phủ mọi việc.

- **Given** bản kế hoạch chốt lúc 12:00, **When** phát hiện TX-D2 lúc 12:05 chưa có trong danh sách, **Then** chặn thực hiện phần tài chính D theo bản cũ, ghi chênh lệch và yêu cầu đối chiếu/phê duyệt lại trước khi tiếp tục phần đó.
- **Given** DOC-Z chưa phân định và TX-D2 chưa xử lý dứt điểm, **When** các tên hồ sơ đã hiển thị riêng đúng, **Then** không đóng toàn bộ ca; giữ việc chờ có chủ trách nhiệm và chỉ mở lại phạm vi đủ điều kiện theo duyệt. Tổng tiền đúng không thay thế kiểm tra từng chủ thể và quyền xem.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tách lại không đồng nghĩa khôi phục cơ sở dữ liệu về thời điểm trước gộp?
2. Thời điểm tạo một tài liệu chứng minh được điều gì và không chứng minh được điều gì về chủ thể?
3. Vì sao người nộp tiền không nhất thiết là người có chỉ định hoặc kết quả?
4. Giữ bản kết quả cũ để truy vết có đồng nghĩa tiếp tục cho tài khoản từng nhận nhầm xem bản đó không?
5. Phân hệ hồ sơ đã báo thành công nhưng cổng người bệnh chỉ xác nhận nhận yêu cầu cập nhật: có đủ bằng chứng đóng ca không? Vì sao?
6. Tổng tiền trước/sau không thay đổi đã đủ kết luận phân tách tài chính đúng chưa? Cần thêm phép kiểm tra gì?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. **Không đồng nghĩa:** sau gộp có thể có phục vụ, thu tiền và kết quả hợp lệ. Khôi phục toàn bộ có thể làm mất sự kiện đúng; phải sửa liên kết từng đối tượng và giữ lịch sử.
2. **Chỉ hỗ trợ khoanh vùng thời gian:** ngày nhập không quyết định người được phục vụ, nhất là tài liệu nhập muộn. Cần mã lượt, chỉ định, nguồn thực hiện và bằng chứng nhân thân nhất quán; thiếu thì chờ xác minh.
3. **Có thanh toán thay:** người thân hoặc bên khác có thể nộp hộ. Chủ thể dịch vụ dựa trên chuỗi tiếp nhận/thực hiện, còn người nộp và người nhận hoàn được xác minh theo chứng từ tài chính riêng.
4. **Không:** bản cũ cần lưu trong lịch sử có phân quyền, không tiếp tục là bản hiệu lực trên cổng nhận sai. Truy vết phải cùng tồn tại với chấm dứt quyền xem sai, không phải đổi lấy quyền riêng tư của người còn lại.
5. **Chưa đủ:** xác nhận tiếp nhận yêu cầu không chứng minh quyền xem đã đổi hay bản sai không còn tải được. Cần xác nhận hoàn tất từ nơi nhận và kiểm tra truy cập thực tế bằng tài khoản thử nghiệm phù hợp.
6. **Chưa đủ:** thu của A có thể bị phân bổ cho B mà tổng vẫn bằng nhau. Cần đối chiếu từng chứng từ với dòng phí/lượt/chủ thể, trạng thái hoàn và phần từng bên chịu, đồng thời kiểm tra số thực thu/thực chi riêng.

</details>

## Checklist nghiệm thu

- [ ] Kết luận hai người khác nhau có tham chiếu bằng chứng và người xác minh, không dựa riêng số điện thoại hoặc thời điểm nhập.
- [ ] Mỗi đối tượng ảnh hưởng có một hàng đối chiếu, đích có căn cứ hoặc trạng thái chờ, liên kết trước/sau và bằng chứng đọc lại.
- [ ] Lịch hẹn và lượt giữ mã nguồn, trạng thái tiếp nhận; cờ trùng sai được xử lý có vết, không tạo lịch/lượt thay thế ngoài quy trình.
- [ ] Phạm vi phê duyệt định danh, kết quả, tài chính và quyền xem khớp người có thẩm quyền; yêu cầu vượt quyền bị từ chối khi kiểm thử.
- [ ] Phát sinh mới sau thời điểm duyệt được phát hiện; phần kế hoạch bị ảnh hưởng được đối chiếu và duyệt lại trước thực hiện.
- [ ] Kết quả sai nhân thân có bản thay thế, lý do, người phê duyệt và quan hệ phiên bản; bản cũ không bị sửa đè và không còn là bản hiệu lực.
- [ ] Tài khoản đúng xem được dữ liệu đúng, tài khoản nhận nhầm không truy cập được qua danh sách và đường dẫn tải cũ; lịch sử truy cập không bị đổi chủ.
- [ ] Mỗi dòng phí xác định đúng phần người bệnh, bảo hiểm, bên thứ ba hoặc chờ xác minh; khoản dự kiến không bị ghi là tiền đã nhận.
- [ ] Dịch vụ đã hủy vẫn hủy, phí điều chỉnh và nghĩa vụ hoàn khớp chứng từ; yêu cầu hoàn và tiền chi không nhân đôi khi gửi lại sau lỗi.
- [ ] Từng nơi nhận và ánh xạ tích hợp đã xác nhận trạng thái đúng; thử thông điệp mã cũ không làm dữ liệu quay về người sai.
- [ ] Dữ liệu chưa rõ và hệ quả lộ thông tin có chủ trách nhiệm, phạm vi hạn chế, hạn rà soát và trạng thái việc còn mở, không bị che bởi nhãn đã hoàn tất.
- [ ] Bộ bàn giao có bảng tiền trước/sau, dấu vết M-017/SEP-017 hoặc mã ca tương ứng và kết quả kiểm chứng bằng dữ liệu giả lập, không hồ sơ thật.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ thiết kế định danh, truy vết và kiểm soát an toàn; không thay thế quy trình phê duyệt, pháp luật hoặc hợp đồng chi trả áp dụng tại cơ sở. Các bảng và số tiền trong bài là ví dụ giả lập, không phải yêu cầu triển khai bắt buộc của FHIR.

1. [ONC — 2025 SAFER Guide: Patient Identification](https://healthit.gov/wp-content/uploads/2025/01/Safer-Guide-6.-Patient-Identification-Final.pdf). Tra cứu phần giới thiệu và thực hành 3.2 về theo dõi, khắc phục hồ sơ trùng hoặc lẫn dữ liệu người bệnh; dùng để rà soát an toàn quy trình, không làm căn cứ mức hưởng bảo hiểm.
2. [HL7 FHIR R4 — Patient](https://www.hl7.org/fhir/R4/patient.html). Tra cứu Patient.link, mục 8.1.4 về liên kết hồ sơ và 8.1.9 về giới hạn đặc tả gộp; phân biệt quan hệ định danh với việc chuyển từng dữ liệu liên quan.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html). Tra cứu nguồn tạo/sửa, tác nhân và phiên bản đích để thiết kế dấu vết thay thế kết quả hoặc sửa liên kết.
4. [HL7 FHIR R4 — AuditEvent](https://www.hl7.org/fhir/R4/auditevent.html). Tra cứu sự kiện truy cập, tác nhân, kết quả xử lý và giới hạn quyền đọc nhật ký, phục vụ đối chiếu quyền xem sau tách.
