# Xác nhận người bệnh và chỉ định tại điểm thực hiện

> **Trọng tâm bài học:** Xác nhận hành chính phải gắn với đúng hồ sơ, lượt, chỉ định và dòng việc bằng căn cứ có nguồn, phạm vi và phiên bản. **Nguyên tắc cốt lõi:** Chỉ người có quyền tại lúc lưu mới được ghi kết luận cho bộ đã đối chiếu; kết luận ấy không thay quyết định chuyên môn, sự kiện thực hiện hay giao dịch tiền.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt, chỉ định và dòng công việc trong một lần đối chiếu.
- Mô tả một bộ xác nhận có phạm vi, nguồn, phiên bản, người có quyền và thời điểm rõ ràng.
- Nhận diện đúng loại bất đồng, giữ chủ việc và chuyển tới người có quyền sửa nguồn.
- Xử lý phiếu cũ, dữ liệu đến muộn, gửi lại và cập nhật đồng thời mà không tạo dịch vụ hoặc khoản thu thứ hai.
- Đối chiếu riêng nghĩa vụ, tiền đã nhận, khoản phải thu và khoản phải hoàn của từng bên trong ca giả lập.

## 1. Phạm vi: xác nhận đúng bộ tham chiếu, không xác nhận thay chuyên môn

Tại điểm thực hiện, một dòng trong danh sách công việc có thể hiển thị đúng tên nhưng thuộc lượt khác; một phiếu giấy có thể đúng mã chỉ định nhưng đã cũ; một lịch hẹn có thể còn trên màn hình dù yêu cầu đã được thay đổi. Nếu phần mềm dùng một nút “xác nhận” cho mọi trường hợp, người dùng khó biết mình đang khẳng định điều gì và ai chịu trách nhiệm về phần chưa được kiểm chứng.

Bài thuộc chương **Luồng hình ảnh** của `BUSINESS_DOMAIN_HEALTHCARE`, nối dữ liệu từ hồ sơ, lịch, tiếp nhận và lượt tới chỉ định, công việc, bản kết quả và viện phí/bảo hiểm. Kiến thức BA nền tảng đã có trong `BUSINESS_ANALYSIS`; ở đây vận dụng vào ranh giới định danh, phiên bản, quyền và trách nhiệm của một lần xác nhận tại điểm tiếp nhận công việc.

> **Giới hạn bắt buộc:** Toàn bộ mã, người, vai trò, thời điểm, giá và chính sách trong bài đều giả lập. Nội dung chỉ đối soát định danh hành chính, liên kết lượt–chỉ định–danh sách việc và bằng chứng theo quyền. Bài không hướng dẫn chọn dịch vụ theo tình trạng sức khỏe, không đưa tiêu chí chuyên môn, không vận hành thiết bị, không có thông số hoặc thủ thuật, không diễn giải hình ảnh, chẩn đoán hay điều trị. Xác nhận hành chính không phải xác nhận an toàn hoặc cho phép thực hiện về mặt chuyên môn; những quyết định ấy là đầu vào riêng từ vai trò có thẩm quyền.

Các trạng thái viết hoa, thời hạn và ma trận quyền bên dưới là thiết kế của tình huống học tập, không phải danh sách mã chuẩn hoặc quy định áp dụng cho mọi cơ sở. Một ngoại lệ hành chính cần có người theo dõi; bài không suy từ thiếu dữ liệu hay thiếu tiền sang quyết định dừng, từ chối hoặc trì hoãn chăm sóc thực tế.

## 2. Những đối tượng không được gộp thành “người bệnh đã xác nhận”

### 2.1. Mỗi mã trả lời một câu hỏi khác nhau

| Đối tượng | Câu hỏi nghiệp vụ | Ví dụ giả lập | Điều chưa được chứng minh chỉ bởi sự tồn tại |
|---|---|---|---|
| Chủ thể của kịch bản | Đang nói về người quy ước nào? | `SUB-IM2` | Hồ sơ ở mọi nơi đều đã được xác minh là cùng chủ thể |
| Hồ sơ đại diện | Hệ thống đang tham chiếu bản ghi nào? | `HS-IM2-A` | Không có hồ sơ nghi trùng hoặc liên kết sai |
| Lịch hẹn | Phần thời gian/nguồn lực nào đã được bố trí? | `AP-IM2-A` | Người đã có mặt hoặc dịch vụ đã bắt đầu |
| Lượt | Hoạt động tiếp nhận/phục vụ thuộc lần nào? | `ENC-IM2-A` | Mọi yêu cầu trong lượt đều đúng và đã hoàn thành |
| Chỉ định/yêu cầu dịch vụ | Nhu cầu được vai trò có thẩm quyền xác lập là gì? | `ORD-IM2-A/v3` | Điểm nhận đã nhận việc hoặc đã thực hiện |
| Dòng công việc | Điểm nào đang theo dõi phần nào của yêu cầu? | `WL-IM2-A/v6` | Quyết định chuyên môn đã có hoặc tiền đã thu đủ |
| Hồ sơ xác nhận hành chính | Bộ liên kết nào đã được đối chiếu tại mốc nào? | `ACK-IM2-A/1` | Có thể dùng cho mọi phiên bản về sau |
| Bản kết quả | Đầu ra nào do nguồn có quyền phát hành? | `REP-IM2-A/v1` | Quyền xem hoặc khoản thu mới tự phát sinh |
| Tài khoản/chứng từ | Ai chịu tiền và tiền thực tế đã tới đâu? | `ACC-IM2`, `RCPT-IM2` | Dịch vụ đã thực hiện hoặc liên kết hành chính đúng |

FHIR R4 mô tả Patient cho dữ liệu nhận diện và hành chính của người được phục vụ. Tài nguyên này giúp BA đặt ranh giới hồ sơ, không phải bằng chứng tự động rằng một lần xác nhận tại điểm thực hiện đã hợp lệ. [HL7 FHIR R4: Patient](https://hl7.org/fhir/R4/patient.html).

FHIR R4 cũng phân biệt thông tin lịch hẹn với thông tin lượt thực tế. Vì vậy, khi tham khảo Encounter, cần giữ quan hệ với lịch chứ không coi hai loại bản ghi là một. [HL7 FHIR R4: Encounter](https://hl7.org/fhir/R4/encounter.html).

### 2.2. Cùng tên không đủ, cùng mã cũng cần biết mã của ai

Một giá trị `0217` không đủ để đối chiếu nếu cơ sở A và cơ sở B cùng cấp dải số đó. Hợp đồng định danh của bài phải lưu ít nhất loại mã, nguồn cấp, giá trị, phạm vi tổ chức và bản ánh xạ được dùng. Đối chiếu theo giá trị trần có thể đưa một chỉ định của chủ thể khác vào đúng một tên đang được mở.

Ngược lại, một người có hai hồ sơ không có nghĩa mọi giao dịch giữa hai hồ sơ tự được gộp. Quyết định xác minh định danh, xử lý lịch trùng, sửa liên kết lượt và xử lý tiền là những quyết định khác nhau. Hệ thống cần giữ được quan hệ giữa chúng nhưng không dùng một quyết định để bỏ qua thẩm quyền của quyết định còn lại.

Trong tình huống của bài, căn cứ nhận diện được cung cấp bằng mã tham chiếu giả lập do bộ phận quản trị định danh phê duyệt. Người học không tìm thông tin thật, không thu thập giấy tờ thật và không tự đặt tiêu chí nhận dạng áp dụng cho cơ sở ngoài đời.

## 3. Một lần xác nhận phải có phạm vi

### 3.1. Bộ tham chiếu được xác nhận

Thay vì ghi “đúng người”, một kết luận có thể biểu diễn bằng bộ sau:

```text
Hồ sơ xác nhận: ACK-IM2-A/1
Phạm vi: đối chiếu hành chính cho một dòng công việc tại Q-IM2-02
Hồ sơ: HS-IM2-A, dựa trên căn cứ ID-EV-IM2/v2
Lượt: ENC-IM2-A/v4
Chỉ định: ORD-IM2-A/v3
Lịch liên quan: AP-IM2-A/v2
Dòng công việc: WL-IM2-A/v6
Vai trò xác nhận: RC-IM2-02, phân công ASG-IM2/v5
Thời điểm xác nhận: 08:20 ngày D, UTC+07:00
Kết luận: ADMIN_VERIFIED_FOR_THIS_SCOPE
Ngoài phạm vi: quyết định chuyên môn, bắt đầu thực hiện, phát hành kết quả, thu/hoàn tiền
```

Đây là bản minh họa nghiệp vụ, không phải schema bắt buộc. Trường nhạy cảm chỉ được đưa vào khi vai trò và mục đích cần dùng; không sao chép toàn bộ hồ sơ vào bản xác nhận để “đủ bằng chứng”.

### 3.2. Các câu xác nhận cần tách riêng

| Câu nói | Bằng chứng có thể cần trong mô hình | Không được suy ra |
|---|---|---|
| Đã mở đúng hồ sơ | Nguồn định danh, ánh xạ được duyệt, ngữ cảnh truy cập | Đã chọn đúng lượt và yêu cầu |
| Đã chọn đúng lượt | Liên kết lượt–hồ sơ, phạm vi tổ chức và phiên bản | Mọi chỉ định trong lượt đều còn hiệu lực |
| Đã đối chiếu đúng chỉ định | Mã/phiên bản, chủ thể, lượt, nơi được giao và căn cứ nguồn | Có quyền sửa hoặc quyết định lại nội dung chuyên môn |
| Điểm đã nhận công việc | Sự kiện nhận có người/phạm vi/phiên bản | Hoạt động đã bắt đầu hoặc kết thúc |
| Đã xác nhận hành chính | Bản xác nhận ở đúng mốc và đúng bộ tham chiếu | Mọi điều kiện chuyên môn, tài chính đều đạt |
| Đã có bằng chứng thực hiện từ nguồn | Sự kiện riêng đã được nguồn có thẩm quyền xác nhận | Đã có bản kết quả được phát hành hoặc đã thanh toán |

ServiceRequest là tài nguyên yêu cầu; Task hỗ trợ theo dõi công việc đáp ứng yêu cầu. Khi tham khảo hai mô hình, BA vẫn phải mô tả riêng bước xác nhận hành chính và bằng chứng thực hiện, không thay thế chúng bằng một trạng thái trên phiếu. [HL7 FHIR R4: ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html), [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html).

### 3.3. Khi nào bản xác nhận cần được xem lại?

Không nhất thiết mọi cập nhật đều làm vô hiệu toàn bộ xác nhận. BA phải chốt trường nào liên quan tới phạm vi đã xác nhận. Trong ca học tập:

- Đổi chủ thể, lượt, phạm vi dịch vụ, nơi nhận hoặc thu hồi yêu cầu làm bản xác nhận hiện có không đủ căn cứ cho lần chuyển tiếp mới.
- Sửa lỗi trình bày không đổi các trường trên cần có nguồn và phiên bản; người có quyền phân loại tác động, không để hệ thống tự coi mọi khác biệt là vô hại.
- Thay đổi phân công làm mất quyền thao tác tiếp theo không xóa sự kiện xác nhận đã xảy ra hợp lệ; phải giữ lịch sử và bàn giao phần việc còn mở.
- Bản xác nhận cũ vẫn là bằng chứng lịch sử cho bộ tham chiếu cũ. Không sửa nó để giả rằng người xác nhận đã nhìn thấy phiên bản mới.

## 4. Thiết kế các tuyến đối chiếu độc lập

### 4.1. Không dùng điểm số tổng để che một mối liên kết sai

| Tuyến | Cần đối chiếu ở mức hành chính | Kết luận hợp lệ | Hàng đợi khi chưa đủ |
|---|---|---|---|
| Định danh | Loại mã, nguồn, căn cứ xác minh và ánh xạ được duyệt | Tham chiếu hồ sơ đủ căn cứ cho phạm vi này | Quản trị định danh |
| Lượt | Hồ sơ của lượt, ngữ cảnh tiếp nhận, phạm vi cơ sở | Dùng đúng lượt được nguồn cho phép | Tiếp nhận/quản lý lượt |
| Chỉ định | Chủ thể, lượt, mã/phiên bản, trạng thái nguồn và nơi nhận | Dòng được đối chiếu còn đúng phạm vi đã ban hành | Đầu mối quản lý yêu cầu |
| Danh sách việc | Liên kết tới đúng chỉ định, hàng đợi, người/nhóm giữ việc | Dòng đang xét thực sự thuộc điểm được giao | Điều phối công việc |
| Quyền | Hành động, đối tượng, cơ sở, phân công và hiệu lực tại lúc xác nhận | Vai trò được thực hiện đúng hành động | Quản lý quyền/đầu mối phụ trách |
| Tài chính phối hợp | Phí/thu/phải thu/phải hoàn, nguồn cập nhật | Có trạng thái phối hợp và người theo dõi | Viện phí/bảo hiểm |

Tuyến tài chính không quyết định đúng/sai định danh. Một biên lai không chứng minh người đang được mở trên màn hình đúng với chỉ định. Tương tự, định danh đã xác minh không tự làm công nợ bằng không. Nếu có ngoại lệ hoặc quyết định cho phép tiếp tục một luồng hành chính, phải lưu người có quyền, phạm vi, hiệu lực và phần việc theo dõi; không diễn giải thành quy tắc quyết định chăm sóc.

### 4.2. Trạng thái nên phản ánh điều đang biết

Có thể dùng các nhãn thiết kế nội bộ sau cho hồ sơ xác nhận:

| Nhãn | Ý nghĩa trong bài | Chủ việc |
|---|---|---|
| `NOT_REVIEWED` | Chưa bắt đầu đối chiếu bộ tham chiếu này | Hàng đợi có người chịu trách nhiệm |
| `IN_REVIEW` | Người được giao đang đối chiếu | Cá nhân đã nhận việc |
| `AWAITING_SOURCE` | Thiếu xác nhận hoặc phiên bản nguồn | Giữ chủ hiện tại; nguồn có đầu mối phối hợp |
| `DISPUTED` | Có bằng chứng mâu thuẫn cần quyết định đúng quyền | Chủ ngoại lệ được giao rõ |
| `VERIFIED` | Đủ căn cứ trong phạm vi và tại mốc đã lưu | Người xác nhận được ghi nhận |
| `SUPERSEDED` | Bản mới đã thay phạm vi hoặc đính chính theo quyền | Giữ bản cũ và quan hệ thay thế |
| `ENTERED_IN_ERROR` | Một bản xác nhận bị ghi sai đã được đính chính có căn cứ | Không xóa dấu vết và không tự đảo tiền |

Đây là trạng thái hồ sơ xác nhận, không phải trạng thái toàn bộ người bệnh hoặc dịch vụ. Dòng `AWAITING_SOURCE` không có nghĩa người đó “không đủ điều kiện”; nó chỉ nói hệ thống đang thiếu bằng chứng hành chính cụ thể.

## 5. Quyền xác nhận không phải quyền sửa mọi nguồn

### 5.1. Ma trận hành động và trách nhiệm

| Vai trò giả lập | Được làm trong phạm vi được phân công | Không được làm chỉ vì đang thấy bản ghi |
|---|---|---|
| Điểm tiếp nhận công việc `RC` | Đối chiếu, ghi kết luận hành chính, mở bất đồng, nhận việc đúng quyền | Tự sửa chủ thể/lượt trên nguồn hoặc sửa quyết định chuyên môn |
| Quản trị định danh `ID` | Xác minh/đính chính liên kết hồ sơ theo hồ sơ được duyệt | Tự hủy lịch, chuyển tiền hoặc xóa hồ sơ lịch sử |
| Tiếp nhận `REG` | Xử lý lịch/lượt nhập nhầm theo quyền và căn cứ | Phê duyệt thay dịch vụ hoặc coi gộp hồ sơ là hoàn tiền |
| Đầu mối quản lý yêu cầu `ORD` | Ghi nhận quyết định có thẩm quyền, phát hành bản sửa/thu hồi đúng phạm vi | Làm thay việc chi hoàn hoặc xác nhận hoạt động đã xảy ra khi thiếu nguồn |
| Điều phối `COORD` | Cập nhật dòng việc/nơi nhận theo quyết định, chuyển chủ có xác nhận | Chỉ đổi tên hàng đợi để che xung đột nguồn |
| Viện phí `FIN` | Đối soát nghĩa vụ, lập/phê duyệt điều chỉnh theo quyền | Tự diễn giải kết quả hoặc tự gộp hồ sơ để thu tiền |
| Thu ngân `CASH` | Ghi giao dịch theo phê duyệt và bằng chứng nguồn tiền | Coi có mã đề nghị hoàn là đã chi |
| Quản lý quyền `ACCESS` | Cấp/thu hồi quyền theo quy trình và hiệu lực | Sửa lịch sử thao tác đã xảy ra hợp lệ |

Một người có thể được giao nhiều vai trò trong một mô hình, nhưng hệ thống vẫn cần ghi rõ họ dùng quyền nào ở từng hành động. Không dùng tài khoản chung để thay người ký xác nhận. Việc nhập hộ cũng phải giữ người nhập, nguồn cung cấp thông tin và người chịu trách nhiệm phê duyệt riêng.

### 5.2. Ba điểm phải kiểm tra lại

1. **Khi mở:** có được xem các trường cần đối chiếu không? Nếu không, trả thông tin tối thiểu về việc cần phối hợp, không phát lộ nội dung qua thông báo lỗi.
2. **Khi lưu kết luận:** quyền, phân công và phiên bản còn đúng không? Quyền đã có lúc mở màn hình không bảo đảm vẫn còn khi lưu.
3. **Khi dùng kết luận cho bước kế tiếp:** bản xác nhận có còn bao phủ đúng bộ tham chiếu hiện hành không? Đây không phải kiểm tra lại nội dung chuyên môn.

Nếu quyền bị thu hồi trong khi có việc mở, cần một sự kiện bàn giao và chủ tiếp nhận phù hợp. Không giữ tài liệu ngoài quyền bằng cách xuất bản sao để “làm cho xong”; cũng không xóa chủ việc mà chưa có đường theo dõi.

## 6. Dữ liệu và bằng chứng của hồ sơ xác nhận

### 6.1. Từ điển dữ liệu tối thiểu

| Nhóm trường | Nội dung cần thể hiện | Vì sao cần |
|---|---|---|
| Định danh hồ sơ xác nhận | Mã, phiên bản, cơ sở, phạm vi | Phân biệt xác nhận cho những dòng khác nhau |
| Tham chiếu hồ sơ/lượt | Loại/nguồn mã, giá trị, phiên bản hoặc ảnh chụp có kiểm soát | Không chỉ dựa vào tên hiển thị |
| Tham chiếu chỉ định | Mã, bản hiện hành đã đối chiếu, nơi nhận | Tránh dùng phiếu cũ |
| Danh sách việc | Mã dòng, phạm vi, hàng đợi và chủ hiện tại | Biết ai tiếp tục xử lý |
| Căn cứ | Loại nguồn, mã bằng chứng, hiệu lực và phạm vi | Truy được vì sao kết luận được chấp nhận |
| Kết luận theo tuyến | Đã khớp/chờ/mâu thuẫn, lý do quản trị | Không che lỗi bằng một trạng thái chung |
| Quyền | Vai trò, phân công và bản chính sách áp dụng | Kiểm tra đúng thẩm quyền tại thời điểm thao tác |
| Thời gian | Thời điểm nguồn, nhận dữ liệu, đối chiếu, ghi kết luận | Giải thích dữ liệu muộn và ảnh chụp cũ |
| Ngoại lệ | Mã việc, chủ, đầu mối nguồn, mốc rà soát | Việc thiếu căn cứ không biến mất |
| Đính chính | Bản bị thay, bản thay thế, căn cứ, người duyệt | Giữ lịch sử đã từng được sử dụng |

Không cần giữ toàn bộ giấy tờ hoặc kết quả trong dòng xác nhận. Tham chiếu bằng chứng phải có kiểm soát truy cập, thời hạn lưu giữ theo chính sách đã được cơ sở xác nhận và cách xử lý khi nguồn không còn truy xuất được. Những yêu cầu đó cần được chốt riêng, không tự bịa thời hạn pháp lý.

### 6.2. Bốn đồng hồ không được nhập làm một

- **Thời điểm nghiệp vụ nguồn:** khi đơn vị có trách nhiệm ghi nhận thay đổi có hiệu lực.
- **Thời điểm trung tâm nhận:** khi thông điệp đến hệ thống điều phối.
- **Thời điểm đối chiếu:** khi người thực hiện xem bộ dữ liệu có phiên bản.
- **Thời điểm ghi kết luận:** khi kết luận được chấp nhận lưu cùng kiểm tra quyền/phiên bản.

Nếu bản sửa có hiệu lực 08:10 nhưng đến 08:18, bản xác nhận chốt 08:12 không được viết lại như thể đã nhìn thấy dữ liệu lúc 08:18. Cần giữ kết luận lịch sử, mở việc xem lại theo phạm vi thay đổi và lưu bản mới. “Sai do dùng bản cũ” và “đã biết bản mới nhưng bỏ qua” là hai vấn đề khác nhau khi phân tích nhật ký.

## 7. Luồng đối chiếu tại điểm tiếp nhận công việc

```mermaid
flowchart TD
    A["Chọn dòng công việc theo quyền"] --> B["Đọc bộ tham chiếu và phiên bản nguồn"]
    B --> C{"Đủ bằng chứng hành chính?"}
    C -- Chưa --> D["Tạo ngoại lệ có chủ và đầu mối nguồn"]
    C -- Đủ --> E["Đối chiếu hồ sơ lượt chỉ định và nơi nhận"]
    E --> F{"Có bất đồng?"}
    F -- Có --> D
    F -- Không --> G["Kiểm lại quyền và phiên bản khi lưu"]
    G --> H{"Còn hợp lệ?"}
    H -- Không --> D
    H -- Có --> I["Lưu xác nhận đúng phạm vi"]
    D --> J["Người có quyền xác minh hoặc sửa nguồn"]
    J --> B
    I --> K["Bàn giao bước hành chính tiếp theo có bằng chứng"]
    K --> L["Theo dõi trạng thái thực hiện và tài chính riêng"]
```

### 7.1. Điểm cam kết của xác nhận

Kết luận chỉ được coi là đã lưu khi có một mã xác nhận và bằng chứng ghi nhận thành công cho bộ tham chiếu đó. Việc người dùng bấm nút nhưng mất phản hồi chưa đủ để kết luận thất bại hoặc thành công. Khi gửi lại, phải tra yêu cầu gốc và phân biệt:

- Cùng mã yêu cầu, cùng bộ nội dung: tìm kết quả đã ghi, không tạo bản xác nhận thứ hai có cùng hiệu lực.
- Cùng mã yêu cầu nhưng khác nội dung: đưa vào xung đột, không âm thầm thay bản cũ.
- Yêu cầu đính chính mới có nguồn/phạm vi: tạo phiên bản mới theo thẩm quyền, không giả là gửi lại.

### 7.2. Không có khoảng trống trách nhiệm

Người đang giữ hồ sơ xác nhận không cần có quyền sửa mọi nguồn, nhưng phải biết đã chuyển yêu cầu xác minh cho ai và khi nào xem lại. “Đã chuyển phòng khác” chỉ là trạng thái giao việc; chủ hiện tại chỉ thay đổi khi bàn giao đã được bên nhận có quyền xác nhận theo quy trình giả lập.

Trong lúc chờ, màn hình cần hiện điều thiếu, mã ngoại lệ và đầu mối phụ trách. Không gán toàn bộ trường hợp vào nhãn “lỗi người bệnh”, vì sai lệch có thể nằm ở bản ánh xạ, phiếu cũ, dòng việc chưa cập nhật hoặc nguồn tích hợp.

## 8. Sản phẩm mẫu: tên có vẻ đúng, nhưng bộ tham chiếu chưa đúng

### 8.1. Dữ kiện đóng của tình huống

Cơ sở giả lập `CS-IM2` có điểm tiếp nhận công việc `Q-IM2-02`. Ngày D, mọi thời điểm dùng UTC+07:00. Không có dữ liệu thật; các mã dịch vụ A/B là nhãn trừu tượng, không mô tả kỹ thuật hình ảnh.

- `HS-IM2-A` và `HS-IM2-B` đang bị nghi là hai hồ sơ của cùng chủ thể. Tại 08:00 chưa có quyết định xác minh hợp lệ, không được tự coi chúng là một.
- Hai lịch `AP-IM2-A` và `AP-IM2-B` cùng khung 08:30 và cùng nguồn lực giả lập. Có hai lượt `ENC-IM2-A` và `ENC-IM2-B`; chưa có hoạt động thực hiện ở cả hai khi phát hiện.
- `ORD-IM2-A/v3` thuộc `HS-IM2-A`, `ENC-IM2-A`. Bản v3 đã được nguồn có thẩm quyền phát hành lúc 07:55, quy định nơi nhận hành chính là `Q-IM2-02` thay `Q-IM2-01` ở v2. Nội dung quyết định chuyên môn không được mở hoặc diễn giải trong bài.
- Dòng `WL-IM2-A/v5` trên ảnh chụp đang xem vẫn ghim v2 và `Q-IM2-01`. Điều phối viên tại Q-IM2-02 không được xác nhận bằng cách sửa trực tiếp tên điểm trên ảnh chụp.
- `ORD-IM2-B/v1` thuộc hồ sơ B/lượt B; cùng mã dịch vụ trừu tượng với một phần yêu cầu A không tự chứng minh là trùng. Nguồn có thẩm quyền phải xác minh từng phạm vi.
- Căn cứ định danh hợp lệ của hồ sơ A là `ID-EV-IM2/v2`; phiên bản v1 đã bị thay thế. Vai trò `RC-IM2-02` có phân công `ASG-IM2/v5` để đối chiếu ở Q-IM2-02, không có quyền gộp hồ sơ, sửa chỉ định hoặc chi hoàn.

Mục tiêu của ca là kết thúc một lượt xác nhận hành chính đúng dữ kiện, giữ lịch sử sai lệch và chuyển các việc khác cho đúng chủ. Không yêu cầu người học thực hiện dịch vụ.

### 8.2. Bộ đối chiếu lúc 08:00

| Tuyến | Dữ liệu đang thấy | Kết luận tại 08:00 | Việc cần mở |
|---|---|---|---|
| Hồ sơ A | Có ID-EV-IM2/v2, đúng nguồn/phạm vi giả lập | Có căn cứ cho hồ sơ A | Chưa kết luận A/B cùng chủ thể |
| Hồ sơ B | Nghi trùng, chưa có quyết định | Chưa có căn cứ ánh xạ sang A | `EX-ID-IM2`, quản trị định danh |
| Lượt A | Liên kết hồ sơ A đúng theo nguồn tiếp nhận | Có thể dùng khi các tuyến khác khớp | Không kết luận đã thực hiện |
| Chỉ định A | Nguồn hiện hành v3 ở Q-02 | Phải dùng v3 | Không chấp nhận phiếu v2 |
| Dòng việc A | WL-A/v5 vẫn Q-01, ORD-A/v2 | Bất đồng với nguồn hiện hành | `EX-WL-IM2`, điều phối |
| Lịch B/lượt B | Có dấu hiệu nhập trùng nhưng chưa xử lý đủ quyền | Giữ nguyên lịch sử, chưa đếm là phục vụ thực tế | `EX-REG-IM2`, tiếp nhận |
| Tài chính | Có khoản thu gắn cả A/B theo dữ kiện mục 9 | Đối soát riêng | `EX-FIN-IM2`, viện phí |

Không có kết luận “VERIFIED” cho toàn bộ trường hợp ở mốc này. Việc một tuyến đúng không bù cho một tuyến khác đang mâu thuẫn.

### 8.3. Dòng thời gian xử lý có thẩm quyền

| Mốc | Sự kiện giả lập | Thay đổi được phép | Điều không được tự kéo theo |
|---|---|---|---|
| 08:00 | RC mở bất đồng WL | Giao EX-WL-IM2 cho điều phối; RC giữ theo dõi xác nhận | Không sửa ORD hoặc đánh dấu đã bắt đầu |
| 08:05 | Điều phối đối chiếu nguồn ORD-A/v3 | Lập WL-A/v6 đúng Q-02, ghim v3 và giữ v5 | Không tạo ORD-A thứ hai |
| 08:08 | Quản trị định danh ban hành QD-ID-IM2/v1 | Xác nhận B là hồ sơ trùng của A theo dữ kiện ca; giữ mã nguồn và ánh xạ có hiệu lực | Không tự hủy lịch, đổi chứng từ hoặc xóa B |
| 08:12 | Tiếp nhận xác minh chỉ có một lịch hợp lệ trong ca, chưa có thực hiện B | Hủy AP-B và ghi ENC-B nhập nhầm theo quyết định được phân quyền | Không ghi B là lượt đã phục vụ |
| 08:15 | Nguồn quản lý yêu cầu xác nhận B là yêu cầu nhập trùng và hủy trước thực hiện | ORD-B chuyển theo quyết định hợp lệ, giữ lịch sử; dòng việc B hết hiệu lực nhận mới | Không tự hoàn tiền hoặc xóa phí gốc |
| 08:20 | RC đọc lại nguồn, WL-A/v6 và phân công còn hiệu lực | Lưu ACK-IM2-A/1 cho đúng bộ tham chiếu hiện hành | Không kết luận chuyên môn, kết quả hoặc thu đủ |
| 08:21 | Cùng yêu cầu lưu ACK được gửi lại do mất phản hồi | Trả ACK-IM2-A/1; lưu dấu vết lần nhận lại | Không tạo ACK có hiệu lực thứ hai |
| 08:25 | Viện phí ghi điều chỉnh B theo phê duyệt riêng | Giảm nghĩa vụ và lập phải hoàn như mục 9 | Không coi lệnh hoàn là tiền đã chi |
| 08:35 | Nguồn thanh toán xác nhận hoàn thành công | Ghi thực hoàn một lần và đọc lại đối soát | Không đổi thời điểm xác nhận 08:20 thành 08:35 |

Việc xử lý A/B cùng chủ thể đã được con người có quyền xác minh trong ca. Một ứng dụng học tập không được bỏ bước đó chỉ vì tên trùng hoặc vì cần làm khớp tổng tiền.

### 8.4. Kết luận hành chính ở mốc 08:20

| Đầu ra | Nội dung được xác nhận | Điều còn mở hoặc nằm ngoài |
|---|---|---|
| Hồ sơ xác nhận A | HS-A theo ID-EV/v2, ENC-A/v4, ORD-A/v3, AP-A/v2, WL-A/v6, Q-02, ASG/v5 | Các hành động kế tiếp phải kiểm tra đúng phạm vi của chúng |
| Bất đồng WL | Bản cũ v5 giữ lịch sử; v6 đã được đọc lại và đối chiếu | Không xóa nguyên nhân nguồn chậm cập nhật |
| Hồ sơ trùng | Có QD-ID và ánh xạ được phép dùng | Không tự gộp nội dung chuyên môn khác |
| Lịch/lượt B | Hủy lịch B, lượt B nhập nhầm có căn cứ | Không đếm lượt B là lần thực hiện |
| Chỉ định B | Đã hủy theo quyết định riêng trước thực hiện | Tài chính còn quy trình riêng |
| Thu/hoàn | Mới đang đối soát ở mốc 08:20 | Không ghi đã hoàn 160.000 trước xác nhận 08:35 |

Sổ ở 08:20 không chứa sự kiện bắt đầu hay hoàn thành dịch vụ A. Nếu về sau nguồn có quyền cung cấp những sự kiện đó, hệ thống tiếp nhận theo định danh và phiên bản riêng; không tự tạo chúng từ ACK-IM2-A/1.

### 8.5. Bộ bàn giao nghiệm thu của ca IM2

Sản phẩm BA là bộ kết luận theo mốc dưới đây, đi cùng bảng nguồn ở mục 8.2, dòng thời gian ở mục 8.3 và các sổ tiền ở mục 9. Không gom bằng chứng có sau vào ảnh chụp trước đó. Các mã viết tắt HS-A, ORD-A, WL-A trong bảng vẫn chỉ các mã đầy đủ của ca IM2.

| Thành phần bàn giao | Nội dung phải đọc lại được | Trạng thái và chủ theo dõi |
|---|---|---|
| Kết luận hành chính 08:20 | ACK-IM2-A/1; HS-A theo ID-EV/v2, ENC-A/v4, ORD-A/v3, AP-A/v2, WL-A/v6 tại Q-02; RC theo ASG/v5; mã yêu cầu SAVE-ACK-IM2-01 | Một kết luận cho đúng phạm vi; không có sự kiện bắt đầu do ACK sinh ra |
| Bất đồng và sửa nguồn | EX-WL giữ v5, WL/v6 và căn cứ; QD-ID cùng ánh xạ B→A; quyết định riêng cho lịch/lượt/yêu cầu B | RC theo dõi xác nhận; COORD, ID, REG và ORD chịu phần thuộc quyền; không xóa B |
| Gửi lại 08:21 | Hai lần gửi cùng SAVE-ACK-IM2-01, một yêu cầu duy nhất, cùng ACK/1 | Tác động một lần; giữ dấu vết truyền lại |
| Phối hợp tài chính 08:20 | Thu lịch sử còn nguyên; việc đối soát đang mở, chưa có điều chỉnh 08:25 hoặc xác nhận hoàn 08:35 tại mốc này | FIN giữ EX-FIN; chưa ghi đã giảm phí hoặc đã hoàn |
| Ảnh chụp sau điều chỉnh 08:25 | Nghĩa vụ 600.000; tiền ròng theo sổ 600.000; phải thu BH 160.000; phải hoàn NB 160.000 | FIN/CASH theo đúng quyền; chưa đóng việc hoàn chỉ vì đã duyệt |
| Ảnh chụp sau xác nhận 08:35 | Giao dịch hoàn NB 160.000 thành công gắn khoản thu gốc và người nhận hợp lệ; tiền ròng 440.000; BH phải thu 160.000 | Đóng phạm vi hoàn sau đối soát; công nợ BH vẫn có chủ, chưa tất toán |

**Bốn lựa chọn thiết kế cần giải thích khi bàn giao:**

1. **Kết luận ghim cả bộ, không chỉ hồ sơ:** HS-A đúng không sửa được WL/v5 đang trỏ ORD/v2. Giữ từng phiên bản giúp chỉ ra bất đồng đã được xử lý trước ACK/1.
2. **Mỗi sửa nguồn có chủ và quyết định riêng:** QD-ID xác minh quan hệ hồ sơ, không thay quyết định về lịch, lượt, yêu cầu hay tiền. Quyền gộp hồ sơ không trở thành quyền xóa lịch sử hoặc chuyển tiền.
3. **Tách truyền khỏi kết luận:** hai lần gửi lưu không phải hai xác nhận mới. Mã yêu cầu và nội dung bảo vệ tác động một lần; lịch sử lần gửi giải thích thao tác lặp.
4. **Tách sổ theo mốc và bên:** 08:20 không thể đã biết giao dịch 08:35. Bảng từng bên giữ cả phải thu và phải hoàn dù tổng tiền bằng nghĩa vụ, để biết điều đã khớp và điều còn mở.

| Mã | Given — Dữ kiện | When — Hành động kiểm thử | Then — Đầu ra nghiệm thu |
|---|---|---|---|
| SP-01 | ID-EV/v2 hợp lệ nhưng WL/v5 còn ghim ORD/v2 ở Q-01 | RC tại Q-02 yêu cầu lưu | Giữ bất đồng có chủ; chưa có ACK cho ORD/v3; không tự sửa nơi nhận trên ảnh chụp |
| SP-02 | WL/v6 đã đọc lại, các tuyến trong phạm vi và quyền RC còn hợp lệ 08:20 | Lưu đúng bộ tham chiếu | Một ACK/1 có nguồn, phiên bản, phân công; không sinh bắt đầu, kết quả, phí hoặc giao dịch |
| SP-03 | SAVE-ACK-IM2-01 đã ghi thành công | Nhận lại cùng mã/nội dung 08:21 | Tìm về ACK/1, không tăng kết luận; vẫn kiểm quyền xem kết quả trả về, giữ dấu vết gửi lại |
| SP-04 | Đã giảm nghĩa vụ B, mới duyệt hoàn NB 160.000 | Xuất bảng trước 08:35 | 600.000 = 600.000 + 160.000 − 160.000; phải hoàn có chủ, chi thành công chưa tăng |
| SP-05 | Nguồn xác nhận hoàn đúng giao dịch 160.000 lúc 08:35 | Đối soát rồi nhận lại phản hồi | Một lần chi; ròng 440.000, BH phải thu 160.000; ảnh chụp 08:20/08:25 không bị viết lại |

**Nhánh biên độc lập:** Nếu ngay trước lần lưu 08:20, ORD-A/v4 thay nơi nhận hoặc quyền RC bị thu hồi, không dùng bộ đã mở để ghi ACK mới cho v4. Giữ bằng chứng, mở việc xem lại đúng phạm vi và bàn giao đầu mối có quyền; chỉ lưu mới sau khi đọc lại các nguồn liên quan. Nếu ACK/1 đã lưu hợp lệ trước thay đổi, nó vẫn là lịch sử đúng ở thời điểm cũ, không bị sửa thành chưa từng tồn tại. Nhánh này không cộng thêm kết luận vào ca thành công.

## 9. Đối soát viện phí: xác nhận đúng dữ liệu không tạo tiền mới

### 9.1. Giả định tài chính của ca

Sổ tài chính giả lập đã xác nhận nghĩa vụ theo thỏa thuận cho A/B trước khi phát hiện nhập trùng. Đây là dữ kiện để học đối soát nghĩa vụ và tiền ứng trước, không phải kết luận ghi nhận doanh thu, dịch vụ đã hoàn thành hay quyền lợi bảo hiểm thực tế. Bên chi trả `BH-IM2` đã xác nhận phần chịu trong ca; “đã xác nhận nghĩa vụ” vẫn khác “đã chuyển tiền”.

Chính sách giả lập cho B: sau quyết định hủy hợp lệ trước thực hiện, giảm toàn bộ nghĩa vụ B, không phí hủy; phần NB đã nộp cho B phải hoàn theo phê duyệt riêng, không bù sang công nợ BH. Không có tiền ngoài phạm vi, thuế, phí cổng hoặc nợ kỳ trước.

| Dòng | Nghĩa vụ đã ghi trước hủy | NB chịu | BH chịu | NB đã nộp | BH đã nộp |
|---|---:|---:|---:|---:|---:|
| A | 600.000 | 240.000 | 360.000 | 240.000 | 200.000 |
| B | 400.000 | 160.000 | 240.000 | 160.000 | 0 |
| **Tổng** | **1.000.000** | **400.000** | **600.000** | **400.000** | **200.000** |

Khoản BH 200.000 đã được phân bổ cho A bằng nguồn chứng từ của ca. Không chuyển nó sang B để làm phép tính thuận tiện.

### 9.2. Giảm nghĩa vụ khác chi hoàn

Viện phí ghi `ADJ-IM2-B = -400.000` tham chiếu dòng phí B và quyết định hủy. Phần NB giảm 160.000, phần BH giảm 240.000. Dòng gốc vẫn còn; không sửa số tiền gốc thành 0. Sau đó người có quyền duyệt khoản hoàn NB 160.000 gắn đúng khoản thu gốc và người nhận hợp lệ trong mô hình.

**Sau điều chỉnh, trước xác nhận hoàn:**

| Bên | Nghĩa vụ hiện hành | Tiền đã nhận | Đã hoàn thành công | Tiền ròng đang ghi nhận | Phải thu | Phải hoàn |
|---|---:|---:|---:|---:|---:|---:|
| NB | 240.000 | 400.000 | 0 | 400.000 | 0 | 160.000 |
| BH | 360.000 | 200.000 | 0 | 200.000 | 160.000 | 0 |
| **Tổng** | **600.000** | **600.000** | **0** | **600.000** | **160.000** | **160.000** |

Đối chiếu trong phạm vi giả định: **600.000 = 600.000 + 160.000 − 160.000**. Tổng tiền đang giữ bằng nghĩa vụ không có nghĩa đã hết mọi khoản: cơ sở còn phải thu BH 160.000 và phải hoàn NB 160.000. Không bù hai bên để báo tất toán.

**Sau xác nhận hoàn thành công lúc 08:35:**

| Bên | Nghĩa vụ hiện hành | Tiền đã nhận | Đã hoàn thành công | Tiền ròng | Phải thu | Phải hoàn |
|---|---:|---:|---:|---:|---:|---:|
| NB | 240.000 | 400.000 | 160.000 | 240.000 | 0 | 0 |
| BH | 360.000 | 200.000 | 0 | 200.000 | 160.000 | 0 |
| **Tổng** | **600.000** | **600.000** | **160.000** | **440.000** | **160.000** | **0** |

Đối chiếu: **600.000 = 440.000 + 160.000**. Khoản BH còn 160.000 tiếp tục có chủ theo dõi. Không tạo khoản hoàn BH 240.000 vì phần đó chưa từng nhận; giảm nghĩa vụ chưa thu không phải một giao dịch chi.

### 9.3. Ba loại thay đổi không được tự sinh phí

- Gửi lại ACK vì mất phản hồi không tạo chỉ định hoặc dòng phí thứ hai.
- Đính chính liên kết hồ sơ/lượt đúng quyền không chứng minh có hoạt động mới; cần giữ chứng từ và đối soát riêng nếu có liên kết tài chính sai.
- Bản kết quả v2 thay v1 để sửa tham chiếu hành chính, nếu không có lần cung cấp mới theo dữ kiện đã được nguồn xác nhận, không tự tạo phí mới. Giữ chuỗi phiên bản và việc thông báo theo quyền; không diễn giải nội dung kết quả trong bài.

Nếu một đề xuất phí trùng mới chỉ ở nháp, chặn/từ chối đề xuất có dấu vết; không tạo bút toán giảm như thể khoản nháp đã được ghi sổ. Nếu đã ghi, việc điều chỉnh cần căn cứ và người có quyền riêng.

## 10. Ngoại lệ phải đặc tả trước

### 10.1. Có phiếu cũ nhưng màn hình nguồn chưa tải được

Không giả định phiếu là mới nhất chỉ vì vừa được mang tới. Ghi nguồn hiện có, phiên bản quan sát được và điều chưa xác minh; đưa vào hàng đợi có chủ. Đường xử lý ngoại lệ theo chính sách cơ sở cần chỉ rõ người có thẩm quyền xác nhận đầu vào và phạm vi cho phép, không cung cấp nút sửa ngày để làm phiếu có vẻ mới.

### 10.2. Chỉ định đổi sau khi đã xác nhận

Nếu ORD-A/v4 xuất hiện sau ACK/1 và thay nơi nhận, giữ ACK/1 như lịch sử. Tạo việc xem lại, kiểm quyền và đối chiếu v4 với dòng việc hiện hành. Không áp phản hồi cũ cho v4, không ghi đè ACK/1 để đổi tham chiếu v3 thành v4. Nếu đã có hoạt động do nguồn xác nhận, chuyển người có thẩm quyền xử lý phạm vi; không xóa sự kiện ấy để quay về nhánh “chưa bắt đầu”.

### 10.3. Hai điểm cùng nhìn thấy một dòng việc

Hiển thị được không đồng nghĩa cả hai đều được nhận trách nhiệm. Theo chính sách giả lập của ca, một phạm vi độc quyền chỉ có một nơi nhận hiệu lực. Khi nơi khác yêu cầu nhận, đối chiếu phiên bản/phân công hiện hành và trả trạng thái phù hợp hoặc mở bàn giao. Không xóa lịch sử một nơi đã làm chỉ để kết luận “không trùng”.

### 10.4. Tên giống nhau, căn cứ định danh chưa đủ

Không tự chọn hồ sơ có lịch hẹn gần hơn hoặc có biên lai lớn hơn. Tạo hồ sơ bất đồng, chỉ chia sẻ dữ kiện cần thiết cho quản trị định danh và tiếp nhận. Nếu kết luận chưa đủ, giữ phạm vi chưa được xác nhận; không dùng nhãn “đúng” để chuyển trách nhiệm cho người nhận kế tiếp.

### 10.5. Yêu cầu gộp hồ sơ đã được duyệt nhưng viện phí còn tranh chấp

Ánh xạ định danh hợp lệ không sửa chứng từ thu theo người hoặc tài khoản mới một cách ngầm định. Giữ mã hồ sơ nguồn, mã lượt/tài khoản, nguồn nộp tiền và quyết định được phép sử dụng. Chuyển vụ việc viện phí cho chủ có quyền, báo rõ đối soát định danh đã xong nhưng tài chính còn mở.

### 10.6. Hoàn tiền mất phản hồi

Giữ khoản hoàn ở trạng thái chưa rõ kết quả theo dữ liệu hiện có, tra giao dịch gốc và giao đầu mối đối soát. Chưa có bằng chứng thành công thì chưa giảm tiền ròng đang ghi nhận, nhưng cũng không khẳng định chắc chắn nguồn chi chưa trả. Không lập mã mới để vượt qua giao dịch chưa rõ và chi thêm lần nữa.

## 11. Đồng thời, gửi lặp và thứ tự sự kiện

### 11.1. Kiểm tra lúc lưu phải bảo vệ bộ tham chiếu

Nếu người dùng mở WL-A/v6 ở 08:19 và điều phối đổi sang v7 ở 08:20, kết luận đang gửi cần được kiểm tra với phiên bản mà nó thực sự đã đối chiếu. Nếu thay đổi ảnh hưởng phạm vi, trả xung đột và yêu cầu đối chiếu lại phần cần thiết. Không tự gắn kết luận cũ vào v7 rồi coi là người dùng đã đồng ý.

Bài chỉ yêu cầu hành vi nghiệp vụ; triển khai kỹ thuật phải lựa chọn cơ chế nhất quán phù hợp. Một lần kiểm tra đúng phiên bản của một bản ghi chưa tự bảo đảm toàn bộ hồ sơ, chỉ định và phân công ở nhiều hệ thống đã nhất quán.

### 11.2. Mã yêu cầu lưu không thay mã xác nhận

Trong ca có một yêu cầu `SAVE-ACK-IM2-01`, được gửi hai lần, nhưng chỉ một kết luận `ACK-IM2-A/1` có hiệu lực. Cần đếm riêng số lần truyền, số yêu cầu duy nhất và số phiên bản xác nhận. Nếu lần gửi thứ hai đổi chủ thể hoặc chỉ định mà giữ cùng mã yêu cầu, đó là mâu thuẫn nội dung, không phải bằng chứng để cập nhật bản thứ nhất.

### 11.3. Bản tin cũ đến sau bản mới

Giả sử v3 đã được nguồn chấp nhận trước v2 đến trung tâm. Bản v2 vẫn được ghi nhận như lịch sử nhận tin nhưng không thay v3 thành hiện hành. Nếu chỉ có dấu thời gian nhận mà không có phiên bản hoặc căn cứ nguồn đáng tin cậy, tạo việc xác minh, không chọn bừa bản đến cuối.

## 12. Nhật ký, báo cáo và phạm vi được nhìn thấy

### 12.1. Ba lớp bằng chứng

| Lớp | Cần trả lời | Ví dụ trong ca |
|---|---|---|
| Lịch sử nghiệp vụ | Ai xác nhận bộ nào, phiên bản nào, vì sao đính chính? | ACK/1 dựa trên ORD/v3 và WL/v6 |
| Nguồn gốc dữ liệu | Bản hiện hành đến từ đâu, thay bản nào? | WL/v6 theo quyết định nguồn, giữ v5 |
| Nhật ký truy cập/an ninh | Ai xem, xuất, bị từ chối hoặc đổi quyền? | RC xem trường được cấp; FIN không đọc nội dung kết quả |

FHIR R4 AuditEvent hỗ trợ ghi dấu sự kiện phục vụ kiểm soát truy cập và an ninh. Nhật ký đó không thay quyết định nghiệp vụ hay chứng từ tiền; báo cáo cho người dùng cần giới hạn trường theo vai trò. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Một bản ghi minh họa ở mức nghiệp vụ có thể giữ các giá trị sau:

```text
Event: EVT-IM2-020
Action: ADMIN_ACK_COMMITTED
Actor: RC-IM2-02
Assignment: ASG-IM2/v5
Target: ACK-IM2-A/1
Evidence: ID-EV-IM2/v2; ENC-A/v4; ORD-A/v3; WL-A/v6
Request: SAVE-ACK-IM2-01
RecordedAt: 08:20 ngày D, UTC+07:00
Outcome: lưu thành công một kết luận trong phạm vi đã xác định
Excluded: không xác nhận thực hiện, không mở quyền chuyên môn, không ghi thu/hoàn
```

Không đưa bản sao đầy đủ hồ sơ hoặc nội dung ảnh vào nhật ký chỉ để tiện truy lại. Cần có cơ chế tham chiếu, quyền đọc và quản trị lưu giữ đã được phê duyệt.

### 12.2. Báo cáo nên tách mẫu số

Ở mốc cuối của ca, có thể báo: hai hồ sơ lịch sử, một ánh xạ định danh được duyệt, hai lịch lịch sử trong đó một hủy, hai lượt lịch sử trong đó một nhập nhầm, hai yêu cầu lịch sử trong đó một hủy, một xác nhận hành chính hiện hành A. Số lần gửi lưu ACK là hai, số yêu cầu lưu duy nhất là một. Không biến các con số ấy thành số dịch vụ đã thực hiện.

Báo cáo thời gian đối chiếu cần định nghĩa bắt đầu/kết thúc, giờ nguồn/giờ nhận, khoảng chờ nguồn và các trường hợp thiếu mốc. Thời hạn rà soát trong bài là mục tiêu hành chính giả lập; không gọi nó là mức khẩn cấp chuyên môn. Khi không có dữ kiện, hiển thị chưa đủ để tính, không gán 0 phút.

### 12.3. Màn hình theo vai trò

- **Điểm tiếp nhận công việc:** thấy đúng bộ tham chiếu, phiên bản hiện hành, phần đang bất đồng, chủ việc và đường phối hợp; không hiển thị toàn bộ tài chính hoặc nội dung ảnh chỉ để đối chiếu ID.
- **Quản trị định danh:** thấy căn cứ cần xác minh hồ sơ, nguồn và lịch sử; không tự có quyền duyệt hủy dịch vụ/hoàn tiền.
- **Điều phối:** thấy nơi nhận/phân công, phiên bản và trạng thái bàn giao; không tự có quyền thay quyết định chuyên môn.
- **Viện phí/thu ngân:** thấy dòng phí, nghĩa vụ, thu/hoàn và căn cứ tài chính cần thiết; không cần đọc hình ảnh hoặc nội dung kết quả.
- **Người giám sát:** nhận báo cáo tổng hợp và liên kết theo quyền; việc có quyền xem báo cáo không đồng nghĩa được truy mọi trường gốc.

## 13. Tiêu chí nghiệm thu gợi ý

Các tiêu chí dưới đây chỉ kiểm thử nghiệp vụ trên bộ dữ liệu giả lập, không dùng để vận hành thiết bị hoặc thực hiện dịch vụ thật.

| Mã | Đầu vào/hành động | Kết quả quan sát được |
|---|---|---|
| AC-01 | RC mở WL-A/v5 trong khi nguồn ORD-A hiện hành v3 | Hiện bất đồng nơi nhận/phiên bản; chưa có ACK hợp lệ cho v3 |
| AC-02 | Chỉ biết HS-A/B cùng tên nhưng chưa có quyết định | Không tự tạo ánh xạ hoặc gộp; EX-ID có chủ |
| AC-03 | QD-ID hợp lệ xác nhận hồ sơ trùng | Lưu ánh xạ và mã cũ; AP-B/ENC-B/ORD-B không tự đổi trạng thái |
| AC-04 | WL-A/v6, căn cứ và quyền đều hợp lệ | Lưu ACK/1 đúng bộ tham chiếu; không sinh sự kiện bắt đầu |
| AC-05 | Gửi lại SAVE-ACK-IM2-01 cùng nội dung | Trả kết quả cũ, một kết luận hiệu lực; lưu dấu vết lần gửi lại |
| AC-06 | Gửi cùng mã lưu nhưng đổi hồ sơ hoặc ORD | Trả mâu thuẫn, không sửa ACK cũ và không tạo phí |
| AC-07 | Quyền RC hết hiệu lực giữa lúc mở và lưu | Không nhận hành động vượt quyền; giữ việc mở có đầu mối bàn giao |
| AC-08 | ORD đổi bản ảnh hưởng phạm vi sau ACK/1 | Giữ ACK/1 lịch sử, tạo việc xem lại; không tự trỏ sang bản mới |
| AC-09 | Duyệt giảm nghĩa vụ B nhưng hoàn chưa được xác nhận | Tiền đang giữ 600.000; phải thu BH 160.000; phải hoàn NB 160.000 |
| AC-10 | Hoàn 160.000 thành công, cùng thông báo tới hai lần | Chỉ một lần chi; tiền ròng 440.000; BH còn phải thu 160.000 |
| AC-11 | Tạo bản kết quả v2 chỉ sửa tham chiếu theo quyết định | Giữ v1 và quan hệ thay thế; không coi là dịch vụ/phí mới |
| AC-12 | FIN xuất báo cáo đối soát | Nhận trường tài chính cần thiết; không kèm ảnh/nội dung chuyên môn ngoài quyền |

Một lần kiểm thử phải chỉ ra dữ liệu nguồn trước/sau, ai có quyền, phiên bản nào được xem và bằng chứng đọc lại. Chỉ nhìn thông báo “thành công” không đủ để nghiệm thu quyền, liên kết, trách nhiệm và tiền.

## Lỗi thường gặp và cách sửa

| Sai lệch | Hệ quả | Cách sửa mô hình |
|---|---|---|
| “Đúng tên” là đủ | Có thể nối nhầm hồ sơ cùng tên hoặc bỏ qua mã khác nguồn | Đối chiếu bộ mã/nguồn/căn cứ theo chính sách được duyệt; giữ hàng đợi bất đồng |
| Một lần quét đồng nghĩa mọi tuyến đã xác nhận | Bỏ qua lượt, phiên bản chỉ định và nơi nhận | Mỗi tuyến có kết luận/bằng chứng; thao tác đọc mã chỉ là một đầu vào |
| Cùng mã dịch vụ là chỉ định trùng | Có thể hủy nhầm yêu cầu độc lập có thẩm quyền | Chỉ mở nghi trùng, để đúng vai trò xác nhận phạm vi |
| Sửa trực tiếp nguồn để màn hình hết cảnh báo | Mất người ban hành, lịch sử và trách nhiệm | Chuyển đúng người sửa nguồn, lưu bản trước/sau và đọc lại |
| Xác nhận hành chính là được bắt đầu | Trộn dữ liệu với quyết định chuyên môn | Ghi rõ phạm vi ACK và các sự kiện riêng cần từ nguồn có quyền |
| Quyền lúc mở được dùng mãi | Có thể lưu khi phân công đã hết hiệu lực | Kiểm quyền tại hành động và giữ sự kiện bàn giao phần còn mở |
| Gộp hồ sơ tự đổi mọi chứng từ | Chuyển tiền hoặc xóa căn cứ thu sai thẩm quyền | Giữ nguồn và hồ sơ đối soát riêng theo từng luồng |
| Có quyết định hoàn là tiền đã ra | Báo sai tiền thực giữ và có thể hoàn hai lần | Đợi xác nhận giao dịch, tra mã gốc khi chưa rõ kết quả |
| Thông điệp cuối cùng luôn mới nhất | Bản cũ đến muộn có thể đè bản hiện hành | Dùng nguồn/phiên bản/hiệu lực; thiếu căn cứ thì xác minh |
| Xóa dòng sai thay vì đính chính | Không giải thích được báo cáo lịch sử | Giữ lịch sử, bản thay thế, lý do và tác động các bên |

## Bài thực hành

Mỗi bài bên dưới là một bộ dữ kiện riêng, không cộng số hoặc kết luận vào ca IM2.

### Bài 1: Căn cứ đúng nhưng phiếu đang cũ

`HS-X` có căn cứ `ID-X/v2` hợp lệ. `ENC-X/v3` thuộc HS-X. Nguồn hiện hành `ORD-X/v5` đã chuyển nơi nhận từ Q-A sang Q-B; `WL-X/v4` tại Q-A vẫn ghim ORD/v4. Nhân viên Q-B có quyền xem và xác nhận tại Q-B, không có quyền sửa ORD hoặc WL. Chưa có bằng chứng thực hiện.

Yêu cầu:

1. Lập bảng theo tuyến, ghi điều đã đủ và điều chưa đủ.
2. Chỉ ra ai phải sửa nguồn nào, ai giữ việc khi chờ và bằng chứng cần đọc lại.
3. Viết hai tiêu chí nghiệm thu cho lần xác nhận hợp lệ sau cập nhật và cho việc không tự tạo sự kiện bắt đầu.

### Bài 2: Hai lần gửi và một lần thu hồi quyền

Nhân viên mở đúng bộ tham chiếu lúc 09:00. Yêu cầu lưu `REQ-Y-01` cùng bộ nội dung được gửi lúc 09:02; chưa biết kết quả vì mất phản hồi. Phân công bị thu hồi hiệu lực lúc 09:03. Cùng yêu cầu được gửi lại lúc 09:04; hệ thống phải đối chiếu lịch sử tiếp nhận và kết quả của lần đầu, không tự suy đoán nó đã lưu hay chưa. Một đầu mối thay thế có quyền được chỉ định nhưng chưa nhận bàn giao.

Yêu cầu:

1. Nêu hai nhánh: lần đầu đã được lưu hợp lệ lúc 09:02 và lần đầu chưa được ghi nhận.
2. Phân biệt tra kết quả lịch sử với tạo kết luận mới lúc 09:04; quyền xem kết quả cũng phải được kiểm tra.
3. Xác định chủ việc và bằng chứng bàn giao để không mất trách nhiệm khi người cũ hết quyền.

### Bài 3: Tổng tiền bằng nghĩa vụ nhưng vẫn còn phải thu/phải hoàn

Một tài khoản có hai dòng M/N. M có nghĩa vụ 700.000, NB chịu 280.000, BH chịu 420.000. N có nghĩa vụ 300.000, NB chịu 120.000, BH chịu 180.000. NB đã nộp đủ 400.000; BH đã trả 300.000 và toàn bộ khoản này đã phân bổ cho M. N bị hủy trước thực hiện bằng quyết định hợp lệ; chính sách giả lập giảm toàn bộ N, không phí hủy. Khoản hoàn NB 120.000 đã được duyệt nhưng chưa chi; không có khoản ngoài phạm vi.

Yêu cầu:

1. Lập bảng nghĩa vụ, tiền ròng, phải thu và phải hoàn theo bên trước khi chi.
2. Tính lại sau khi hoàn được nguồn thanh toán xác nhận thành công.
3. Nêu vì sao không hoàn BH 180.000 và không lấy khoản phải hoàn NB bù nợ BH.
4. Nêu kết luận nào về liên kết hồ sơ vẫn không được suy ra từ bảng tiền đã khớp.

### Bài 4: Bản sửa kết quả không phải lần thực hiện thứ hai

Ca `ENC-Z` có một yêu cầu, một bản ghi thực hiện đã được nguồn có thẩm quyền xác nhận, một dòng phí 450.000 và bản kết quả `REP-Z/v1`. Vai trò phát hành duyệt `REP-Z/v2` chỉ sửa tham chiếu hành chính; nội dung chuyên môn không được mở trong bài. Dòng công việc W-Z thuộc Q-Z; nguồn gửi thông báo v2 hai lần cùng mã. Người được xem thông báo v1 vừa bị thu hồi quyền xem v2, nhưng còn việc theo dõi bàn giao chưa đóng. Đề xuất phí thứ hai 450.000 mới ở nháp, chưa ghi sổ.

Yêu cầu:

1. Lập danh sách đối tượng/sự kiện phải giữ và số lượng hiện hành so với lịch sử.
2. Thiết kế nhánh nhận lặp, kiểm quyền, chuyển chủ việc và xác nhận bên nhận đúng phiên bản.
3. Nêu cách xử lý đề xuất phí nháp và vì sao không tạo một bút toán giảm cho khoản chưa ghi.
4. Viết ba tiêu chí nghiệm thu không đòi người học xem hay diễn giải hình ảnh.

Khi tự đối chiếu bài làm, cần chỉ ra nguồn và người có quyền cho mỗi kết luận; không chấp nhận đáp án chỉ gồm “báo lỗi” hoặc “cho qua”. Đối với bài tiền, kiểm từng bên trước rồi mới cộng tổng. Đối với phiên bản, ghi rõ cái gì còn hiện hành và cái gì chỉ là lịch sử.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng cần giữ cả điều đã biết và khoảng trống:

| Tuyến | Kết luận từ dữ kiện | Việc tiếp theo |
|---|---|---|
| Định danh | HS-X có ID-X/v2 hợp lệ | Giữ căn cứ/phạm vi, không chọn hồ sơ khác để khớp WL |
| Lượt | ENC-X/v3 thuộc HS-X | Đọc lại liên kết ở nguồn tại mốc lưu |
| Chỉ định | ORD-X/v5 hiện hành tại Q-B | Không dùng v4 xác nhận thay v5 |
| Danh sách việc | WL-X/v4 tại Q-A đang ghim ORD/v4 | COORD có quyền cập nhật WL theo ORD/v5, giữ bản cũ; RC không tự sửa |
| Quyền | RC tại Q-B được xem và xác nhận theo phân công | Kiểm lại lúc lưu, không mở quyền sửa ORD/WL |
| Tài chính phối hợp | Đề không cung cấp số tiền | Ghi chưa có dữ kiện và đầu mối phối hợp nếu cần; không suy thiếu tiền hay tất toán |

RC vẫn theo dõi bất đồng khi yêu cầu COORD sửa WL; đầu mối ORD chỉ cần xác minh nếu có nghi vấn chính nguồn đó, không sửa ORD/v5 vốn đúng. Đọc lại WL mới, ORD/v5, ENC/v3, ID/v2 và quyền. **AC1:** Given WL mới ghim ORD/v5 ở Q-B và căn cứ còn hợp lệ, When RC lưu, Then có một xác nhận đúng bộ phiên bản, giữ WL cũ. **AC2:** Given vừa ghi xác nhận hành chính nhưng chưa có sự kiện thực hiện từ nguồn, When xem tiến độ, Then chưa có sự kiện bắt đầu do ACK tự sinh. Hai tiêu chí bảo vệ dữ liệu, không quyết định chuyên môn.

**Bài 2.** Không lấy giờ gửi làm giờ đã lưu; phải xác minh lần đầu:

| Kết quả lần đầu | Xử lý lúc 09:04 | Bằng chứng giữ lại |
|---|---|---|
| Đã lưu hợp lệ 09:02 | Tra kết luận cũ, không tạo thứ hai; chỉ trả trường người yêu cầu còn quyền xem | REQ-Y-01, nội dung, mốc lưu, phân công hợp lệ lúc đó, dấu vết gửi lại |
| Chưa ghi kết luận | Không ghi mới bằng phân công đã thu hồi; chuyển việc cho đầu mối có quyền | Yêu cầu ban đầu, trạng thái chưa có kết luận, căn cứ thu hồi; không giả lưu mới đã xảy ra 09:02 |

Nếu chưa xác minh được, giữ trạng thái chưa rõ và đầu mối đối soát, không tùy chọn nhánh. Quyền tra lịch sử khác quyền ghi mới; kết luận cũ vẫn hợp lệ nhưng có thể không được tiết lộ cho người hết quyền xem. Việc mở phải còn đầu mối hoặc quản lý hàng đợi chịu trách nhiệm. Đề chưa nói người thay thế đã nhận nên chưa báo bàn giao xong; cần sự kiện nhận có phạm vi, người, quyền và mốc rà soát. Không khôi phục quyền cũ để làm cho xong.

**Bài 3.** Sau hủy N chỉ còn nghĩa vụ M; khoản BH 300.000 đã nhận thuộc M giữ nguyên:

| Bên | Nghĩa vụ hiện hành | Đã thu | Đã hoàn trước chi | Tiền ròng trước chi | Phải thu | Phải hoàn |
|---|---:|---:|---:|---:|---:|---:|
| NB | 280.000 | 400.000 | 0 | 400.000 | 0 | 120.000 |
| BH | 420.000 | 300.000 | 0 | 300.000 | 120.000 | 0 |
| Tổng | 700.000 | 700.000 | 0 | 700.000 | 120.000 | 120.000 |

Trước chi: **700.000 = 700.000 + 120.000 − 120.000**. Sau hoàn NB 120.000 thành công, NB thu ròng 280.000, BH thu ròng 300.000, tổng **580.000**; BH phải thu **120.000**, phải hoàn 0. Kiểm tra **700.000 = 580.000 + 120.000**. BH chưa nộp 180.000 của N nên đó là giảm nghĩa vụ chưa thu, không phải chi hoàn. Không lấy quyền nhận lại tiền của NB bù nợ BH. Tiền khớp cũng không chứng minh HS, ENC, ORD liên kết đúng: cần căn cứ nguồn/quyền riêng, không suy từ tổng.

**Bài 4.** Giữ một yêu cầu, một lần thực hiện được xác nhận, một dòng phí đã ghi **450.000**, một danh tính kết quả với **hai phiên bản v1/v2**; v2 hiện hành, v1 còn lịch sử. Hai lần nhận cùng mã là hai dấu vết truyền của một thông điệp duy nhất, không phải hai bản kết quả mới. Giữ/từ chối đề xuất phí nháp để xác minh vì chưa có lần cung cấp mới; không ghi giảm vì khoản đó chưa vào sổ.

Thông báo v2 không tự cấp quyền cho người từng xem v1. Giữ công việc có đầu mối, chuyển vai trò có quyền bằng bàn giao xác nhận; người cũ chỉ thấy phần phối hợp còn được phép, không nhận bản sao vượt quyền. Biên nhận bên nhận phải ghim v2 và phạm vi, không dùng ACK v1 đóng việc v2.

- **AC1:** Given hai lần nhận cùng mã/nội dung v2, When đối chiếu, Then một tác động nghiệp vụ, hai dấu vết nhận, giữ cả v1/v2 và nguồn.
- **AC2:** Given người cũ không được xem v2, người mới chưa nhận việc, When phát thông báo, Then không phát lộ v2, giữ đầu mối; chỉ đổi chủ khi bên có quyền xác nhận phạm vi.
- **AC3:** Given chỉ có đề xuất phí nháp thứ hai, When đối soát, Then phí đã ghi vẫn 450.000, không thêm phí hoặc khoản giảm; dùng ID, phiên bản, căn cứ nguồn, không xem ảnh.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao sáu tuyến không nên cộng thành điểm tổng để quyết định “đã đúng”?
2. ACK-IM2-A/1 có chứng minh dịch vụ bắt đầu hoặc an toàn chuyên môn không?
3. Thu hồi quyền sau một lần xác nhận hợp lệ có xóa giá trị lịch sử không? Cần kiểm gì khi dùng tiếp?
4. Khi nào cùng mã lưu là gửi lặp, khi nào phải xử lý mâu thuẫn?
5. Vì sao tiền đang giữ bằng nghĩa vụ vẫn có thể còn phải thu và phải hoàn?
6. Vì sao AuditEvent, xác nhận nghiệp vụ và chứng từ hoàn không thay thế nhau?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mỗi tuyến chứng minh quan hệ/phạm vi khác nhau. Hồ sơ đúng không bù được WL sai phiên bản; giữ kết luận, bằng chứng và chủ xử lý từng tuyến, không dùng đa số để bỏ bất đồng.
2. Không. ACK chứng minh bộ tham chiếu hành chính trong phạm vi/mốc lưu; quyết định chuyên môn và sự kiện thực hiện cần đầu vào có thẩm quyền riêng, không sinh từ nút xác nhận.
3. Không xóa lần trước thực sự hợp lệ. Hành động sau phải kiểm quyền hiện tại, bộ tham chiếu/phiên bản và phạm vi ACK; việc mở cần bàn giao, không tiếp tục bằng quyền hết hiệu lực.
4. Cùng nguồn, mã và nội dung có thể tìm về kết quả cũ; giữ mã nhưng khác nội dung là xung đột. Kiểm bằng chứng cam kết và quyền trả kết quả, không suy thành công từ việc đã gửi.
5. Các bên có thể bù số học nhưng không bù quyền/nghĩa vụ. Ca IM2 trước hoàn: 600.000 = 600.000 + 160.000 phải thu BH − 160.000 phải hoàn NB; chưa thể gọi tất toán.
6. AuditEvent truy sự kiện truy cập/an ninh; ACK ghi kết luận có căn cứ/phạm vi; chứng từ xác nhận giao dịch chứng minh tiền. Dấu vết bấm hoàn không chứng minh đã chi, tiền cũng không chứng minh liên kết đúng.

</details>

## Checklist trước khi xuất bản

- [ ] Tách hồ sơ, lịch, lượt, yêu cầu, dòng việc, ACK, kết quả và chứng từ.
- [ ] Mỗi ID có loại, nguồn cấp, phạm vi; không nối theo tên hoặc giá trị trần.
- [ ] Sáu tuyến có căn cứ/kết luận riêng và đầu mối khi thiếu, không dùng điểm tổng bỏ bất đồng.
- [ ] ACK ghim đúng bộ phiên bản đã đối chiếu, người có quyền và mốc lưu.
- [ ] Kiểm quyền khi xem, lưu và dùng tiếp; không lấy quyền lúc mở thay quyền lúc lưu.
- [ ] Định danh, lịch/lượt, yêu cầu, tài chính được sửa đúng vai trò, giữ quyết định và bản cũ.
- [ ] Gửi lặp cùng nội dung chỉ tác động một lần; cùng mã khác nội dung được xử lý xung đột.
- [ ] Thay phạm vi sau ACK tạo việc xem lại, không gán kết luận cũ cho phiên bản mới.
- [ ] Bất đồng/thu hồi quyền còn chủ và bằng chứng bàn giao, không thành việc vô chủ.
- [ ] Tiền IM2 tách theo bên: trước hoàn 600.000 = 600.000 + 160.000 − 160.000; sau hoàn 600.000 = 440.000 + 160.000.
- [ ] Ảnh chụp 08:20 không chứa điều chỉnh 08:25/chi 08:35; thiếu xác nhận chi thì chưa báo đã hoàn.
- [ ] Kiểm thử giả lập không cần nội dung ảnh; xác nhận hành chính không cho phép thực hiện chuyên môn.

## 14. Tóm tắt

Một xác nhận tốt không phải một ô màu xanh. Nó là kết luận có phạm vi về đúng bộ tham chiếu, dựa trên nguồn và phiên bản mà người có quyền thực sự đã đối chiếu. Khi thiếu hoặc mâu thuẫn, cần giữ việc có chủ và sửa đúng nguồn; khi đã khớp hành chính, vẫn phải giữ riêng thực hiện, phát hành kết quả, quyền truy cập và tài chính.

## Tài liệu tham khảo

Các nguồn dưới đây đã được mở đối chiếu. Chúng hỗ trợ phân biệt mô hình dữ liệu và công việc, **không** ban hành các ma trận quyền, thời hạn hoặc quy tắc chi trả giả lập của bài:

1. [HL7 FHIR R4: Patient](https://hl7.org/fhir/R4/patient.html) — tham khảo dữ liệu định danh và hành chính của hồ sơ; không dùng `active` hoặc sự tồn tại bản ghi như xác nhận đúng người trong ca.
2. [HL7 FHIR R4: Encounter](https://hl7.org/fhir/R4/encounter.html) — phân biệt lượt và thông tin lịch hẹn, lưu ý cách tổ chức lượt tùy bối cảnh cơ sở.
3. [HL7 FHIR R4: ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html) — ranh giới yêu cầu dịch vụ với công việc thực hiện và đầu ra liên quan.
4. [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html) — mô tả và theo dõi công việc; tham khảo chủ thể, liên kết và tiến trình, không thay cho thẩm quyền chuyên môn.
5. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html) — nhật ký phục vụ truy cập/an ninh; không thay lịch sử quyết định và chứng từ thu/hoàn của hệ thống nghiệp vụ.
