# Sửa thông tin hành chính sau khi đã phát hành kết quả hoặc chứng từ

> **Trọng tâm bài học:** Sửa thông tin hành chính sau phát hành phải theo dõi cả hồ sơ hiện hành, bản tài liệu đã giao và phần tiền từng bên chịu, không chỉ ô dữ liệu trên màn hình. **Nguyên tắc cốt lõi:** Giữ đúng chủ thể, tách phiên bản nội dung kết quả khỏi phiên bản bản thể hiện, và chỉ đóng yêu cầu khi các hạng mục bắt buộc đã được đối chiếu có lưu vết.

## Mục tiêu học tập

- Phân biệt sửa hồ sơ gốc với xử lý tài liệu đã phát hành.
- Phân loại lỗi hành chính thông thường, nghi vấn sai danh tính và thay đổi có tác động tài chính.
- Lần theo các đối tượng liên quan để không bỏ sót lịch hẹn, lượt khám, kết quả, chứng từ hoặc yêu cầu bảo hiểm.
- Mô tả phê duyệt, lưu vết, phát hành bản thay thế và xử lý lỗi đồng bộ.
- Kiểm chứng rằng sửa thông tin không âm thầm chuyển kết quả sang người khác, đổi số tiền hoặc xóa dấu vết.

## Tình huống nghiệp vụ

Một người bệnh phát hiện ngày sinh trên phiếu kết quả không đúng sau khi đã nhận bản giấy và thanh toán phần viện phí của mình. Nhân viên tiếp nhận sửa ngày sinh trong hồ sơ người bệnh. Màn hình tiếp nhận đã đúng, nhưng tệp kết quả cũ vẫn chứa thông tin sai, chứng từ thu tiền giữ bản chụp cũ, còn hồ sơ yêu cầu bảo hiểm có thể đã được gửi đi.

Vấn đề không còn là sửa một ô dữ liệu. Cơ sở y tế phải xác định **thông tin nào sai, thuộc người nào, xuất hiện trên những bản đã phát hành nào, ai được duyệt sửa và việc sửa có làm thay đổi trách nhiệm thanh toán hay không**. Bản gốc đã phát hành phải được nhận diện và quản lý, không bị thay âm thầm bằng một tệp khác có cùng mã phiên bản.

Bài học tập trung vào vận hành hồ sơ người bệnh, lượt khám, chỉ định, kết quả và viện phí. Không hướng dẫn chẩn đoán hoặc điều trị. Toàn bộ mã, người, dữ kiện và quy tắc xử lý dưới đây là **giả lập để học tập**, không phải quy định pháp luật, quy tắc bảo hiểm thực tế hay hướng dẫn sử dụng một hệ thống cụ thể. Khi triển khai, cơ sở phải xác nhận quy tắc của từng đơn vị phát hành và từng loại chứng từ.

## 1. Sáu đối tượng không được coi là một

| Đối tượng | Ý nghĩa trong quy trình | Ví dụ mã giả lập | Điều phải giữ rõ khi sửa |
|---|---|---|---|
| Hồ sơ người bệnh | Danh tính quản lý lâu dài và thông tin hành chính hiện hành | `P-GL-041` | Đổi tên/ngày sinh không đồng nghĩa đổi chủ thể của các lần khám |
| Lịch hẹn | Dự kiến sử dụng một khung giờ, nguồn lực hoặc loại dịch vụ | `A-GL-120` | Sửa số liên hệ không tự tạo, hủy hoặc chuyển khung hẹn |
| Lượt khám | Một lần tiếp nhận cụ thể, gắn nơi khám và trạng thái xử lý | `V-GL-220` | Lượt đã đóng không tự mở lại chỉ vì hồ sơ gốc thay đổi |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ trong lượt khám | `O-GL-230` | Không đổi trạng thái thực hiện hoặc người được chỉ định bằng thao tác sửa hành chính |
| Kết quả | Nội dung chuyên môn gắn với chỉ định, có trạng thái và phiên bản riêng | `R-GL-301` | Không sửa nội dung chuyên môn để chữa lỗi tên hoặc ngày sinh |
| Chứng từ/tài liệu phát hành | Bản thể hiện đã cung cấp cho người nhận: phiếu kết quả, chứng từ tài chính… | `D-KQ-301`, `D-TC-411` | Có bản chụp thông tin, số phiên bản, thời điểm phát hành và lịch sử phân phối |

Một kết quả có thể có nhiều bản thể hiện. Ví dụ, `R-GL-301` phiên bản nội dung 1 được trình bày trên `D-KQ-301` bản 1. Nếu chỉ sửa ngày sinh ở phần đầu phiếu, kết quả chuyên môn vẫn là phiên bản nội dung 1, trong khi bản thể hiện có thể trở thành bản 2. Nếu nội dung chuyên môn sai, phải chuyển sang quy trình điều chỉnh kết quả có người có thẩm quyền phụ trách; không sử dụng nhãn “sửa hành chính” để bỏ qua kiểm soát đó.

Tương tự, chứng từ thu tiền, hóa đơn và hồ sơ đề nghị bảo hiểm không phải một đối tượng duy nhất. Chúng có thể cùng tham chiếu một khoản phí nhưng có trạng thái phát hành, đối tác nhận và cách điều chỉnh khác nhau.

### Thông tin hiện hành và bản chụp khi phát hành

Cần tách hai cách nhìn:

- **Thông tin hiện hành:** dữ liệu được xác minh mới nhất, dùng cho thao tác tiếp theo và hiển thị hồ sơ hiện tại.
- **Thông tin tại thời điểm phát hành:** các trường đã được đưa vào một tài liệu cụ thể khi tài liệu đó được phát hành.

Ví dụ, ngày sinh hiện hành sau sửa là `14/08/1992`, nhưng bản 1 đã phát hành thể hiện `14/08/1993`. Hệ thống cần giải thích được sự khác nhau này. Không nên dựng lại bản 1 từ dữ liệu hiện hành rồi vẫn gọi đó là “bản gốc”.

```mermaid
flowchart TD
    P["Hồ sơ P-GL-041"] --> A["Lịch hẹn A-GL-120"]
    P --> V["Lượt khám V-GL-220"]
    V --> O["Chỉ định O-GL-230"]
    O --> R["Kết quả R-GL-301: nội dung v1"]
    R --> D1["Phiếu D-KQ-301 bản 1: đã phát hành"]
    R --> D2["Phiếu D-KQ-301 bản 2: sửa hành chính"]
    D2 -. "Thay thế bản thể hiện" .-> D1
    V --> B["Khoản phí B-GL-410"]
    B --> TC["Chứng từ D-TC-411: theo loại chứng từ"]
    B --> CL["Hồ sơ quyền lợi CL-GL-510: trạng thái gửi riêng"]
```

Đường nối thể hiện quan hệ nghiệp vụ, không hàm ý một thao tác cập nhật hồ sơ sẽ tự cập nhật tất cả các nhánh.

## 2. Phân loại yêu cầu trước khi quyết định sửa

Một yêu cầu có thể chứa nhiều loại thay đổi. Phải tách rõ phần có thể xử lý hành chính và phần cần tuyến phê duyệt khác.

| Nhóm thay đổi | Ví dụ giả lập | Câu hỏi quyết định | Cách xử lý trong bài học |
|---|---|---|---|
| Sai cách ghi, vẫn là cùng một người | Sai dấu tên; lỗi gõ địa chỉ | Có đủ bằng chứng xác định cùng chủ thể không? | Sửa có phê duyệt và đánh giá tài liệu bị ảnh hưởng |
| Trường định danh nhạy cảm | Ngày sinh, mã giấy tờ xác minh | Chỉ sai cách nhập hay có thể nhầm sang người khác? | Xác minh tăng cường, không chỉ dựa vào lời nói hoặc một trường trùng |
| Cập nhật thông tin mới | Đổi nơi ở hoặc số liên hệ từ hôm nay | Thông tin cũ từng đúng hay đã sai ngay lúc phát hành? | Ghi thời điểm có hiệu lực; không mặc nhiên thay tài liệu lịch sử |
| Nghi vấn sai chủ thể | Kết quả có thể thuộc hồ sơ người khác | Quan hệ giữa người bệnh, lượt khám, chỉ định và kết quả đã được chứng minh chưa? | Dừng đường sửa đơn giản, chuyển xử lý sai liên kết/danh tính có kiểm soát |
| Thông tin bên chịu phí | Bên thanh toán, quyền lợi, hợp đồng bảo lãnh | Chỉ sai tên hiển thị hay làm thay đổi nghĩa vụ tiền? | Kết hợp tuyến tài chính/quyền lợi; không tự tính lại trong màn hình hồ sơ |
| Nội dung chuyên môn | Sửa một giá trị hoặc nhận xét trong kết quả | Có thay đổi nội dung chuyên môn không? | Chuyển quy trình điều chỉnh kết quả, giữ bản trước và lý do |

### Ba câu hỏi dễ bị bỏ quên

**Đây là lỗi tại quá khứ hay thay đổi từ hiện tại?** Người bệnh chuyển nhà sau ngày khám không chứng minh rằng địa chỉ trên chứng từ trước đó là sai. Một thay đổi hiện hành không tự tạo lý do phát hành lại toàn bộ lịch sử.

**Đây là sửa thuộc tính hay đổi chủ sở hữu?** Đổi ngày sinh của `P-GL-041` không được tự hiểu là chuyển kết quả từ `P-GL-042` về `P-GL-041`. Chuyển liên kết đòi hỏi xác minh riêng.

**Người yêu cầu có được yêu cầu việc này không?** Cần xác minh người bệnh hoặc tư cách đại diện được chấp nhận theo quy trình của cơ sở. Biết mã hồ sơ, có ảnh một phiếu kết quả hoặc gọi từ số liên hệ cũ chưa đủ để tự động được sửa hay nhận bản mới.

## 3. Các nguyên tắc bất biến của quy trình giả lập

Các quy tắc sau là hợp đồng nghiệp vụ của tình huống học tập:

1. Không xóa bản đã phát hành để che lỗi; lưu bản cũ trong phạm vi truy cập được phép và đánh dấu quan hệ với bản xử lý tiếp theo.
2. Không ghi đè tệp đã phát hành bằng tệp khác cùng mã phiên bản. Bản mới có mã hoặc phiên bản riêng, thời điểm phát hành mới và lý do rõ ràng.
3. Không sao chép chữ ký, dấu xác thực hoặc trạng thái ký của bản cũ sang nội dung mới. Nếu loại tài liệu cần ký/phê duyệt lại, phải thực hiện đúng bước đó trước khi phát hành bản mới.
4. Không đổi mã người bệnh, mã lượt khám, mã chỉ định hay chủ thể kết quả chỉ vì sửa thuộc tính hành chính. Nếu cần hợp nhất hoặc sửa liên kết, phải có nhánh nghiệp vụ được duyệt riêng.
5. Không đổi số tiền đã ghi nhận, xóa giao dịch thanh toán hoặc tự đổi bên chịu phí bằng thao tác sửa hồ sơ.
6. Không sửa ngược thời gian ghi nhận để làm như thông tin đã luôn đúng. Tách thời điểm thông tin có hiệu lực, thời điểm tiếp nhận yêu cầu và thời điểm hệ thống thực sự ghi thay đổi.
7. Không công bố dữ liệu trước và sau sửa cho người không có quyền. Lưu vết đầy đủ không có nghĩa tất cả nhân viên được xem mọi trường nhạy cảm.
8. Không đánh dấu hoàn tất khi còn tài liệu hoặc hệ thống đích thuộc phạm vi bắt buộc chưa xử lý xong. Ngoại lệ phải có người phê duyệt, lý do và việc còn chờ được thể hiện rõ.

Nếu một loại chứng từ không cho phép cơ chế “bản thay thế” như phiếu kết quả, hệ thống phải chuyển tới cơ chế phù hợp của loại chứng từ đó. Không áp một nút “in lại” cho mọi trường hợp.

## 4. Quy trình xử lý từ yêu cầu đến đối chiếu

### Bước 1. Tiếp nhận và xác minh phạm vi yêu cầu

Tạo một mã yêu cầu sửa, ghi người yêu cầu, quan hệ đại diện nếu có, trường cần sửa, lý do và nguồn chứng minh được chấp nhận. Dữ liệu chứng minh chỉ thu thập ở mức cần thiết; tham chiếu hồ sơ chứng minh thay vì sao chép tràn lan tài liệu nhạy cảm vào phần ghi chú.

Nhân viên cần đọc lại nội dung đề nghị để phân biệt “sửa ngày sinh đã nhập sai” với “thay số liên hệ kể từ hôm nay”. Nếu chưa xác minh được, lưu yêu cầu ở trạng thái chờ xác minh, không chỉnh dữ liệu và không gửi bản kết quả cho người yêu cầu.

### Bước 2. Định vị hồ sơ và lập danh sách tác động

Tra theo mã ổn định, không chỉ theo tên hiển thị. Với trường bị sửa, xác định:

- Các hồ sơ có dấu hiệu trùng; lịch hẹn còn hiệu lực có thể liên quan.
- Lượt khám, chỉ định và kết quả thuộc phạm vi thời gian của yêu cầu.
- Tài liệu đang là nháp, đã ký, đã phát hành hoặc đã được bản khác thay thế.
- Chứng từ tài chính, giao dịch thu/hoàn tiền và hồ sơ quyền lợi đã gửi.
- Nơi đã nhận: cổng người bệnh, bản giấy, kênh gửi được phép hoặc đối tác tích hợp.

Danh sách tác động không chỉ gồm tên tài liệu. Mỗi dòng cần mã, phiên bản, trạng thái, loại thông tin đã chụp, nơi nhận, người chịu trách nhiệm xử lý và kết quả xử lý dự kiến.

### Bước 3. Chọn phương án và phê duyệt

Người có thẩm quyền xác nhận cùng chủ thể, phạm vi trường được sửa, tài liệu cần xử lý lại và có hay không tác động tiền/quyền lợi. Người yêu cầu hoặc người nhập không tự phê duyệt trường định danh nhạy cảm trong tình huống học tập này.

Đối với tài liệu đã phát hành, kế hoạch cần nói rõ: giữ nguyên vì không bị ảnh hưởng; phát hành bản thay thế; thực hiện thủ tục điều chỉnh theo loại chứng từ; hoặc chờ xác minh bên nhận. “Cập nhật toàn bộ” là chỉ dẫn quá mơ hồ.

### Bước 4. Áp dụng thay đổi có kiểm soát

Trước khi ghi, kiểm tra hồ sơ và tài liệu có bị người khác cập nhật kể từ lúc duyệt không. Nếu phiên bản đã thay đổi, đánh giá lại thay vì ghi đè kết quả mới hơn.

Ghi giá trị trước/sau vào lịch sử có phân quyền; cập nhật dữ liệu hiện hành đã được duyệt. Với bản thể hiện cần thay thế, tạo bản mới từ dữ liệu đúng và liên kết tới bản cũ. Chỉ chuyển bản mới sang “đã phát hành” sau khi hoàn tất kiểm tra/phê duyệt cần thiết của loại tài liệu.

Không được coi việc lưu thành công hồ sơ gốc là bằng chứng rằng các tài liệu hoặc hệ thống đích cũng đã sửa xong.

### Bước 5. Xử lý phân phối và bản cũ

Đăng bản đúng ở kênh được phép, đánh dấu bản cũ đã bị thay thế trong hệ thống và ghi bản nào là bản hiện hành. Bản lưu trữ cũ không nên tiếp tục xuất hiện như tài liệu hiện hành trên cổng người bệnh; việc xem bản lịch sử tuân theo quyền được cấp.

Một bản giấy đã giao, tệp đã tải xuống hoặc thông điệp đã gửi không tự thay đổi theo cơ sở dữ liệu. Ghi nhận việc đã thông báo, yêu cầu trả/không dùng bản cũ hoặc xác nhận bên nhận đã cập nhật nếu quy trình của cơ sở yêu cầu và có kênh được phép. Không tuyên bố “đã thu hồi tất cả” khi chỉ mới đổi trạng thái trong hệ thống.

Việc gửi lại cho người bệnh hay bên thứ ba cần xác minh đúng người nhận và phạm vi được phép chia sẻ. Phát hành lại không phải lý do mở rộng danh sách người nhận.

### Bước 6. Đối chiếu và đóng yêu cầu

Kiểm tra dữ liệu hiện hành, quan hệ đối tượng, bản phát hành, trạng thái phân phối, chứng từ và số dư. Đóng yêu cầu khi mọi hạng mục bắt buộc đã hoàn tất. Nếu một hệ thống chưa phản hồi, giữ trạng thái xử lý một phần và giao người theo dõi, không ép tất cả thành công cho đẹp báo cáo.

```mermaid
flowchart TD
    N["Nháp yêu cầu"] --> X["Chờ xác minh"]
    X --> XOK["Đã xác minh"]
    XOK --> C["Chờ duyệt"]
    C --> D["Đã duyệt"]
    D --> AP["Đang áp dụng"]
    AP -->|Còn hạng mục lỗi| PART["Xử lý một phần"]
    AP -->|Đã xử lý đủ phạm vi| CHECK["Chờ đối chiếu"]
    PART --> FIX["Tiếp tục hoặc giải quyết việc còn thiếu"]
    FIX --> CHECK
    CHECK -->|Đủ bằng chứng nghiệm thu| DONE["Hoàn tất"]
    CHECK -->|Chưa đạt| PART
    X -->|Không đủ điều kiện, có lý do| REJECT["Từ chối, không áp dụng thay đổi"]
    C -->|Không được duyệt, có lý do| REJECT
```

Yêu cầu bị rút lại sau khi một số tài liệu đã phát hành bản mới không được giải quyết bằng cách xóa lịch sử yêu cầu. Phần đã thực hiện cần được đánh giá và xử lý tiếp bằng một quyết định có lưu vết.

## 5. Ma trận tác động theo trạng thái đối tượng

| Đối tượng/trạng thái | Hành động có thể được duyệt trong mô hình giả lập | Không được làm ngầm |
|---|---|---|
| Hồ sơ người bệnh hiện hành | Sửa trường đã xác minh, lưu lịch sử và thời điểm | Đổi chủ thể hoặc xóa hồ sơ nghi trùng |
| Lịch hẹn tương lai | Cập nhật thông tin liên hệ/hiển thị được duyệt; rà soát trùng nếu có hợp nhất | Tạo hẹn mới, đổi nguồn lực, hủy hẹn đang giữ chỗ |
| Lượt khám đang mở | Đồng bộ trường hành chính theo quy tắc đã thống nhất | Thay người được tiếp nhận hoặc xóa dấu vết tiếp nhận |
| Lượt khám đã đóng | Bổ sung liên kết yêu cầu sửa, xử lý trường được phép | Mở lại toàn bộ nghiệp vụ khám/thu phí |
| Kết quả chưa phát hành | Sửa phần hành chính theo quyền; xác minh lại bản chuẩn bị phát hành | Bỏ qua bước kiểm tra phát hành vì coi đây là lỗi nhỏ |
| Kết quả đã phát hành, chỉ sai phần đầu phiếu | Giữ nội dung chuyên môn; tạo bản thể hiện được phê duyệt lại | Sửa giá trị/nhận xét chuyên môn dưới nhãn sửa hành chính |
| Chứng từ tài chính chưa phát hành | Sửa thông tin nháp đúng quyền, kiểm tra tác động số tiền | Ghi lùi thời điểm hoặc coi bản nháp đã gửi là chưa từng gửi |
| Chứng từ tài chính đã phát hành | Chuyển người phụ trách chứng từ xử lý theo loại và trạng thái | Ghi đè bản cũ, dùng lại mã phiên bản hoặc xóa thanh toán |
| Hồ sơ quyền lợi chưa gửi | Sửa dữ liệu nguồn, kiểm tra lại phân bổ được duyệt trước khi gửi | Suy ra mức quyền lợi mới chỉ từ ngày sinh đã sửa |
| Hồ sơ quyền lợi đã gửi | Ghi bản đã gửi, lập yêu cầu xử lý tiếp với mã đối soát | Coi cập nhật nội bộ là bên bảo hiểm đã chấp nhận |

Một tài liệu ghi ngày sinh không nhất thiết có cùng quy tắc điều chỉnh với tài liệu khác cũng ghi ngày sinh. Loại tài liệu, thời điểm phát hành, trạng thái đối soát và bên nhận là các yếu tố cần được lưu trong mô hình nghiệp vụ.

## 6. Phân quyền và trách nhiệm

Bảng sau là phân công **giả lập**, không phải mô tả quyền mặc định của mọi cơ sở y tế.

| Vai trò | Được thực hiện trong phạm vi được giao | Không tự thực hiện |
|---|---|---|
| Tiếp nhận | Lập yêu cầu, xác minh bước đầu, xem thông tin cần cho định danh | Duyệt chính thay đổi định danh nhạy cảm mình nhập; sửa nội dung kết quả |
| Quản lý hồ sơ người bệnh | Duyệt sửa danh tính/hành chính, quyết định nhánh trùng hồ sơ theo thẩm quyền | Duyệt thay đổi chuyên môn hoặc tự quyết khoản hoàn tiền |
| Bộ phận phát hành kết quả | Kiểm tra liên kết chỉ định/kết quả, duyệt bản thể hiện mới theo quyền | Dùng sửa hành chính để hợp thức hóa sai nội dung chuyên môn |
| Tài chính/thu ngân được phân quyền | Kiểm tra chứng từ, giao dịch, khoản phải thu/hoàn và xử lý được duyệt | Xóa lịch sử thu tiền hoặc tự đổi quyền lợi bảo hiểm |
| Bộ phận quyền lợi/bảo hiểm | Kiểm tra bên chịu phí và trạng thái hồ sơ đã gửi | Cam kết bên bảo hiểm đã chấp nhận khi chưa có phản hồi |
| Quản trị kỹ thuật | Vận hành tác vụ đồng bộ được phê duyệt, khắc phục lỗi kỹ thuật có nhật ký | Tự quyết đúng/sai danh tính hoặc sửa trực tiếp để né quy trình |
| Kiểm tra/đối soát | Xem lịch sử cần thiết, đối chiếu yêu cầu với thay đổi thực tế | Sửa dữ liệu nghiệp vụ chỉ vì có quyền xem nhật ký |

Quyền không chỉ là “có vào được màn hình không”. Cần kiểm soát theo cơ sở, đơn vị, nhóm người bệnh, đối tượng, trường dữ liệu và hành động. Nhân viên cần sửa địa chỉ không vì thế được xem toàn bộ kết quả hoặc chứng minh tài chính của người bệnh.

Các cặp trách nhiệm nên tách trong tình huống này gồm người nhập và người duyệt sửa định danh; người đề nghị hoàn tiền và người phê duyệt hoàn; người vận hành kỹ thuật và người chấp nhận kết quả nghiệp vụ. Khi một người kiêm nhiệm do tổ chức nhỏ, quy tắc ngoại lệ và kiểm tra bù cần được phê duyệt rõ, không tự mở mọi quyền.

## 7. Sản phẩm mẫu: sửa ngày sinh sau phát hành

### 7.1. Dữ kiện ban đầu

Tất cả dữ liệu dưới đây là giả lập. Tên và địa chỉ là nhãn học tập; không sử dụng giấy tờ thật, số điện thoại thật hoặc mã bảo hiểm thật.

| Dữ kiện | Giá trị |
|---|---|
| Hồ sơ người bệnh | `P-GL-041`, tên `Người bệnh Giả lập An` |
| Ngày sinh đang ghi | `14/08/1993` |
| Ngày sinh được xác minh đúng | `14/08/1992` |
| Nguồn chứng minh | `EVID-GL-021`, tài liệu mô phỏng đã được người có quyền xác minh |
| Lượt khám | `V-GL-220`, đã đóng ngày `05/03/2030` |
| Chỉ định | `O-GL-230`, đã thực hiện, thuộc đúng người bệnh và lượt khám trên |
| Kết quả | `R-GL-301`, nội dung v1, đã duyệt; không yêu cầu sửa nội dung chuyên môn |
| Phiếu kết quả | `D-KQ-301`, bản 1, đã phát hành ngày `05/03/2030`, ghi ngày sinh sai |
| Phân phối phiếu | Một bản trên cổng người bệnh và một bản giấy đã giao |
| Khoản phí | `B-GL-410`, tổng `600.000 đồng` |
| Phân bổ được duyệt | Bên bảo hiểm `360.000 đồng`; người bệnh `240.000 đồng` |
| Thanh toán | Người bệnh đã trả `240.000 đồng`; bên bảo hiểm chưa thanh toán |
| Chứng từ tài chính | `D-TC-411`, bản 1, loại `phiếu xác nhận thanh toán mô phỏng`, đã phát hành, có ngày sinh sai |
| Hồ sơ quyền lợi | `CL-GL-510`, bản nháp chưa gửi |
| Yêu cầu sửa | `CR-GL-081`, tiếp nhận ngày `06/03/2030` |

Quy tắc riêng của ca này:

- Đã xác minh đây là cùng một người; không có yêu cầu chuyển kết quả sang hồ sơ khác.
- Ngày sinh sai do lỗi nhập từ đầu, không phải thông tin mới có hiệu lực từ ngày yêu cầu.
- Việc sửa ngày sinh **không thay đổi quyền lợi, giá dịch vụ hoặc phân bổ tiền** trong ca này. Đây là giả định đã được bộ phận phụ trách kiểm tra, không phải quy luật chung về bảo hiểm.
- Phiếu kết quả được phát hành bản thể hiện thay thế. Loại `phiếu xác nhận thanh toán mô phỏng` cũng cho phép bản thay thế thông tin hành chính, giữ nguyên tham chiếu giao dịch và số tiền. Không suy rộng quy tắc này cho hóa đơn hoặc mọi loại chứng từ.
- `CR-GL-081` phải xử lý hồ sơ hiện hành, hai tài liệu đã phát hành và bản nháp quyền lợi trước khi hoàn tất. Việc xử lý bản giấy được ghi nhận theo quy trình phân phối của cơ sở giả lập.

### 7.2. Phương án xử lý đúng

1. Tiếp nhận tạo `CR-GL-081`, đối chiếu nguồn `EVID-GL-021`, ghi trường trước/sau và danh sách tác động.
2. Quản lý hồ sơ duyệt ngày sinh đúng và phạm vi sửa. Bộ phận kết quả xác nhận liên kết `P-GL-041 → V-GL-220 → O-GL-230 → R-GL-301` không sai. Tài chính và bộ phận quyền lợi xác nhận không có thay đổi số tiền.
3. Cập nhật ngày sinh hiện hành của `P-GL-041`. Ghi mốc dữ kiện có hiệu lực cho lượt khám bị nhập sai, đồng thời giữ thời điểm thực sự ghi sửa là ngày `06/03/2030`; không thay nhật ký tiếp nhận của ngày trước.
4. Giữ `R-GL-301` nội dung v1. Tạo `D-KQ-301` bản 2 với ngày sinh đúng, lý do “sửa thông tin hành chính theo CR-GL-081”, tham chiếu bản 1 và hoàn tất kiểm tra/phê duyệt phát hành.
5. Tạo `D-TC-411` bản 2 theo quy tắc loại chứng từ mô phỏng. Bản mới vẫn tham chiếu cùng giao dịch thu `240.000 đồng`; không tạo thêm một giao dịch thu `240.000 đồng` chỉ vì có bản chứng từ mới.
6. Cập nhật ngày sinh trong `CL-GL-510` bản nháp, kiểm tra lại dữ kiện và giữ phân bổ đã duyệt. Không ghi hồ sơ đã gửi hoặc đã được chấp nhận.
7. Chuyển tài liệu hiện hành trên cổng sang bản 2; bảo quản bản 1 có nhãn đã bị thay thế, giới hạn quyền xem lịch sử. Ghi nhận việc hướng dẫn người nhận xử lý bản giấy cũ qua kênh được phép và trạng thái thực tế của việc này.
8. Đối chiếu các đối tượng và đóng yêu cầu khi đáp ứng đủ tiêu chí của ca.

### 7.3. Trạng thái cuối phải chứng minh được

| Hạng mục | Trước xử lý | Sau xử lý |
|---|---|---|
| Ngày sinh hiện hành | `14/08/1993` | `14/08/1992` |
| Mã hồ sơ/lượt/chỉ định | `P-GL-041` / `V-GL-220` / `O-GL-230` | Không đổi |
| Nội dung kết quả | `R-GL-301` v1 | Vẫn v1, không đổi nội dung |
| Phiếu kết quả | `D-KQ-301` bản 1 hiện hành | Bản 2 hiện hành; bản 1 được liên kết là đã bị thay thế |
| Chứng từ mô phỏng | `D-TC-411` bản 1 | Bản 2 đúng thông tin, bản 1 giữ lịch sử |
| Tiền đã thu của người bệnh | `240.000 đồng` | `240.000 đồng`, không thu thêm và không hoàn |
| Khoản người bệnh còn phải trả | `0 đồng` | `0 đồng` |
| Khoản bảo hiểm phải thanh toán theo phân bổ đã duyệt | `360.000 đồng` | `360.000 đồng`, vẫn chưa nhận thanh toán |
| Tổng phí | `600.000 đồng` | `600.000 đồng` |
| Hồ sơ quyền lợi | Nháp, chưa gửi | Nháp đã sửa dữ liệu, vẫn chưa gửi |

Phép đối chiếu của ca:

```text
Tổng phí được duyệt = phần bảo hiểm chịu + phần người bệnh chịu
600.000            = 360.000             + 240.000

Phần người bệnh còn phải trả = phần người bệnh chịu - tiền đã thu hợp lệ
0                           = 240.000             - 240.000
```

Bản tài liệu thứ hai không có nghĩa là khoản phí thứ hai. Tiền bảo hiểm được phân bổ nhưng chưa nhận không được tính thành tiền đã thu.

### 7.4. Hợp đồng nghiệm thu và lý do thiết kế

Bảng sau là sản phẩm quy tắc nghiệm thu cho `CR-GL-081`, dùng cùng dữ kiện và trạng thái cuối ở trên. Các điều kiện là quy tắc mô phỏng, không thay thế quy định riêng của chứng từ thật.

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| `AC-01` | Ngày sinh và phạm vi đã được người đúng quyền duyệt; phiên bản hồ sơ không thay đổi | Áp dụng sửa `CR-GL-081` | `P-GL-041` có ngày sinh `14/08/1992`; lịch sử giữ trước/sau, nguồn chứng minh, người duyệt, giờ ghi; mã hồ sơ/lượt/chỉ định và chủ thể kết quả không đổi |
| `AC-02` | Chỉ phần hành chính sai; nội dung `R-GL-301` v1 vẫn được chấp thuận | Phát hành `D-KQ-301` bản 2 | Bản 2 ghi ngày sinh đúng, tham chiếu bản 1 và yêu cầu sửa; bản 1 được lưu đúng như đã phát hành, có nhãn bị thay thế; nội dung kết quả vẫn v1 |
| `AC-03` | Loại chứng từ mô phỏng cho phép thay bản hành chính, khoản thu `240.000 đồng` đã có | Phát hành `D-TC-411` bản 2 | Chứng từ mới tham chiếu cùng khoản thu, không thu hoặc hoàn thêm; phần người bệnh/bảo hiểm vẫn `240.000/360.000 đồng` |
| `AC-04` | `CL-GL-510` còn nháp và không đổi quyền lợi | Cập nhật dữ liệu hành chính trong nháp | Ngày sinh được sửa nhưng trạng thái vẫn nháp, chưa gửi; không ghi bảo hiểm đã thanh toán hoặc chấp nhận |
| `AC-05` | Hồ sơ và phiếu kết quả bản 2 đã xong, chứng từ còn lỗi | Chạy lại công việc chứng từ | Chỉ xử lý phần còn thiếu, không tạo thêm phiếu kết quả hay giao dịch thu; yêu cầu còn mở cho đến khi đối chiếu đủ phạm vi |
| `AC-06` | Hai bản tài liệu mới đã phát hành đúng; cổng và bản giấy đã có bằng chứng xử lý theo quy trình được duyệt | Đối chiếu và đóng yêu cầu | Các mục bắt buộc đều đạt, có người nghiệm thu và thời điểm đóng; không dùng riêng trạng thái “đã gửi thông báo” làm bằng chứng bản giấy cũ đã được xử lý |

**Bốn quyết định thiết kế cần giải thích được:**

1. **Tách nội dung kết quả và bản thể hiện:** Chỉ sửa ngày sinh không làm phát sinh phiên bản chuyên môn mới. Cách tách này cho phép xác định đúng phần thay đổi mà không che lịch sử nội dung.
2. **Giữ mã ổn định và kiểm tra phiên bản trước áp dụng:** Ngăn sửa thuộc tính biến thành chuyển kết quả sang người khác hoặc ghi đè một thay đổi vừa được duyệt ở yêu cầu khác.
3. **Tách chứng từ khỏi giao dịch thu:** Một lần thu có thể được tham chiếu bởi bản chứng từ hành chính đã sửa; số bản tài liệu không quyết định số lần thu tiền.
4. **Nghiệm thu theo hạng mục và nơi nhận:** Hồ sơ đúng chưa chứng minh cổng, giấy đã giao và chứng từ đều đúng. Mỗi việc cần trạng thái, người phụ trách và bằng chứng riêng để có thể tiếp tục sau lỗi.

**Ngoại lệ của sản phẩm mẫu:** Nếu chưa xác minh được `EVID-GL-021` hoặc phát hiện sai liên kết người bệnh, dừng đường áp dụng sửa ngày sinh và chuyển xác minh danh tính; không phát hành bản mới chỉ để khớp tên. Nếu hồ sơ thay đổi sau duyệt, đánh giá lại phạm vi/phiên bản thay vì dùng `AC-01` để ghi đè. Nếu chỉ chứng từ thất bại thì dùng nhánh `AC-05`, không xóa phần đã thành công để chạy lại toàn bộ.

## 8. Khi sửa hành chính có thể chạm đến viện phí và quyền lợi

Không nên mặc định “chỉ đổi ngày sinh nên không ảnh hưởng tài chính”. Cũng không nên mặc định “đổi ngày sinh thì tự tính lại mọi hóa đơn”. Bộ phận phụ trách cần xác định tác động thực tế theo hợp đồng và quy tắc đã cấu hình, rồi đưa ra quyết định riêng.

### Nhánh độc lập A: phân bổ bên chịu phí thay đổi

Đây là một biến thể để học tập, **không cộng vào ca chính ở mục 7**. Giả sử có quyết định được duyệt chuyển phân bổ của cùng tổng phí `600.000 đồng` từ bảo hiểm/người bệnh `360.000/240.000` thành `300.000/300.000`. Người bệnh vẫn mới trả `240.000 đồng`; bảo hiểm chưa trả.

```text
Phần người bệnh tăng thêm = 300.000 - 240.000 = 60.000 đồng
Khoản bảo hiểm giảm       = 360.000 - 300.000 = 60.000 đồng
Tổng phí                 = 600.000 đồng, không đổi
```

Trong biến thể này, người bệnh còn phải trả `60.000 đồng`, không phải `300.000 đồng`. Khoản bảo hiểm phải thanh toán còn `300.000 đồng`. Việc ghi nhận phân bổ mới, xử lý chứng từ và thông báo khoản phát sinh theo thẩm quyền là tuyến tài chính/quyền lợi riêng; không tự trừ tiền hay coi khoản tăng đã được thu chỉ vì cập nhật hồ sơ.

Nếu hồ sơ quyền lợi đã gửi, trạng thái “đề nghị sửa” và trạng thái “đã được bên nhận chấp nhận” phải tách biệt. Nếu bên bảo hiểm đã thanh toán, không thể dùng phép trừ khoản phải thu chưa thanh toán như ví dụ trên; cần đối chiếu khoản thực nhận và quy trình xử lý chênh lệch riêng.

### Nhánh độc lập B: hủy dịch vụ đã thu tiền

Một khoản phí khác, `B-GL-420`, có chỉ định `O-GL-240` trị giá `100.000 đồng`, người bệnh chịu toàn bộ và đã trả đủ. Dịch vụ **chưa được thực hiện**. Người có thẩm quyền duyệt hủy vì chỉ định được tạo nhầm trong tình huống mô phỏng.

Việc hủy không thuộc phạm vi nút “sửa ngày sinh”. Cần xác minh trạng thái thực hiện, duyệt hủy chỉ định, điều chỉnh khoản phí/chứng từ theo quy tắc loại tài liệu và ghi nhận nghĩa vụ hoàn. Nếu phí sau hủy là `0 đồng`, người bệnh có khoản được hoàn `100.000 đồng`. Chỉ khi giao dịch hoàn thực sự thành công mới ghi đã hoàn; nếu chưa hoàn, còn khoản phải hoàn `100.000 đồng`.

Không xóa giao dịch thu ban đầu, không hoàn hai lần khi tác vụ được chạy lại và không khẳng định được hủy theo cùng quy tắc nếu dịch vụ đã thực hiện. Ca này độc lập với `B-GL-410`; không cộng `100.000 đồng` vào các số dư mục 7.

## 9. Hai nhánh dễ bị nhầm với sửa thông tin

### 9.1. Phát hiện hồ sơ trùng và đặt trùng lịch

Giả sử `P-GL-041` và `P-GL-042` có dấu hiệu cùng một người. Sửa ngày sinh làm hai hồ sơ giống hơn không đủ để tự động gộp. Tên, ngày sinh, số liên hệ có thể sai hoặc dùng chung. Cần nguồn xác minh và phê duyệt hợp nhất theo quy trình quản lý hồ sơ.

Nếu đã duyệt hợp nhất về hồ sơ đích `P-GL-041`, phải giữ ánh xạ mã cũ → mã đích và nguồn gốc các liên kết. Không dùng cách xóa `P-GL-042` khiến mất tra cứu chứng từ hoặc làm kết quả cũ không còn giải thích được.

Dữ kiện kiểm chứng riêng cho lịch hẹn:

| Lịch hẹn | Hồ sơ trước hợp nhất | Ngày, khung giờ giả lập | Nguồn lực | Trạng thái |
|---|---|---|---|---|
| `A-GL-120` | `P-GL-041` | `10/03/2030`, 09:00–09:20 | `PHONG-GL-01` | Đã xác nhận |
| `A-GL-121` | `P-GL-042` | `10/03/2030`, 09:10–09:30 | `PHONG-GL-02` | Đã xác nhận |

Quy tắc mô phỏng: cùng một người không có hai lịch đang hiệu lực chồng thời gian, dù khác phòng; một lịch kết thúc đúng lúc lịch khác bắt đầu thì không tính chồng. Sau hợp nhất, hai lịch trên tạo xung đột vì giao nhau trong khoảng 09:10–09:20. Hệ thống cần tạo việc xử lý xung đột cho người có quyền đặt lịch, không tự xóa một lịch, chuyển phòng hoặc tạo thêm lượt khám.

Giữ nguyên được dấu vết đặt lịch và có người chịu trách nhiệm xử lý xung đột quan trọng hơn việc làm danh sách hẹn “sạch” bằng thao tác ngầm. Nếu chưa thống nhất phương án lịch, trạng thái công việc này phải còn mở, không bị mất khi đóng phần sửa hành chính.

### 9.2. Phát hiện nội dung kết quả cũng sai

Giả sử khi kiểm tra phiếu, nhân viên phát hiện không chỉ ngày sinh mà một trường nội dung chuyên môn của `R-GL-301` cũng bị yêu cầu sửa. Không cần và không được tự suy luận giá trị chuyên môn đúng trong bài tập này.

Cách phân luồng:

1. Ghi phần yêu cầu mới, người cung cấp thông tin và kết quả/chỉ định liên quan.
2. Chuyển tới người có thẩm quyền nội dung kết quả; không cho nhân viên tiếp nhận sửa trường đó.
3. Nếu được chấp thuận, quy trình chuyên môn tạo phiên bản kết quả tiếp theo hoặc phần bổ sung theo chính sách cơ sở, giữ nội dung trước, lý do, người duyệt và thời điểm.
4. Phối hợp phát hành bản thể hiện đúng với cả phiên bản nội dung và thông tin hành chính đã được duyệt, tránh phát hành hai bản không rõ bản nào hiện hành.

Trường hợp nghi kết quả liên kết sai người cần kiểm soát việc phát hành tiếp và báo đầu mối phụ trách danh tính/kết quả. Không “chữa” bằng đổi tên trên phiếu cho giống hồ sơ đang mở; đó có thể che giấu sai liên kết và rủi ro tiết lộ thông tin.

## 10. Lưu vết đủ để giải thích nhưng không phơi bày quá mức

Một lịch sử hữu ích phải trả lời được: ai đề nghị, ai xác minh, ai duyệt, đã sửa gì, vì sao, trên đối tượng nào, bản nào thay bản nào, ai đã nhận và số tiền có thay đổi không.

Dưới đây là mẫu dữ liệu sự kiện giả lập, không phải yêu cầu một thiết kế cơ sở dữ liệu cụ thể:

```json
{
  "correctionRequestId": "CR-GL-081",
  "patientId": "P-GL-041",
  "field": "dateOfBirth",
  "before": "1993-08-14",
  "after": "1992-08-14",
  "reasonCode": "ADMIN_ENTRY_ERROR",
  "evidenceRef": "EVID-GL-021",
  "scope": ["V-GL-220", "D-KQ-301", "D-TC-411", "CL-GL-510"],
  "requestedBy": "NV-TIEPNHAN-GL-01",
  "approvedBy": "NV-HOSO-GL-02",
  "recordedAt": "2030-03-06T10:15:00+07:00",
  "effectiveForEncounter": "V-GL-220",
  "clinicalContentChanged": false,
  "financialAllocationChanged": false,
  "replacementDocuments": [
    {"documentId": "D-KQ-301", "fromVersion": 1, "toVersion": 2},
    {"documentId": "D-TC-411", "fromVersion": 1, "toVersion": 2}
  ]
}
```

Mẫu trên chưa thay thế toàn bộ nhật ký. Cần các sự kiện riêng cho phê duyệt phát hành, kết quả đồng bộ, giao dịch tài chính nếu có, truy cập dữ liệu nhạy cảm và phân phối bản mới. Tên người thực hiện phải gắn với tài khoản có thể truy trách nhiệm, không dùng chung tài khoản “nhân viên”.

Những chi tiết cần thỏa thuận khi phân tích nghiệp vụ:

- **Giá trị trước/sau:** lưu tại nơi có quyền phù hợp; màn hình thông báo công việc không cần hiển thị đầy đủ giấy tờ hoặc ngày sinh.
- **Nguồn chứng minh:** ai được đọc tài liệu nguồn, ai chỉ được xem kết luận đã xác minh.
- **Bản gốc:** lưu được tài liệu đúng như lúc phát hành và kiểm tra được tính toàn vẹn theo cơ chế hệ thống, không tái tạo bằng dữ liệu hiện hành.
- **Thời gian:** giờ yêu cầu, giờ duyệt, giờ áp dụng và giờ phát hành có thể khác nhau; không gộp thành một trường “ngày sửa”.
- **Lý do:** phân biệt sai nhập liệu, thông tin mới, sai liên kết, thay đổi quyền lợi và yêu cầu chuyên môn.
- **Quan hệ thay thế:** không chỉ ghi “đã sửa”, mà chỉ ra bản cũ, bản mới và phạm vi nội dung thay đổi.
- **Kết quả phân phối:** “đã tạo tệp”, “đã gửi”, “đã nhận phản hồi” và “đã xác nhận xử lý bản cũ” là các sự kiện khác nhau.

## 11. Khi cập nhật nhiều hệ thống không thành công cùng lúc

Một cơ sở có thể có hệ thống hồ sơ, hệ thống kết quả, hệ thống viện phí và cổng người bệnh độc lập. Không nên cam kết với người dùng rằng tất cả sẽ đổi ngay sau một lần bấm lưu nếu chưa có cơ chế bảo đảm và đối chiếu.

Ví dụ: cập nhật hồ sơ đã thành công; tạo bản 2 phiếu kết quả thành công; tác vụ tạo bản thay thế chứng từ bị lỗi. Kết quả đúng là `CR-GL-081` đang xử lý một phần, kèm danh sách việc đã xong/chưa xong. Không hoàn nguyên hồ sơ bằng cách xóa lịch sử hoặc gọi cả quy trình là hoàn tất.

| Hạng mục xử lý | Trạng thái ví dụ | Hành động tiếp theo |
|---|---|---|
| Hồ sơ hiện hành | Đã áp dụng | Không ghi sửa lại lần nữa nếu giá trị/phiên bản đã đúng |
| Phiếu kết quả bản 2 | Đã phát hành | Không tạo bản 3 chỉ vì chứng từ tài chính lỗi |
| Chứng từ bản thay thế | Lỗi, chưa phát hành | Chuyển người phụ trách hoặc chạy lại đúng công việc còn thiếu |
| Bản nháp quyền lợi | Đã cập nhật | Giữ trạng thái nháp, không tự gửi |
| Đối chiếu tổng thể | Chưa đạt | Giữ yêu cầu mở, hiển thị người chịu trách nhiệm và việc còn chờ |

Mỗi công việc nên có khóa nhận diện ổn định gắn yêu cầu, đối tượng và loại hành động. Chạy lại cùng công việc phải nhận ra việc đã hoàn thành để không tạo trùng phiên bản tài liệu, không thu/hoàn trùng tiền và không gửi lại hàng loạt ngoài ý muốn. Người vận hành cần xem được lỗi nào có thể chạy lại, lỗi nào phải tái duyệt do dữ liệu đã thay đổi.

Một tình huống khác là hồ sơ được sửa tiếp trong khi yêu cầu cũ đang chờ duyệt. Phê duyệt cũ chỉ có giá trị cho dữ liệu đã xem xét. Hệ thống cần phát hiện xung đột phiên bản, trả về đánh giá lại và giữ lịch sử quyết định; không áp dụng giá trị cũ đè lên thay đổi mới.

## 12. Bộ tình huống kiểm chứng nghiệp vụ

Các ca dưới đây độc lập trừ khi ghi rõ sử dụng dữ kiện mục 7. Không cộng dồn tiền hoặc trạng thái giữa các ca.

| Mã | Điều kiện và thao tác | Kết quả cần chứng minh |
|---|---|---|
| `HC-01` | Dùng ca mục 7, sửa đúng ngày sinh đã duyệt | Hồ sơ đúng; mã liên kết không đổi; kết quả nội dung v1; có hai bản thể hiện đúng quan hệ thay thế; tiền không đổi |
| `HC-02` | Người nhập cố tự duyệt thay đổi ngày sinh của mình | Bị chặn theo phân quyền mô phỏng; có lịch sử thao tác theo cơ chế kiểm soát; chưa áp dụng sửa |
| `HC-03` | Chỉ đổi số liên hệ có hiệu lực từ hiện tại, không có sai sót lịch sử | Thông tin hiện hành được cập nhật sau xác minh; không phát hành lại hàng loạt kết quả cũ |
| `HC-04` | Yêu cầu sửa còn thiếu chứng minh tư cách đại diện | Chờ xác minh; không sửa dữ liệu, không cung cấp kết quả cho người chưa được xác minh |
| `HC-05` | Phiếu đã có bản 2, người dùng chọn xem “bản gốc 1” với quyền lưu trữ phù hợp | Bản 1 đúng nội dung lúc phát hành, có nhãn bị thay thế và liên kết bản hiện hành; không bị dựng lại theo ngày sinh mới |
| `HC-06` | Mục 7 nhưng hồ sơ quyền lợi đã gửi thay vì còn nháp | Có nhánh xử lý hồ sơ đã gửi và mã đối soát; không tự báo bên nhận đã chấp nhận |
| `HC-07` | Chạy lại tác vụ sau lỗi chứng từ ở mục 11 | Chỉ xử lý phần còn thiếu; không tạo phiếu kết quả thừa, không thu tiền hoặc gửi trùng ngoài phạm vi |
| `HC-08` | Áp dụng biến thể phân bổ mục 8A, bảo hiểm chưa trả | Tổng vẫn 600.000; người bệnh còn trả 60.000; bảo hiểm còn thanh toán 300.000; không ghi đã thu phần chênh |
| `HC-09` | Dùng ca hủy đã thu mục 8B, hoàn tiền chưa thành công | Chỉ định/khoản phí được xử lý theo duyệt; giữ giao dịch thu; ghi phải hoàn 100.000, không ghi đã hoàn |
| `HC-10` | Gộp được duyệt hai hồ sơ có hai lịch chồng ở mục 9.1 | Giữ ánh xạ mã cũ, không mất kết quả/chứng từ; sinh xung đột lịch; không tự hủy hoặc đổi lịch |
| `HC-11` | Chưa xác minh hồ sơ trùng nhưng ngày sinh và tên giống nhau | Không tự gộp, không chuyển kết quả; giữ yêu cầu xác minh |
| `HC-12` | Nhân viên tiếp nhận yêu cầu sửa cả trường chuyên môn của kết quả | Phân luồng có thẩm quyền; không cho sửa nội dung qua thao tác hành chính; bản trước còn lưu |
| `HC-13` | Có người sửa hồ sơ sau khi danh sách tác động đã được duyệt | Phát hiện phiên bản thay đổi; đánh giá lại trước áp dụng; không ghi đè âm thầm |
| `HC-14` | Cổng đã đổi sang bản 2 nhưng bản giấy cũ chưa có xác nhận xử lý | Ghi đúng trạng thái thực tế; không tuyên bố đã thu hồi toàn bộ bản cũ |
| `HC-15` | Người không có quyền lịch sử yêu cầu xem giá trị giấy tờ trước sửa | Không lộ trường nhạy cảm qua màn hình, thông báo, tệp xuất hoặc đường dẫn bản cũ |

Khi thực hiện kiểm chứng, đừng chỉ chụp màn hình hồ sơ đã đúng. Cần đối chiếu bản thể hiện thực tế, lịch sử phiên bản, quan hệ kết quả–chỉ định–lượt khám, sổ thu/hoàn và trạng thái công việc ở từng hệ thống thuộc phạm vi.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| In lại từ hồ sơ mới rồi vẫn gắn nhãn “bản gốc 1” | Không giữ bản chụp tại thời điểm phát hành; hai nội dung khác nhau bị gọi cùng phiên bản, mất khả năng giải thích cho người nhận | Sai: ghi đè `D-KQ-301` bản 1. Đúng: lưu bản 1 nguyên trạng, tạo bản 2 đã duyệt và liên kết thay thế, hiển thị bản hiện hành rõ ràng |
| Sửa ngày sinh xong tự đổi người sở hữu kết quả để khớp màn hình | Nhầm sửa thuộc tính với sửa liên kết danh tính; có thể đưa kết quả của người khác vào hồ sơ và tiết lộ dữ liệu | Giữ mã/chủ thể trong đường sửa hành chính; khi nghi sai liên kết thì chuyển nhánh xác minh riêng, không cho người tiếp nhận tự chuyển kết quả |
| Phát hành chứng từ bản 2 đồng thời tạo khoản thu mới | Mô hình gộp chứng từ với giao dịch tiền; người bệnh bị ghi nhận thu hai lần | Cho bản mới tham chiếu giao dịch gốc; kiểm chứng `240.000 đồng` đã thu vẫn chỉ là `240.000 đồng` sau ca mục 7 |
| Tự tính lại quyền lợi hoặc ghi “bảo hiểm đã trả” ngay khi sửa dữ liệu | Lẫn phân bổ nghĩa vụ, hồ sơ đã gửi và tiền thực nhận; báo sai công nợ hoặc thu sai người bệnh | Yêu cầu bộ phận quyền lợi duyệt tác động riêng; giữ tách số chịu phí, số phải thu và số thực thu, như `360.000 đồng` bảo hiểm chịu nhưng chưa trả ở ca chính |
| Mở toàn bộ nhật ký và tài liệu chứng minh cho mọi người có quyền sửa hồ sơ | Coi quyền sửa một trường là quyền xem mọi dữ liệu; lộ giá trị trước sửa, giấy tờ hoặc kết quả qua tệp xuất/thông báo | Cấp quyền theo vai trò, đối tượng và trường; người không có quyền lịch sử chỉ thấy trạng thái công việc cần thiết, không thấy tài liệu nguồn hay giá trị nhạy cảm |
| Bấm chạy lại toàn bộ sau lỗi ở một chứng từ | Thiếu nhận diện công việc đã xong; phát sinh bản tài liệu, thông báo hoặc thu/hoàn trùng | Lưu trạng thái từng hạng mục và khóa công việc; chỉ chạy lại phần lỗi, đối chiếu kết quả đã có trước khi phát sinh giao dịch hoặc tài liệu mới |
| Đóng yêu cầu vì đã gửi thông báo, dù bản giấy hoặc hệ thống đích chưa có kết quả | Nhầm “gửi” với “đã nhận/xử lý”; bản cũ có thể vẫn được sử dụng | Giữ việc chưa đạt ở trạng thái chờ kèm người phụ trách; chỉ đóng khi có bằng chứng theo tiêu chí được duyệt, không báo đã thu hồi toàn bộ nếu chưa chứng minh |

## Bài thực hành

Năm bài dưới đây độc lập, không cộng dồn dữ liệu, tiền hoặc trạng thái. Dùng dữ liệu giả lập, chỉ thiết kế và kiểm chứng quy trình nghiệp vụ.

### Bài 1. Thông tin mới hay lỗi lịch sử?

**Đầu vào:** `P-BT-101` có nhãn liên hệ `LIENHE-CU` đúng tại ngày phát hành `D-BT-101` là `01/04/2030`; lượt `V-BT-101` đã đóng. Ngày `05/04/2030`, người bệnh đã được xác minh đề nghị dùng nhãn `LIENHE-MOI` từ hôm nay. Lịch hẹn tương lai `A-BT-101` còn hiệu lực ngày `10/04/2030`; không có dấu hiệu sai chủ thể, thay đổi tiền hoặc yêu cầu sửa nội dung kết quả. Quy tắc giả lập cho phép cập nhật liên hệ cho lịch hẹn tương lai đã xác minh, không đổi khung giờ.

**Đầu ra yêu cầu:** Lập bảng bốn dòng cho hồ sơ, lịch hẹn, lượt đã đóng và tài liệu đã phát hành, ghi hành động có/không thực hiện và lý do. Nêu thời điểm hiệu lực và hai dữ kiện lịch sử phải giữ.

### Bài 2. Tiếp tục sau lỗi nhưng không tạo trùng

**Đầu vào:** `CR-BT-202` đã được duyệt sửa ngày sinh đúng người và không đổi tiền. Hồ sơ `P-BT-202` đã sửa; `R-BT-202` nội dung v1 không đổi; `D-KQ-BT-202` bản 2 đã phát hành thành công. `D-TC-BT-202` bản 1 có ngày sinh sai, loại phiếu mô phỏng cho phép thay bản hành chính, nhưng tác vụ tạo bản 2 báo lỗi trước phát hành. Cổng đã nhận phiếu kết quả bản 2. Tổng phí và phần người bệnh chịu đều `150.000 đồng`, đã thu đủ một lần; không có bên bảo hiểm. Phiên bản hồ sơ không đổi kể từ duyệt, các việc phân phối khác đã đủ bằng chứng.

**Đầu ra yêu cầu:** Lập bảng công việc gồm trạng thái hiện tại, người chịu trách nhiệm và việc được chạy lại. Viết hai tiêu chí Given–When–Then để kiểm chứng không tạo thêm phiếu kết quả/thu tiền và chưa đóng yêu cầu khi chứng từ còn lỗi. Nêu điều kiện chuyển sang đối chiếu.

### Bài 3. Hợp nhất hồ sơ không làm mất xung đột lịch

**Đầu vào:** Hai hồ sơ `P-GL-041` và `P-GL-042` đã được xác minh cùng người, người có thẩm quyền duyệt hợp nhất về `P-GL-041`. Ngày `10/03/2030`, `A-GL-120` của hồ sơ đích đã xác nhận `09:00–09:20` tại `PHONG-GL-01`; `A-GL-121` của hồ sơ nguồn đã xác nhận `09:10–09:30` tại `PHONG-GL-02`. Quy tắc mô phỏng cấm cùng người có hai hẹn hiệu lực chồng thời gian dù khác phòng; hai hẹn chỉ chạm mốc kết thúc/bắt đầu không tính chồng. Chưa ai được phép quyết định đổi hoặc hủy lịch trong yêu cầu này.

**Đầu ra yêu cầu:** Ghi ánh xạ mã nguồn → đích và thông tin nguồn gốc cần giữ; xác định khoảng xung đột và người xử lý tiếp. Kiểm chứng biến thể độc lập `A-GL-121` là `09:20–09:40` mà không thực hiện đổi lịch thật. Nêu hai thao tác không được tự làm sau hợp nhất.

### Bài 4. Hủy đã thu không đồng nghĩa đã hoàn

**Đầu vào:** Nhánh độc lập có chỉ định `O-GL-240`, khoản phí `B-GL-420` tổng `100.000 đồng`, người bệnh chịu toàn bộ và đã thu đủ; không có bảo hiểm. Dịch vụ chưa thực hiện. Người đúng quyền đã duyệt hủy vì tạo nhầm; quy tắc giả lập đưa phí sau hủy về `0 đồng` và cho phép xử lý chứng từ tương ứng. Lần hoàn đầu có kết quả xác định là thất bại, chưa trả tiền; không có giao dịch hoàn nào thành công.

**Đầu ra yêu cầu:** Lập bảng tổng phí sau duyệt, tổng đã thu ban đầu, đã hoàn thành công và còn phải hoàn. Viết ba điều kiện kiểm chứng: giữ giao dịch thu gốc, chỉ ghi đã hoàn khi có xác nhận thành công, và xử lý khi công việc được yêu cầu chạy lại sau một lần hoàn thành công. Không gộp với khoản `B-GL-410`.

### Bài 5. Một yêu cầu chứa hai tuyến phê duyệt

**Đầu vào:** `CR-BT-505` đề nghị sửa ngày sinh trên hồ sơ `P-BT-505` và một trường nội dung của `R-BT-505` thuộc `O-BT-505`, lượt `V-BT-505`. Ngày sinh đúng đã được quản lý hồ sơ xác minh/duyệt; liên kết chủ thể đúng; `R-BT-505` nội dung v1 và phiếu `D-BT-505` bản 1 đã phát hành. Nhân viên tiếp nhận không có quyền sửa nội dung kết quả. Phần yêu cầu chuyên môn chưa được người có thẩm quyền xem xét, không cung cấp giá trị chuyên môn thay thế. Bài này không thay đổi tiền. Quy tắc giả lập yêu cầu phối hợp hai tuyến trước khi phát hành một bản thể hiện mới; chưa đủ hai tuyến thì giữ công việc phát hành ở trạng thái chờ.

**Đầu ra yêu cầu:** Thiết kế bảng phân tuyến gồm phạm vi, vai trò quyết định, trạng thái được phép và bằng chứng cần lưu; viết ba tiêu chí nghiệm thu về chặn sai quyền, lưu phiên bản và tránh hai bản “hiện hành” không rõ ràng. Nêu cách ghi trạng thái khi phần hành chính đã áp dụng nhưng phần chuyên môn còn chờ; không xác định nội dung chuyên môn đúng.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Hồ sơ đổi liên hệ từ `05/04/2030`, lưu nhãn cũ/mới và giờ ghi thực tế. Lịch `A-BT-101` cập nhật nhãn liên hệ theo quy tắc đã cho, giữ nguyên mã, khung giờ, nguồn lực và trạng thái. Lượt đã đóng không tự mở lại; tài liệu `D-BT-101` giữ bản đã phát hành vì thông tin lúc đó đúng. Giữ lịch sử hiệu lực của liên hệ cũ và bản chụp tài liệu tại ngày `01/04/2030`; cập nhật hiện tại không chứng minh lỗi quá khứ.

**Bài 2.** Hồ sơ, phiếu kết quả bản 2 và cổng là các việc đã xong; bộ phận hồ sơ/kết quả giữ bằng chứng, không tạo lại. Bộ phận tài chính chịu trách nhiệm chứng từ còn lỗi, phối hợp vận hành tác vụ tạo/phê duyệt/phát hành bản 2 tham chiếu khoản thu gốc. Given phiếu bản 2 đã phát hành và đã thu `150.000 đồng`, When chạy lại tác vụ chứng từ theo khóa yêu cầu–đối tượng–hành động, Then không có phiếu kết quả bản 3 hoặc khoản thu mới. Given chứng từ bản 2 chưa phát hành thành công, When đối chiếu đóng yêu cầu, Then yêu cầu vẫn “xử lý một phần”, có lỗi, người phụ trách và việc tiếp theo. Chỉ chuyển sang đối chiếu khi chứng từ phát hành đúng, lịch sử thay thế và mọi bằng chứng phân phối bắt buộc đủ; sổ thu vẫn một lần `150.000 đồng`.

**Bài 3.** Giữ ánh xạ `P-GL-042 → P-GL-041`, mã yêu cầu/quyết định hợp nhất, người duyệt và nguồn gốc hai lịch; không xóa lịch sử hồ sơ nguồn. Hai lịch giao nhau `09:10–09:20`, nên tạo công việc xung đột giao người có quyền đặt lịch. Biến thể `09:20–09:40` không chồng với `09:00–09:20` vì chỉ chung một mốc biên. Không tự hủy/đổi lịch và không tạo thêm lượt khám: hợp nhất danh tính không phải phê duyệt thay kế hoạch phục vụ.

**Bài 4.** Tổng phí sau hủy `0 đồng`; thu gốc `100.000 đồng`; hoàn thành công `0 đồng`; còn phải hoàn `100.000 đồng`. Giữ khoản thu và quyết định điều chỉnh riêng để giải thích nguồn nghĩa vụ hoàn. Given lần hoàn thất bại xác định, When đối chiếu, Then chỉ ghi nghĩa vụ còn phải hoàn chứ không ghi đã hoàn. Given đã có xác nhận một lần hoàn thành công `100.000 đồng`, When chạy lại cùng công việc, Then trả trạng thái đã xử lý, giữ tổng hoàn `100.000 đồng`, còn phải hoàn `0 đồng`, không tạo lần hoàn thứ hai. Nếu kết quả lần trước chưa xác định thì cần tra soát trước, không coi mất phản hồi là thất bại để hoàn tiếp.

**Bài 5.** Tuyến hành chính do quản lý hồ sơ duyệt trường ngày sinh, lưu chứng minh/quyết định và trước/sau. Tuyến nội dung do người có thẩm quyền kết quả quyết định, đang chờ, lưu yêu cầu và quyết định khi có; tiếp nhận chỉ chuyển việc. Tuyến phát hành do bộ phận được phân quyền phối hợp, đang chờ hai tuyến đủ điều kiện, lưu quan hệ phiên bản, người duyệt, giờ phát hành và phân phối. Ba tiêu chí: (1) Given tiếp nhận không có quyền nội dung, When cố sửa trường đó, Then bị chặn và ghi sự kiện kiểm soát; (2) Given đề nghị chuyên môn chưa được duyệt, When tạo công việc sửa, Then giữ `R-BT-505` v1 và `D-BT-505` bản 1 trong lịch sử, chưa tự tạo nội dung thay thế; khi được duyệt mới tạo phiên bản/phần bổ sung có lưu vết theo quy tắc cơ sở; (3) Given hai tuyến đã đủ điều kiện phát hành, When phát hành bản mới, Then bản mới chỉ rõ phiên bản nội dung và phần hành chính đã duyệt, bản cũ có quan hệ thay thế, không hiển thị hai bản đồng thời như cùng hiện hành. Nếu hành chính đã áp dụng, yêu cầu tổng vẫn xử lý một phần/chờ chuyên môn, không tự kết luận xong cả yêu cầu.

</details>

## Câu hỏi tự kiểm tra

Sử dụng duy nhất ca mục 7 và các quy tắc giả lập của ca đó.

1. Lập danh sách đối tượng bị tác động trực tiếp. Chỉ ra đối tượng nào đổi dữ liệu, đối tượng nào chỉ cần kiểm tra quan hệ và đối tượng nào có bản mới.
2. Nếu chỉ sửa hồ sơ hiện hành rồi in lại `D-KQ-301` với nhãn “bản 1”, quy trình vi phạm điều gì?
3. Trình bày trách nhiệm tiền sau sửa: tổng phí, phần từng bên chịu, tiền đã thu, tiền còn phải thu. Có phát sinh thu hoặc hoàn không?
4. Nếu tạo được bản 2 phiếu kết quả nhưng chưa tạo được bản 2 chứng từ, yêu cầu đã hoàn tất chưa? Cần lưu trạng thái và phân công gì?
5. Đề xuất dữ kiện phải có trước khi xác nhận bản giấy cũ đã được xử lý. Phân biệt việc gửi thông báo với việc nhận xác nhận.
6. Nếu xuất hiện yêu cầu đổi chủ thể kết quả sang `P-GL-042`, có tiếp tục dùng phê duyệt sửa ngày sinh của `CR-GL-081` không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `P-GL-041` đổi ngày sinh hiện hành; `V-GL-220`, `O-GL-230`, `R-GL-301` kiểm tra đúng liên kết và giữ trạng thái/nội dung không đổi; `D-KQ-301` và `D-TC-411` có bản 2 theo quy tắc ca; `CL-GL-510` sửa nháp. Giao dịch thu giữ nguyên. Không kéo toàn bộ lịch sử không liên quan vào phạm vi một cách tùy tiện.
2. Cách in đó làm mất khả năng nhận diện bản gốc đã phát hành và bản sửa, đồng thời có thể làm người nhận tưởng hai tệp khác nhau là cùng một phiên bản. Cần bản mới, lý do, phê duyệt và liên kết thay thế.
3. Tổng `600.000 đồng`; bảo hiểm chịu `360.000 đồng` và chưa trả; người bệnh chịu `240.000 đồng` và đã trả đủ. Không thu thêm, không hoàn, không tạo thu mới khi tạo chứng từ bản 2.
4. Chưa hoàn tất vì chứng từ thuộc phạm vi bắt buộc. Ghi đã xong phần hồ sơ/phiếu, lỗi phần chứng từ, người chịu trách nhiệm, công việc tiếp theo và kết quả chạy lại; không làm lại phần đã thành công ngoài nhu cầu.
5. Cần mã bản giấy/bản phát hành liên quan, người nhận đã xác minh, kênh xử lý được phép, nội dung thông báo, thời điểm và bằng chứng trạng thái thực tế. Gửi đi không chứng minh người nhận đã đọc, đã trả bản cũ hoặc đã ngừng dùng bản cũ.
6. Không. Đổi chủ thể là thay đổi quan hệ danh tính, vượt phạm vi phê duyệt sửa thuộc tính. Phải xác minh, đánh giá tác động quyền riêng tư và chuyển tuyến xử lý được phép; không tự đổi tên hoặc chuyển kết quả.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng người yêu cầu, tư cách đại diện nếu có và bằng chứng xác minh; thiếu bằng chứng thì chưa sửa hoặc giao tài liệu.
- [ ] Phân biệt lỗi lịch sử với thông tin mới có hiệu lực từ hiện tại; không phát hành lại lịch sử chỉ vì đổi liên hệ hôm nay.
- [ ] Danh sách tác động có mã và trạng thái của hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả, tài liệu, khoản phí và hồ sơ quyền lợi liên quan.
- [ ] Kiểm chứng mã/chủ thể liên kết không đổi trong đường sửa hành chính; nghi trùng hoặc sai liên kết được xử lý bằng nhánh phê duyệt riêng.
- [ ] Người nhập không tự duyệt trường định danh nhạy cảm trong mô hình giả lập; tiếp nhận không sửa nội dung kết quả.
- [ ] Đọc lại được bản cũ đúng như lúc phát hành theo quyền; bản mới có lý do, người duyệt, thời điểm và liên kết thay thế, không ghi đè hoặc dùng lại trạng thái ký cũ.
- [ ] Phần trước/sau, nguồn chứng minh, nhật ký và tệp xuất chỉ lộ cho vai trò có quyền; thông báo công việc không phơi bày dữ liệu không cần thiết.
- [ ] Tổng phí bằng tổng phần từng bên chịu; số phải thu, tiền đã thu và tiền bảo hiểm thực nhận được tách rõ, không tạo thu mới khi thay chứng từ hành chính.
- [ ] Hủy dịch vụ đã thu có phê duyệt và kiểm tra thực hiện; nghĩa vụ hoàn tách khỏi hoàn thành công, chạy lại không hoàn trùng.
- [ ] Hợp nhất giữ mã nguồn → đích và nguồn gốc; lịch hiệu lực được kiểm tra chồng giờ, có người xử lý xung đột thay vì tự hủy lịch.
- [ ] Lỗi đồng bộ giữ trạng thái từng việc, khóa chạy lại và người phụ trách; phiên bản thay đổi sau duyệt buộc đánh giá lại, không ghi đè âm thầm.
- [ ] Chỉ đóng yêu cầu khi mọi hạng mục bắt buộc và bằng chứng phân phối đạt; không coi tạo tệp/gửi thông báo là đã thu hồi bản giấy hoặc đã được bên bảo hiểm chấp nhận.

## Kết luận

Sửa thông tin hành chính sau phát hành là một quy trình phối hợp giữa quản lý hồ sơ, phát hành kết quả, tài chính, quyền lợi và kênh phân phối. Chất lượng không được đo chỉ bằng ô thông tin đã đúng, mà bằng việc **đúng người, đúng quan hệ, đúng phiên bản, đúng quyền truy cập, đúng phần tiền từng bên chịu và có thể truy lại toàn bộ quyết định**.

Giữ ranh giới giữa sửa hành chính, hợp nhất hồ sơ, điều chỉnh nội dung kết quả và xử lý tài chính giúp cơ sở sửa sai mà không tạo thêm sai lệch hoặc che khuất lịch sử.

## Tài liệu tham khảo

Các trang dưới đây thuộc bản chuẩn HL7 FHIR R4 `4.0.1`, được chọn làm mốc tham chiếu ổn định về mô hình dữ liệu và lưu vết. Đây không phải khẳng định cơ sở bắt buộc dùng FHIR hoặc bằng chứng về thủ tục điều chỉnh hóa đơn, mức quyền lợi bảo hiểm hay phân quyền pháp lý tại Việt Nam; các quy tắc giả lập trong bài vẫn cần xác nhận riêng khi triển khai.

1. [HL7 FHIR R4 — Patient](https://hl7.org/fhir/R4/patient.html)  
   Tra thông tin hành chính, `birthDate` và `Patient.link`, đặc biệt liên kết `replaced-by`/`replaces` khi quản lý hồ sơ trùng; dùng để đối chiếu yêu cầu giữ danh tính và ánh xạ hồ sơ.
2. [HL7 FHIR R4 — DocumentReference](https://hl7.org/fhir/R4/documentreference.html)  
   Tra trạng thái tài liệu `current`/`superseded`, siêu dữ liệu tài liệu và quan hệ `relatesTo` với mã `replaces`; hỗ trợ phân tích bản hiện hành và bản bị thay thế sau phát hành.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html)  
   Tra nguồn gốc một phiên bản tài nguyên, hoạt động tạo/sửa/ký, chủ thể tham gia và thời điểm; hỗ trợ yêu cầu giải thích ai đã tạo hoặc điều chỉnh bản nào.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html)  
   Tra ghi nhận sự kiện truy cập, quyết định kiểm soát truy cập và kết quả thao tác; phân biệt nhật ký an ninh với nguồn gốc phiên bản, đồng thời chú ý giới hạn quyền xem nhật ký.
