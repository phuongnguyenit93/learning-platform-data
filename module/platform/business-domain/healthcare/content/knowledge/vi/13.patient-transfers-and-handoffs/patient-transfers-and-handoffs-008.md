# Chuyển tiếp khi còn chỉ định chưa thực hiện và tiền đã tạm thu

> **Trọng tâm bài học:** Mỗi chỉ định còn mở phải có đầu mối theo dõi; mỗi khoản tạm thu phải truy được chứng từ và phần còn có thể sử dụng. **Nguyên tắc cốt lõi:** B nhận bàn giao không tự hoàn tất hay hủy chỉ định A, cũng không biến số dư tại A thành tiền tại B; từng thay đổi cần bằng chứng và thẩm quyền riêng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt phục vụ, chỉ định, kết quả, công việc bàn giao và chứng từ của từng cơ sở.
- Lập bảng trạng thái theo từng mục bàn giao, chỉ rõ đầu mối theo dõi khi B chỉ nhận thông điệp, nhận một phần hoặc từ chối.
- Tính và kiểm tra số tiền thực nhận, phân bổ, giữ trước, chờ hoàn và đã thực hoàn mà không cộng trùng một số dư.
- Viết điều kiện chấp nhận cho hủy có phê duyệt, kiểm tra lại phiên bản và xử lý giao dịch hoàn chưa rõ kết quả.
- Thiết kế dấu vết, quyền xem và khóa chống xử lý trùng để không tạo hai chỉ định hoặc hai lần chi cho cùng một nghĩa vụ.

## Vấn đề nghiệp vụ cần giải quyết

Một người bệnh đã có lượt phục vụ tại cơ sở A, còn chỉ định chưa thực hiện và đã nộp tiền tạm thu. Khi phát sinh chuyển tiếp sang cơ sở B, thao tác “chuyển” không thể đồng thời mang nghĩa: kết thúc lượt A, hoàn thành chỉ định A, B nhận trách nhiệm và tiền tại A tự trở thành tiền tại B. Đó là các sự kiện khác nhau, do những vai trò khác nhau xác nhận.

Bài học thuộc phạm vi phân tích vận hành cơ sở y tế: đặt lịch, tiếp nhận, lượt phục vụ, chỉ định, bàn giao, kết quả và đối soát viện phí. Kiến thức BA nền tảng không được nhắc lại thành lý thuyết chung; trọng tâm là các đối tượng, trạng thái, điều kiện và ngoại lệ đặc thù khi chuyển tiếp.

Toàn bộ mã định danh, dịch vụ, số tiền và tình huống dưới đây là **giả lập để học nghiệp vụ**. Không dùng bài học để quyết định người bệnh cần chuyển đi, dịch vụ nào nên thực hiện, nên hủy hay nên thay thế. Những quyết định chuyên môn thuộc người có thẩm quyền trong quy trình thực tế. Các quy tắc chứng từ, thu và hoàn tiền ở đây là giả định thiết kế của tình huống, không phải tư vấn tài chính, kế toán hoặc pháp lý.

Ba câu hỏi phải trả lời riêng:

1. **Công việc:** Chỉ định nào chưa thực hiện, đang do ai theo dõi và bên nào đã nhận công việc cụ thể?
2. **Hồ sơ:** Đối tượng nào được bàn giao, phiên bản nào, người nhận nào được phép xem?
3. **Tiền:** A đã nhận bao nhiêu, đã phân bổ cho khoản phải thu nào, còn giữ bao nhiêu và đã thực hoàn bao nhiêu?

## Không gộp các đối tượng chỉ vì cùng một người bệnh

| Đối tượng | Ý nghĩa trong tình huống | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Định danh người bệnh trong phạm vi từng hệ thống; A và B có thể dùng mã khác nhau | Có cùng người bệnh không có nghĩa hai tài khoản tiền đã hợp nhất |
| Lịch hẹn | Kế hoạch về thời gian, địa điểm, đơn vị phục vụ | B đã tạo lịch không có nghĩa B đã tiếp nhận hoặc đã thực hiện chỉ định |
| Lượt phục vụ | Lần tương tác phục vụ tại A hoặc B, gắn đơn vị quản lý và trạng thái riêng | Kết thúc lượt A không tự hoàn tất mọi công việc còn mở |
| Chỉ định/yêu cầu dịch vụ | Yêu cầu đã được lập, có người yêu cầu, đơn vị dự kiến thực hiện và trạng thái | Đã thu tiền không chứng minh dịch vụ đã được làm |
| Công việc điều phối | Nhiệm vụ gửi, xác nhận, theo dõi ngoại lệ hoặc xử lý hủy | Hoàn tất công việc gửi không có nghĩa chỉ định đã hoàn tất |
| Kết quả | Sản phẩm thực hiện dịch vụ, gắn với chỉ định và phiên bản tương ứng | Không sinh kết quả giả chỉ để đóng chỉ định khi chuyển tiếp |
| Hồ sơ bàn giao | Danh mục chỉ định, trách nhiệm, trạng thái, phiên bản và xác nhận giữa các bên | “Đã gửi” không đồng nghĩa “đã chấp nhận” |
| Tài khoản và chứng từ | Nơi theo dõi khoản phải thu, tạm thu, phân bổ, hoàn tiền của từng cơ sở | Phiếu tạm thu A không phải phiếu thu B |

FHIR R4 phân biệt `Appointment` với `Encounter`: lịch hẹn là phần lập kế hoạch, còn lượt phản ánh tương tác phục vụ. Việc xác định ranh giới lượt phụ thuộc quy trình tổ chức; không mặc định mọi chuyển tiếp đều chỉ đổi vị trí trong cùng một lượt. Xem [HL7 FHIR R4 – Encounter, Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html).

Trong mô hình của bài, A và B là hai cơ sở có tài khoản quản lý riêng. `A:NB-041` và `B:NB-207` được đối chiếu là cùng người bệnh theo quy trình định danh đã được phê duyệt. Liên kết này không xóa mã gốc, không cấp quyền truy cập toàn bộ dữ liệu của nhau và không tạo quan hệ chuyển tiền.

## Tách trạng thái lượt, chỉ định, bàn giao và tiền

Không dùng một cột “đã chuyển” cho cả bốn loại trạng thái.

| Trục trạng thái | Một số nhãn nghiệp vụ giả lập | Bằng chứng để chuyển bước |
|---|---|---|
| Lượt A | Đang phục vụ → kết thúc lượt theo quy trình | Người có quyền xác nhận kết thúc và danh sách việc tồn được ghi nhận |
| Chỉ định A | Chờ thực hiện; đang thực hiện; đã hoàn tất; đã hủy theo phê duyệt | Sự kiện thực hiện hoặc quyết định hợp lệ, không phải biên nhận tiền |
| Bàn giao từng mục | Đang chuẩn bị → đã gửi → chờ phản hồi → chấp nhận/từ chối/cần bổ sung | Phản hồi của đúng bên nhận, đúng mục và đúng phiên bản |
| Theo dõi điều phối | A đang giữ trách nhiệm → chờ xác nhận → B nhận phạm vi đã xác nhận | Danh tính người nhận, phạm vi nhận, thời điểm có hiệu lực và đầu mối dự phòng |
| Tài chính A | Đã tạm thu; đã phân bổ; đang giữ; chờ hoàn; đã hoàn | Chứng từ phát sinh và đối soát theo từng tài khoản |
| Tài chính B | Chưa thu; đã thu riêng; chờ đối soát nếu có cơ chế hợp lệ | Chứng từ của B hoặc xác nhận thanh toán được quy trình chấp nhận |

Những nhãn trên là **nhãn vận hành của ví dụ**, không phải toàn bộ mã trạng thái FHIR. Đặc biệt:

- “Chờ hủy” là trạng thái của yêu cầu xử lý hủy, không tự là trạng thái chính thức mới của chỉ định.
- Khóa thao tác nhận việc trên hàng đợi điều phối không tự thay đổi hiệu lực chuyên môn của chỉ định. Ai được thay đổi hiệu lực và theo điều kiện nào phải được xác định riêng.
- Nếu tích hợp FHIR R4, `completed` biểu thị đã thực hiện đầy đủ; `revoked` biểu thị đã chấm dứt trước khi hoàn tất; `on-hold` là tạm rút hiệu lực và dự kiến tiếp tục. Không gán `completed` cho chỉ định chưa thực hiện chỉ vì đã chuyển hồ sơ. Xem [HL7 FHIR R4 – RequestStatus](https://hl7.org/fhir/R4/valueset-request-status.html).
- Không đổi một chỉ định có thật thành `entered-in-error` chỉ để làm biến mất số tiền hoặc công việc còn tồn.

FHIR phân biệt yêu cầu dịch vụ với công việc theo dõi thực hiện: `ServiceRequest` ghi nhận yêu cầu; `Task` có thể theo dõi công việc hoàn thành yêu cầu hoặc một bước hành chính. Cách phân biệt này giúp thiết kế riêng “gửi bàn giao”, “xin phê duyệt hủy” và “thực hiện dịch vụ”. Xem [HL7 FHIR R4 – ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html) và [Task](https://hl7.org/fhir/R4/task.html).

## Mô hình quan hệ để không làm rơi việc tồn

```mermaid
flowchart LR
    P["Người bệnh giả lập"] --> EA["Lượt A"]
    P --> EB["Lượt B"]
    EA --> O1["Chỉ định A đã thực hiện"]
    EA --> O2["Chỉ định A chưa thực hiện"]
    O2 --> H["Mục bàn giao có phiên bản"]
    H --> T["Công việc theo dõi trách nhiệm"]
    H --> D["Phản hồi của B"]
    D --> OB["Chỉ định tại B nếu được lập hợp lệ"]
    OB --> EB
    EA --> AA["Tài khoản A"]
    AA --> RA["Phiếu tạm thu A"]
    RA --> AL["Phân bổ hoặc giữ tiền"]
    AL --> RF["Phiếu hoàn A nếu được duyệt"]
    EB --> AB["Tài khoản B"]
    AB --> RB["Chứng từ thu B riêng"]
```

Sơ đồ thể hiện quan hệ nghiệp vụ, không hàm ý chỉ định A tự trở thành chỉ định B. B có thể tiếp nhận thực hiện yêu cầu liên cơ sở theo thỏa thuận và quy trình đã có, hoặc lập yêu cầu riêng hợp lệ. BA phải ghi rõ mô hình được chọn, khóa định danh và đường liên kết gốc. **Không tự sao chép chỉ định thành một yêu cầu đang có hiệu lực ở B trong khi A vẫn có thể thực hiện cùng nghĩa vụ.**

Một mục bàn giao nên có tối thiểu:

| Nhóm | Trường cần phân tích |
|---|---|
| Định danh | Mã hồ sơ bàn giao; số phiên bản; cơ sở gửi/nhận; mã người bệnh theo từng cơ sở; mã lượt A và lượt B nếu đã có |
| Chỉ định | Mã chỉ định gốc; mã dịch vụ và phiên bản danh mục; trạng thái thực hiện tại thời điểm chụp; nguồn xác nhận trạng thái |
| Phạm vi | B được đề nghị nhận việc gì; việc nào A vẫn theo dõi; mục nào chỉ gửi để tham khảo |
| Trách nhiệm | Người gửi; người theo dõi hiện tại; người được đề nghị nhận; người đã xác nhận; hạn phản hồi và đầu mối khi quá hạn |
| Hủy | Yêu cầu hủy; lý do; người có thẩm quyền; quyết định; thời điểm; phiên bản chỉ định được quyết định |
| Tài chính tóm tắt | Cơ sở giữ tiền; mã tài khoản; tiền tạm thu; phần đã phân bổ; phần còn giữ; hoàn đang chờ hay đã chi; mã chứng từ được phép chia sẻ |
| Chia sẻ | Mục đích; phạm vi dữ liệu; căn cứ/quyền chia sẻ đã được xác nhận; người nhận; lịch sử truy cập |
| Xác nhận | Đã nhận thông điệp hay chấp nhận công việc; mục/phiên bản được xác nhận; thời điểm hiệu lực |

Tiền tóm tắt trong hồ sơ bàn giao là **thông tin đối chiếu**, không phải một lệnh ghi có. B không được cộng một số dư chỉ từ nội dung hồ sơ do A gửi.

## Quyền hạn và trách nhiệm không chuyển bằng suy luận

Trong ví dụ, các vai trò được tách như sau:

| Vai trò | Được làm | Không được làm chỉ nhờ vai trò đó |
|---|---|---|
| Điều phối A | Lập danh sách việc tồn, gửi bàn giao, theo dõi phản hồi và nhắc người phụ trách | Quyết định chuyên môn, tự hủy chỉ định, tự xác nhận B đã nhận trách nhiệm |
| Đơn vị thực hiện A | Xác nhận tình trạng thực hiện từ nguồn nghiệp vụ, báo xung đột nhận việc | Xóa lịch sử đã làm để làm căn cứ hoàn toàn bộ tiền |
| Người có thẩm quyền đối với chỉ định | Ghi nhận quyết định tiếp tục, tạm dừng hoặc hủy theo phân quyền thực tế | Tự coi quyết định là bằng chứng tiền đã được chi hoàn |
| Đầu mối B | Xác nhận tiếp nhận phạm vi cụ thể, từ chối hoặc yêu cầu bổ sung | Thay đổi chứng từ A hoặc coi tạm thu A là khoản B đã thu |
| Thu ngân A | Lập chứng từ thu/hoàn theo hồ sơ đã được duyệt và thực trạng giao dịch | Tự phê duyệt hủy chỉ định hoặc ghi “đã hoàn” khi mới tạo đề nghị |
| Người duyệt/đối soát tài chính A | Kiểm tra số dư khả dụng, chứng từ, người nhận tiền và phê duyệt theo quy trình | Quyết định thay người có thẩm quyền về chỉ định |
| Nhân sự tài chính B | Quản lý thu và phân bổ tại B; đối chiếu thông tin được chia sẻ | Ghi lại nguyên phiếu A như một khoản tiền vào B |

“A giữ trách nhiệm” trong bài có nghĩa **A giữ đầu mối theo dõi công việc tồn trong hệ thống điều phối giả lập** đến khi có sự chuyển giao rõ ràng. Đây không phải kết luận về trách nhiệm pháp lý hay hướng dẫn phân công chăm sóc thực tế. Nếu B chỉ xác nhận đã nhận tệp, A vẫn phải theo dõi việc chấp nhận công việc. Nếu B nhận một trong ba mục, hai mục còn lại không tự được bàn giao.

Quyền xem cũng tách theo nhiệm vụ. Người nhận xử lý chỉ định không mặc nhiên cần xem mọi giao dịch tài chính; nhân viên hoàn tiền không mặc nhiên cần toàn bộ nội dung kết quả. Nhật ký phải ghi người truy cập, đối tượng, mục đích, thời điểm và kết quả thao tác. FHIR `AuditEvent` là một tham chiếu cho thông tin nhật ký bảo mật; nhật ký không thay thế chứng từ thu/hoàn hoặc phê duyệt nghiệp vụ. Xem [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## Phân biệt tạm thu, giữ tiền và phân bổ cho khoản phải thu

Từ “đã đóng tiền” quá mơ hồ cho phân tích. Cần tách:

- **Tạm thu đã thực nhận:** Khoản A đã nhận, có chứng từ hợp lệ trong tình huống.
- **Phân bổ đã ghi nhận:** Phần tiền đã dùng để thanh toán một khoản phải thu xác định.
- **Giữ trước cho chỉ định chưa thực hiện:** Phần nội bộ dành cho một công việc dự kiến, chưa đồng nghĩa dịch vụ đã làm hoặc khoản thu đã được hưởng.
- **Chưa dành cho mục nào:** Phần tiền đang giữ nhưng chưa được phân bổ/giữ trước cho một dịch vụ.
- **Hoàn chờ xử lý:** Đề nghị hoặc lệnh đã được duyệt nhưng tiền chưa được xác nhận chi thành công.
- **Hoàn đã thực chi:** Khoản đã có bằng chứng chi, người nhận phù hợp và được đối soát.

Đây là mô hình sổ theo dõi phục vụ phân tích, không phải hệ thống tài khoản kế toán bắt buộc. Trong ví dụ không có thuế, phí hủy, giảm giá, bảo hiểm hoặc bên chi trả thứ ba. Không suy rộng giả định đó ra cơ sở thật.

Tại một thời điểm, đối với nguồn tạm thu đã nhận của A:

```text
Tổng tạm thu A đã nhận
  = Phân bổ thanh toán còn hiệu lực
  + Số dư A còn đang giữ
  + Tổng hoàn A đã thực chi

Số dư A còn đang giữ
  = Phần giữ trước cho việc chưa thực hiện
  + Phần chưa dành cho mục nào
```

“Chờ hoàn” là nhãn kiểm soát **nằm trong số dư còn giữ**, không cộng thêm vào vế phải thành một khoản độc lập. Phần chờ hoàn phải bị chặn sử dụng lần nữa. Nếu giao dịch chi đang có kết quả chưa rõ, đưa vào hàng đợi đối soát và duy trì ràng buộc chống chi trùng.

FHIR R4 `Account` cung cấp đầu mối để liên hệ các khoản phát sinh và bên chịu trách nhiệm, nhưng không tự định nghĩa đầy đủ sổ tạm thu hay thuật toán số dư. Các phép phân bổ/hoàn giả lập trong bài cần mô hình nội bộ và chính sách riêng được phê duyệt. Xem [HL7 FHIR R4 – Account](https://hl7.org/fhir/R4/account.html).

### Nguyên tắc chứng từ

1. Mỗi giao dịch có mã, loại, cơ sở sở hữu, tài khoản, người nộp/nhận tiền, số tiền, đơn vị tiền tệ và trạng thái.
2. Hoàn tiền tham chiếu nguồn đã thu; một phiếu thu có thể được hoàn từng phần nhưng tổng chi hoàn không vượt phần còn đủ điều kiện hoàn.
3. Hủy phân bổ hoặc giải phóng khoản giữ trước cần lưu sự kiện điều chỉnh và lý do; không sửa ngược lịch sử thành “chưa từng thu”.
4. Phê duyệt hoàn không phải thực chi hoàn. Thông báo thành công từ một màn hình cũng cần đối chiếu với nguồn giao dịch đáng tin cậy theo quy trình.
5. Gửi lại cùng yêu cầu hoàn dùng cùng khóa chống xử lý trùng. Khóa không chỉ dựa vào số tiền vì hai giao dịch hợp lệ có thể bằng nhau.
6. Các bút toán/chứng từ liên cơ sở, nếu được quy trình cho phép, phải liên kết bằng mã đối soát chung; không tạo tiền mới ở cả hai nơi.

## Luồng chuyển tiếp đề xuất cho tình huống giả lập

### Bước 1. Ghi nhận đề nghị chuyển tiếp, không đóng hàng loạt

Điều phối A xác định đúng người bệnh, đúng lượt, cơ sở B dự kiến nhận và căn cứ nghiệp vụ đã được phê duyệt. Hệ thống tạo mã bàn giao và danh sách chỉ định liên quan. Không thực hiện hành vi “đóng mọi chỉ định còn mở”.

### Bước 2. Chụp trạng thái và xác minh việc tồn

Đối chiếu từng chỉ định với đơn vị thực hiện. Ghi nhận phiên bản và thời điểm kiểm tra, phân biệt chưa nhận việc, đã nhận việc nhưng chưa bắt đầu, đang thực hiện, đã thực hiện nhưng chưa có kết quả, đã hoàn tất.

Nếu phát hiện đang thực hiện hoặc đã có phần việc phát sinh, tách khỏi nhánh “chưa thực hiện hoàn toàn” của bài. Đưa cho đầu mối có thẩm quyền xác minh; không dùng số tiền giữ trước để suy ra chi phí cuối cùng và không tự quyết định hủy.

### Bước 3. Tạo gói bàn giao theo từng mục

Gói chỉ chứa dữ liệu cần thiết, định danh có phạm vi và người nhận được phép. Với mỗi mục, nêu A đề nghị B nhận công việc nào, trạng thái thực hiện được xác minh đến đâu, ai theo dõi khi chưa có phản hồi. Chỉ chia sẻ tóm tắt tài chính phù hợp; chứng từ chi tiết chỉ cấp theo quyền.

### Bước 4. Nhận phản hồi của B

Tách xác nhận vận chuyển thông điệp khỏi xác nhận nhận trách nhiệm. Phản hồi của B phải tham chiếu mã mục và phiên bản. Nếu B cần bổ sung hoặc từ chối, giữ công việc theo dõi ở A và tạo ngoại lệ có người xử lý. Không tự tạo lịch trùng hay chỉ định có hiệu lực trùng ở hai nơi.

### Bước 5. Xử lý số phận chỉ định tại A bằng quyết định riêng

Trong nhánh chính dưới đây, người có thẩm quyền đã phê duyệt hủy chỉ định chưa thực hiện tại A. Hệ thống kiểm tra lại phiên bản và tình trạng thực hiện trước khi áp dụng. Quyết định được gắn người duyệt, lý do và bằng chứng; sau đó mới cập nhật trạng thái tương ứng và hàng đợi thực hiện.

Nếu không có phê duyệt hợp lệ thì chưa áp dụng hủy. BA không viết quy tắc “chuyển sang B thì hủy mọi chỉ định A”. Nếu lựa chọn mô hình B thực hiện yêu cầu liên cơ sở gốc, phải thiết kế luồng đó riêng, thay vì đồng thời hủy và tiếp tục thực hiện cùng một yêu cầu.

### Bước 6. Giải phóng khoản giữ trước và xác định tiền đủ điều kiện hoàn

Tài chính A nhận sự kiện hủy hợp lệ nhưng vẫn kiểm tra khoản phải thu, phân bổ, chứng từ và giao dịch đang chờ. Phần chưa đủ căn cứ được đưa vào đối soát, không tự hoàn chỉ từ một mã trạng thái. Chỉ số dư đủ điều kiện và đã được duyệt mới đi vào quy trình chi.

### Bước 7. Thu/hoàn có chứng từ, theo dõi độc lập tại B

Nhánh chính dùng cách A hoàn phần còn lại cho đúng người nhận tiền; B quản lý lượt và thu riêng theo yêu cầu hợp lệ tại B. B không được dùng tóm tắt “A giữ 1.100.000 VND” làm bằng chứng đã nhận 1.100.000 VND.

Xử lý tài chính còn tồn phải có đầu mối theo dõi, nhưng không được biến bài toán thu/hoàn tiền thành một quy tắc tự động trì hoãn việc phục vụ hoặc quyết định chuyên môn. Các luồng được điều phối theo quy trình thực tế có thẩm quyền.

### Bước 8. Đóng công việc theo từng trục

Có thể đã bàn giao xong công việc trong khi hoàn tiền còn chờ đối soát. Màn hình phải hiển thị được cả hai trạng thái. Đóng nhiệm vụ bàn giao không đóng nhiệm vụ hoàn tiền; kết thúc lượt A không xóa hàng đợi việc tồn đã được phân công. Chỉ đóng toàn bộ hồ sơ điều phối khi các mục thuộc phạm vi hồ sơ đã có kết quả hoặc đã chuyển rõ sang đầu mối xử lý ngoại lệ.

## Ví dụ hoàn chỉnh: A hoàn phần dư, B thu riêng

### Dữ kiện ban đầu

Tất cả đơn vị tiền là VND, giá và mã dịch vụ đều giả lập:

| Đối tượng tại A | Dữ kiện |
|---|---|
| Người bệnh | `A:NB-041`, đã đối chiếu với `B:NB-207` |
| Lượt | `A:LUOT-101` |
| Chỉ định `A:CD-01` | Dịch vụ `DV-01`, đã hoàn tất; khoản phải thu đã xác nhận 400.000 |
| Chỉ định `A:CD-02` | Dịch vụ `DV-02`, xác minh chưa thực hiện; đang giữ trước 700.000 |
| Phiếu tạm thu | `A:TT-101`, thực nhận từ người nộp giả lập `NN-01`: 1.500.000 |
| Phân bổ | `A:PB-01`: 400.000 thanh toán cho `A:CD-01` |
| Phần chưa dành cho mục nào | 400.000 |
| Bàn giao | `BG-008`, mục `M-02` tham chiếu `A:CD-02` |

Kiểm tra đầu kỳ:

```text
1.500.000 = 400.000 phân bổ + 700.000 giữ trước + 400.000 chưa dành cho mục nào
Số dư còn giữ tại A = 1.100.000
```

Số 700.000 chỉ là khoản giữ trước giả lập tại A; không phải cam kết giá của B.

### Diễn biến có bằng chứng

| Mốc | Sự kiện | Công việc/trách nhiệm | Tác động tiền |
|---|---|---|---|
| T0 | A lập `BG-008 v1` | A theo dõi mục `M-02` | Chưa thay đổi |
| T1 | B xác nhận đã nhận thông điệp | Chưa coi là chấp nhận công việc | Chưa thay đổi |
| T2 | B xác nhận nhận phạm vi điều phối của `M-02 v1` | Ghi rõ người nhận và phạm vi; không nhận quyền sửa chỉ định A | Chưa chuyển tiền |
| T3 | Người có thẩm quyền tại A duyệt hủy `A:CD-02`; kiểm tra lại chưa thực hiện | Chỉ định A đóng theo nhánh hủy, lịch sử giữ nguyên | Giải phóng khoản giữ trước 700.000 sau kiểm tra tài chính |
| T4 | A duyệt đề nghị hoàn `A:DNH-01` số tiền 1.100.000 | Tài chính A theo dõi chi hoàn | Vẫn là tiền A còn giữ; toàn bộ số này bị chặn sử dụng lại |
| T5 | A xác nhận chi thành công `A:HT-01` cho đúng người nhận theo quy trình | Đối soát chứng từ hoàn với `A:TT-101` | Đã thực hoàn 1.100.000; số dư A còn giữ bằng 0 |
| T6 | Tại B có lượt `B:LUOT-208` và chỉ định mới hợp lệ `B:CD-208` | Liên kết nguồn `BG-008/M-02`; không gọi đó là kết quả của A | Khoản cần thu tại B là 800.000 theo dữ kiện riêng |
| T7 | B thực nhận 800.000, phiếu `B:TT-208` | Tài chính B quản lý khoản này | Chỉ tăng số dư của B; không tái sử dụng `A:TT-101` |

Việc hình thành chỉ định mới tại B ở T6 là **dữ kiện đã được người có thẩm quyền xử lý**, không phải chỉ dẫn tự động lập lại dịch vụ. Chỉ định mới mang mã riêng, quan hệ nguồn riêng và được kiểm soát để không phát sinh hai nơi cùng thực hiện một nghĩa vụ chưa rõ trách nhiệm.

### Đối chiếu số tiền

Ngay sau T3, trước hoàn:

```text
Tại A:
Đã nhận              1.500.000
Đã phân bổ             400.000
Giữ trước cho CD-02           0
Chưa dành cho mục nào 1.100.000
Đã thực hoàn                 0

1.500.000 = 400.000 + 1.100.000 + 0
```

Tại T4, 1.100.000 nằm trong phần chờ hoàn và bị giữ để không chi/phân bổ lần nữa. Không cộng thêm 1.100.000 “chờ hoàn” vào số dư đang giữ.

Sau T7:

| Khoản | A | B |
|---|---:|---:|
| Tổng đã thực nhận | 1.500.000 | 800.000 |
| Đã thực hoàn | 1.100.000 | 0 |
| Tiền thực nhận trừ tiền thực hoàn | 400.000 | 800.000 |
| Phân bổ thanh toán còn hiệu lực | 400.000 | 0 trong dữ kiện hiện tại |
| Số dư còn giữ chưa phân bổ | 0 | 800.000 |

Bảng không nói B đã có doanh thu 800.000 hay dịch vụ tại B đã hoàn tất. B mới nhận khoản tạm thu riêng trong dữ kiện của bài.

Dòng tiền ròng của người nộp, xét đúng ca này, là:

```text
1.500.000 nộp A - 1.100.000 A hoàn + 800.000 nộp B = 1.200.000
400.000 còn tại A + 800.000 còn tại B = 1.200.000
```

Khoản 700.000 giữ trước cho `A:CD-02` đã được giải phóng trong A rồi nằm trong tiền hoàn. Không ghi thêm 700.000 thành tiền của B. Không lấy tổng tạm thu ban đầu 1.500.000 cộng tiếp số dư cũ 1.100.000 như hai nguồn tiền độc lập.

### Điều kiện chấp nhận thiết kế

- Tra cứu `A:CD-02` thấy chưa từng được đánh dấu đã thực hiện; có quyết định hủy, phiên bản và người phê duyệt.
- Tra cứu `BG-008/M-02` phân biệt được “nhận thông điệp” và “nhận công việc”; biết rõ ai theo dõi ở từng mốc.
- Tra cứu `A:TT-101` truy đến `A:PB-01`, đề nghị hoàn và `A:HT-01`; tổng hoàn không vượt phần đủ điều kiện.
- Tại T4, hệ thống chặn một đề nghị khác dùng lại cùng 1.100.000 đang chờ chi.
- Sau T5, không còn khoản giữ trước 700.000 hoặc số dư 1.100.000 có thể sử dụng tại A.
- `B:TT-208` chỉ thể hiện khoản B đã thực nhận; không có phiếu thu B phát sinh từ việc sao chép phiếu A.
- Việc tồn tài chính, nếu có, xuất hiện trên danh sách đối soát riêng với đầu mối và thời hạn xử lý.

### Vì sao chọn thiết kế này?

| Điểm thiết kế | Lý do và kết quả có thể kiểm chứng |
|---|---|
| Tách tiếp nhận thông điệp khỏi chấp nhận từng mục | B đã tải tệp chưa chứng minh có người nhận việc. Phản hồi phải khớp `BG-008/M-02 v1`, phạm vi và người nhận; trước đó A vẫn có nhiệm vụ theo dõi. |
| Tách phê duyệt hủy khỏi phê duyệt và thực chi hoàn | Người duyệt hủy không thay thế người đối soát tiền. Chỉ định A có thể đã hủy hợp lệ trong khi đề nghị hoàn vẫn chờ chi; hai trạng thái không ghi đè nhau. |
| Giữ nguyên chứng từ nguồn, khóa tiền chờ hoàn | `A:TT-101` vẫn là 1.500.000; điều chỉnh, phân bổ và hoàn liên kết về nó. Nhờ vậy tái dựng được số tiền và chặn dùng lại 1.100.000 trong lúc chờ chi. |
| B thu riêng và giữ liên kết nguồn thay vì sao chép | `B:CD-208` có căn cứ hợp lệ riêng; `B:TT-208` chỉ ghi 800.000 B thực nhận. Liên kết nguồn phục vụ truy vết, không nhân đôi hiệu lực chỉ định hoặc tiền. |

### Nhánh ngoại lệ và tiêu chí kiểm thử đầu-cuối

Xét một **nhánh thay thế tại T4**, chưa xảy ra T5: sau khi gửi chi cho `A:DNH-01`, A mất phản hồi. Đặt giao dịch ở trạng thái nghiệp vụ “chờ xác minh”, giữ khóa toàn bộ 1.100.000 và giao tài chính A đối soát mã giao dịch gốc với nguồn chi đáng tin cậy. B chỉ thấy tóm tắt được phép xem kèm thời điểm cập nhật, không được ghi có khoản tiền này. Khi xác nhận thành công mới ghi thực hoàn và đưa số dư A còn giữ về 0; khi xác nhận thất bại, ghi thất bại, giữ tiền cho hồ sơ hoàn và xử lý tiếp theo quy trình được duyệt, không tự mở khả dụng hay phát lệnh chi mới khi kết quả còn mơ hồ.

| Mã | Given – dữ kiện | When – sự kiện | Then – đầu ra bắt buộc |
|---|---|---|---|
| AC-01 | `M-02 v1` đang chờ B nhận công việc | B chỉ báo đã nhận thông điệp | Lưu bằng chứng vận chuyển; không tự chuyển đầu mối theo dõi sang B và không đổi trạng thái chỉ định/tiền. |
| AC-02 | Quyết định hủy đúng `A:CD-02`, đúng phiên bản; xác minh vẫn chưa thực hiện | Người có quyền áp dụng quyết định | Ghi lịch sử hủy và người duyệt; tài chính kiểm tra riêng trước khi giải phóng 700.000; không ghi “đã hoàn”. |
| AC-03 | `A:DNH-01` đã khóa 1.100.000 và đang chờ xác minh chi | Có lần gửi lại cùng yêu cầu | Dùng khóa gồm cơ sở, chứng từ nguồn và mã đề nghị hoàn để tra giao dịch gốc; không tạo lần chi thứ hai, không cộng tiền cho B. |
| AC-04 | Nguồn chi xác nhận `A:HT-01` thành công cho đúng người nhận | A cập nhật và nhận lại cùng thông báo thành công | Chỉ ghi một lần thực hoàn 1.100.000; số dư còn giữ tại A bằng 0; phiếu nguồn 1.500.000 và phân bổ 400.000 vẫn còn nguyên. |
| AC-05 | Chưa có cơ chế chuyển số dư; chỉ có tóm tắt tài chính A | B thực nhận khoản thu riêng 800.000 ở T7 | Chỉ `B:TT-208` tăng số dư B thêm 800.000; 1.100.000 không trở thành khoản B đã nhận, và thu tiền không tự ghi hoàn tất dịch vụ B. |

Đây là bộ tiêu chí cho mô hình vận hành giả lập, không phải quy tắc bắt buộc mọi cơ sở phải hoàn trước rồi mới tiếp tục phục vụ.

## Nếu nghiệp vụ có cơ chế chuyển số dư giữa cơ sở

Nhánh này **không áp dụng vào số liệu của ca chính**. Không mặc định hai cơ sở cùng thương hiệu thì dùng chung tiền. Trước khi mô hình hóa chuyển số dư, cần xác nhận cơ chế thực tế đã được tổ chức phê duyệt, phạm vi pháp nhân/tài khoản và quyền của các bên.

Một mô hình vận hành cần làm rõ:

1. Khoản nào có thể chuyển, khoản nào đang giữ cho công việc, đang chờ hoàn hoặc đang tranh chấp nên không thể dùng lại.
2. Người nộp, bên được hoàn/bên thụ hưởng, số tiền, tiền tệ và căn cứ đồng ý/ủy quyền nào được quy trình yêu cầu.
3. Mã chuyển và mã đối soát duy nhất; chứng từ tại A, xác nhận tại B, trạng thái đang chuyển và cách xử lý thất bại.
4. Khi A dành số tiền cho chuyển, tiền đó phải ra khỏi phần A có thể hoàn hoặc phân bổ tiếp. B chưa nhận xác nhận hợp lệ thì chưa cho sử dụng.
5. Khi B ghi có khả dụng, hệ thống phải chứng minh phần tương ứng không còn khả dụng tại A. “Đang chuyển” không được đếm thành một số dư khả dụng thứ ba.
6. Khi kết quả chưa rõ, giữ ngoại lệ đối soát. Không vừa hoàn người nộp vừa tiếp tục chuyển cho B để giải quyết một lỗi mạng.

Không gọi mọi giao dịch như vậy là `PaymentReconciliation`. Tài nguyên FHIR R4 này chủ yếu mô tả chi tiết đối soát khoản thanh toán gộp của bên chi trả với các khoản liên quan, không phải một chuẩn đầy đủ cho sổ ví tạm thu người bệnh liên cơ sở. Xem [HL7 FHIR R4 – PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html).

## Ngoại lệ phải có người theo dõi và dấu vết

| Ngoại lệ | Nguy cơ nếu xử lý đơn giản | Cách mô hình hóa vận hành |
|---|---|---|
| B chưa phản hồi hoặc từ chối | A tưởng đã chuyển, B chưa nhận việc | Giữ đầu mối theo dõi tại A; hạn phản hồi; lý do; người xử lý tiếp; không tự xác nhận thay B |
| B chỉ nhận một số mục | Những mục còn lại biến mất khi đóng toàn bộ | Trạng thái theo từng mục; tổng hợp hồ sơ thể hiện “nhận một phần” |
| Một đơn vị bắt đầu thực hiện khi đang xin hủy | Vừa thực hiện vừa hoàn toàn bộ | Kiểm tra phiên bản và trạng thái ngay trước áp dụng; chặn thay đổi xung đột; chuyển xác minh có thẩm quyền |
| Có kết quả muộn từ A | B có thể hiểu nhầm là kết quả của chỉ định mới | Gắn chỉ định nguồn, cơ sở, thời điểm, phiên bản; gửi cập nhật có kiểm soát; không đổi nguồn thành B |
| Phê duyệt hủy chưa có hoặc hết hiệu lực đối với phiên bản hiện tại | Hủy sai đối tượng hoặc sai dữ kiện | Chỉ áp dụng quyết định đúng chỉ định/phiên bản; yêu cầu xác nhận lại khi dữ kiện thay đổi |
| Gửi lại yêu cầu hoàn do mất phản hồi | Chi hai lần | Tra mã giao dịch gốc và nguồn đối soát; xử lý lặp trả về cùng kết quả thay vì tạo lần chi mới |
| Hoàn được duyệt nhưng chi thất bại | Màn hình báo đã hoàn dù người nhận chưa nhận tiền | Tách trạng thái duyệt, gửi chi, chờ xác minh, thành công/thất bại; giữ người phụ trách |
| Người yêu cầu nhận hoàn khác người nộp | Hoàn sai người | Đối chiếu tư cách nhận tiền theo quy trình; chưa đủ bằng chứng thì giữ chờ xác minh, không tự suy diễn từ quan hệ với người bệnh |
| A và B dùng cùng chuỗi mã phiếu | Hợp nhất nhầm chứng từ | Khóa gồm cơ sở/hệ thống cấp mã và mã phiếu; không dùng chuỗi mã đơn lẻ |
| Có bảo hiểm/bên chi trả thứ ba | Tạm thu bị hiểu là toàn bộ nghĩa vụ của người bệnh | Tách số dự kiến, số đã được xác nhận và số đã thực nhận theo từng bên; không áp phép tính của ca chỉ có một người nộp |
| Thu hồi quyền chia sẻ hoặc gửi sai người | Tiếp tục lộ dữ liệu hoặc mất khả năng truy vết | Dừng quyền truy cập tiếp theo theo quy trình; ghi sự cố và bản đã chia sẻ; không hứa xóa được mọi bản đã tải |

Nếu xuất hiện dịch vụ làm một phần, phụ phí hoặc tranh chấp giá, không dùng ngay công thức “chưa có kết quả thì hoàn toàn bộ”. Tình trạng chưa có kết quả không chứng minh chưa có hoạt động hoặc chưa có khoản phải thu. Bài này chỉ tính số dư khi dữ kiện và phê duyệt liên quan đã được xác minh.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Một nút chuyển tiếp cập nhật mọi trạng thái: gửi gói sang B xong thì kết thúc lượt, hoàn tất chỉ định, ghi đã hoàn tiền | Gộp các vòng đời có bằng chứng khác nhau; chỉ định chưa làm bị coi là đã làm, việc tồn biến mất | Một thao tác chỉ khởi tạo các nhiệm vụ riêng. Hiển thị “đã gửi, chờ B nhận công việc, chờ hủy, chờ hoàn”; mỗi nhiệm vụ có điều kiện hoàn tất riêng. |
| B hiển thị “người bệnh còn 1.100.000” không nói tiền ở A hay B | Bản chụp tham khảo bị hiểu thành tiền khả dụng tại B, dẫn đến ghi có hoặc phân bổ không có căn cứ | Hiện cơ sở giữ tiền, tài khoản, phần khả dụng, phần chờ hoàn/chờ chuyển và thời điểm cập nhật. Tách số tham khảo khỏi số B được quyền sử dụng. |
| Xóa phân bổ hoặc sửa phiếu tạm thu từ 1.500.000 thành 400.000 khi hủy chỉ định | Lịch sử tiền đã nhận bị thay đổi, không còn đối chiếu được nguồn chi hoàn | Giữ nguyên phiếu gốc; ghi sự kiện giải phóng giữ trước và chứng từ hoàn 1.100.000. Truy vết được phân bổ 400.000 còn hiệu lực. |
| B nhận công việc thì mặc định nhận giá 700.000 và khoản tiền tương ứng | Nhầm phạm vi bàn giao với danh mục/giá và cơ chế chi trả; sai số thu tại B | Quản lý các đối tượng/thỏa thuận riêng. Ca chính có khoản thu B 800.000 và chứng từ B riêng; 700.000 chỉ là giữ trước tại A. |
| Tiền còn giữ trước nên kết luận chưa làm; không thấy kết quả nên kết luận không có chi phí | Nguồn tài chính không chứng minh trạng thái thực hiện; có thể bỏ sót phần việc đã phát sinh | Xác minh tại đơn vị và nguồn thực hiện trước khi xử lý tài chính. Tình trạng xung đột chuyển người có thẩm quyền, không tự hủy/hoàn toàn bộ. |
| Mất phản hồi chi hoàn thì lập đề nghị mới hoặc mở khóa tiền ngay | Chưa rõ kết quả bị coi là thất bại chắc chắn, gây chi trùng hoặc vừa hoàn vừa phân bổ | Giữ trạng thái chờ xác minh và khóa tiền; tra mã giao dịch gốc với khóa chống trùng. Chỉ cập nhật thành công/thất bại từ bằng chứng đối soát, giữ lịch sử từng lần xử lý. |

## Bài thực hành

Các bài 1–3 là **ca giả lập độc lập**, không nối tiếp hoặc cộng số liệu với ví dụ hoàn chỉnh. Bài 4 là nhánh ngoại lệ riêng tại T4 của ví dụ hoàn chỉnh, không giả định T5 đã xảy ra. Chỉ phân tích luồng hành chính và bằng chứng, không quyết định phục vụ chuyên môn.

### Bài 1 — Gắn trạng thái với đúng đối tượng

**Đầu vào:** `BG-P1 v2` có hai mục chưa thực hiện: `M1` và `M2`. B xác nhận nhận thông điệp của cả gói nhưng mới chấp nhận phạm vi công việc của `M1 v2`, có người nhận xác định. `M2 v2` đang yêu cầu bổ sung; điều phối A được giao theo dõi phần chưa được nhận. Chưa có quyết định hủy hay giao dịch thu/hoàn nào.

**Đầu ra:** Lập bảng bốn dòng: vận chuyển gói, công việc `M1`, công việc `M2`, chỉ định nguồn tại A. Mỗi dòng nêu trạng thái, đầu mối theo dõi và điều không được tự suy diễn. Chỉ ra bằng chứng cần bổ sung để cập nhật `M2` thành được nhận.

### Bài 2 — Kiểm tra số dư khi đã duyệt nhưng chưa chi

**Đầu vào:** Trong ca độc lập X, phiếu `X:TT-P2` đã nhận 2.000.000 VND; phân bổ còn hiệu lực 600.000, giữ trước 900.000 và chưa dành cho mục nào 500.000. Sau đó chỉ định tương ứng 900.000 đã được hủy có thẩm quyền, kiểm tra lại đúng phiên bản và xác minh chưa thực hiện. Tài chính đã kiểm tra đủ điều kiện, giải phóng giữ trước và duyệt hoàn toàn bộ 1.400.000 còn lại. Đề nghị đã khóa số tiền đó nhưng chưa gửi chi; không có khoản khác.

**Đầu ra:** Lập bảng trước giải phóng và sau duyệt hoàn, gồm thực nhận, phân bổ, giữ trước, còn giữ, phần chờ hoàn, đã thực hoàn và phần có thể sử dụng cho mục đích khác. Viết đẳng thức bảo toàn tiền sau duyệt, giải thích vì sao không cộng thêm phần chờ hoàn.

### Bài 3 — Chặn phê duyệt cũ khi có thực hiện đồng thời

**Đầu vào:** Ca độc lập P3 có quyết định hủy tham chiếu `A:CD-P3 v6`, lúc đó xác minh chưa thực hiện. Trước khi áp dụng, nguồn thực hiện cập nhật thành `v7` với trạng thái đang thực hiện. B mới báo nhận thông điệp bàn giao `v6`; chưa nhận phạm vi công việc. Chưa chi hoàn và chưa có chỉ định mới hợp lệ tại B. Điều phối A và người có thẩm quyền đối với chỉ định là các đầu mối đã được phân công.

**Đầu ra:** Viết ba tiêu chí Given–When–Then cho: áp dụng phê duyệt cũ, phản hồi của B trên bản cũ và yêu cầu sao chép chỉ định sang B. Kèm một bản ghi ngoại lệ tối thiểu có định danh/phiên bản, bằng chứng xung đột, người xử lý và điều kiện được xem xét tiếp; không tự kết luận phải hủy hay tiếp tục thực hiện.

### Bài 4 — Hoàn tiền chưa rõ kết quả và tóm tắt cũ tại B

**Đầu vào:** Dùng đúng ca trong mục **Ví dụ hoàn chỉnh**, không cộng thêm ca độc lập. Tại T4, đề nghị hoàn 1.100.000 đã được duyệt và khóa số tiền này. Sau khi gửi lệnh chi, hệ thống A mất kết nối nên chưa biết đã chi thành công hay chưa. Cùng lúc, nhân viên B thấy tóm tắt số dư A trước hoàn là 1.100.000 và muốn ghi có khoản này tại B. Chưa có cơ chế chuyển số dư liên cơ sở được phê duyệt.

**Đầu ra:** Lập bảng xử lý gồm:

1. Trạng thái đúng của đề nghị hoàn và khoản tiền còn bị khóa tại A.
2. Nguồn cần đối chiếu trước khi gửi lại lệnh chi; khóa nào giúp tránh chi trùng.
3. Lý do B chưa được ghi có 1.100.000; thông tin nào chỉ là bản chụp cũ.
4. Người theo dõi ngoại lệ, thông tin được phép chia sẻ với B và thông tin chỉ nội bộ A.
5. Cách cập nhật hồ sơ sau khi nguồn giao dịch xác nhận chi thành công hoặc thất bại.

Không đưa ra quyết định về việc phục vụ chuyên môn. Kết quả phải thể hiện rằng “chưa biết kết quả giao dịch” không phải “chắc chắn chưa chi” và cũng không phải “đã hoàn thành”.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng có thể gồm:

| Đối tượng | Trạng thái và đầu mối theo dõi | Không được suy diễn |
|---|---|---|
| Vận chuyển `BG-P1 v2` | B đã nhận thông điệp; A lưu bằng chứng gửi/nhận | Không coi toàn gói đã được nhận công việc. |
| Công việc `M1 v2` | B đã nhận đúng phạm vi, người nhận B theo dõi phần đã xác nhận | Không suy thành B được sửa chỉ định A hoặc nhận tiền A. |
| Công việc `M2 v2` | Cần bổ sung; điều phối A giữ nhiệm vụ bổ sung và theo dõi | Không đóng mục chỉ vì B đã tải gói. |
| Chỉ định nguồn tại A | Vẫn chưa thực hiện theo dữ kiện cuối đã biết; A theo dõi tình trạng nguồn | Không gán hoàn tất/hủy từ phản hồi vận chuyển; nếu chưa xác định người theo dõi cụ thể phải bổ sung phân công. |

Muốn cập nhật `M2` phải có phản hồi của B tham chiếu đúng mục và phiên bản được xem xét, ghi phạm vi, người nhận và thời điểm hiệu lực. Nếu bổ sung làm đổi phiên bản gói, không dùng xác nhận của bản cũ để nhận bản mới. Tách các dòng tránh mất việc tồn khi chỉ nhận một phần.

**Bài 2.** Đơn vị VND:

| Khoản | Trước giải phóng | Sau duyệt hoàn, chưa gửi chi |
|---|---:|---:|
| Đã thực nhận | 2.000.000 | 2.000.000 |
| Phân bổ còn hiệu lực | 600.000 | 600.000 |
| Giữ trước | 900.000 | 0 |
| Chưa dành cho mục nào | 500.000 | 1.400.000 |
| Tổng còn giữ chưa phân bổ | 1.400.000 | 1.400.000 |
| Trong đó chờ hoàn, đã khóa | 0 | 1.400.000 |
| Đã thực hoàn | 0 | 0 |
| Có thể dùng cho mục đích khác | 500.000 | 0 |

Đẳng thức sau duyệt là `2.000.000 = 600.000 + 1.400.000 + 0`. Phần chờ hoàn là nhãn kiểm soát bên trong 1.400.000 còn giữ, không phải khoản tiền mới. Duyệt hoàn chưa làm phát sinh chi thành công; mở khóa phần này sẽ cho sử dụng lại tiền đã dành hoàn. Giá trị khả dụng trước giải phóng chỉ áp dụng giả định ca này: 900.000 đang giữ trước, 500.000 chưa bị khóa khác.

**Bài 3.** Ba tiêu chí mẫu:

- **Given** quyết định hủy gắn `v6` nhưng nguồn hiện là `v7` đang thực hiện, **When** yêu cầu áp dụng hủy, **Then** chặn áp dụng tự động và ghi ngoại lệ chờ người có thẩm quyền xác minh; không giải phóng giữ trước hoặc suy ra số tiền hoàn. Phê duyệt không còn khớp dữ kiện hiện tại.
- **Given** B chỉ báo nhận thông điệp `v6`, **When** A xử lý phản hồi, **Then** lưu phản hồi theo bản cũ, giữ đầu mối điều phối A và gửi cập nhật đúng phạm vi quyền khi đã được xác minh; không tự đánh dấu B nhận `v7`. Bằng chứng cũ không bao phủ thay đổi mới.
- **Given** chưa có quyết định xử lý xung đột hoặc chỉ định mới hợp lệ, **When** có yêu cầu sao chép sang B, **Then** không tự tạo thêm yêu cầu đang có hiệu lực; chuyển ngoại lệ để xác định mô hình tiếp tục. Điều này chặn hai nơi thực hiện cùng nghĩa vụ do thao tác sao chép.

Bản ghi ngoại lệ gồm mã P3, chỉ định nguồn và phiên bản quyết định `v6`, phiên bản phát hiện `v7`, trạng thái/nguồn/thời điểm xác minh, phản hồi B gắn `v6`, điều phối A theo dõi và người có thẩm quyền xử lý. Lưu thời hạn theo quy trình, lịch sử và quyết định mới hoặc xác nhận đủ căn cứ trước khi cho phép chuyển bước; không ghi đè quyết định cũ.

**Bài 4.** Bảng xử lý mẫu:

| Vấn đề | Xử lý và lý do |
|---|---|
| Trạng thái A | “Chờ xác minh chi”; giữ khóa 1.100.000 cho `A:DNH-01`, chưa báo đã hoàn và không mở lại khả dụng. Mất phản hồi không chứng minh kết quả chi. |
| Đối soát/chống trùng | Tài chính A tra nguồn giao dịch chi đáng tin cậy bằng mã giao dịch gốc, tham chiếu `A:TT-101`/`A:DNH-01`. Khóa nghiệp vụ gồm cơ sở A, chứng từ nguồn, mã đề nghị; lần gửi lại giữ quan hệ với giao dịch gốc, không sinh đề nghị mới chỉ vì mất kết nối. |
| Yêu cầu ghi có B | Từ chối ghi có chỉ dựa trên tóm tắt. Số 1.100.000 là bản chụp tiền ở A trước hoàn, không phải chứng từ B đã nhận và không còn là phần A được tự do sử dụng. |
| Phụ trách/quyền xem | Tài chính A phụ trách đối soát, điều phối A theo dõi liên hệ bàn giao. B chỉ nhận trạng thái và tham chiếu cần thiết, được cấp quyền, có thời điểm cập nhật; chứng từ chi chi tiết và dữ liệu người nhận tiền chỉ cấp cho vai trò có nhu cầu, không gửi toàn bộ hồ sơ theo mặc định. |
| Kết quả thành công | Ghi một lần thực hoàn 1.100.000, tham chiếu `A:HT-01`, số dư A còn giữ bằng 0, phân bổ 400.000 giữ nguyên; cập nhật tóm tắt mà không làm phát sinh tiền B. |
| Kết quả thất bại được xác nhận | Lưu chứng cứ thất bại; số tiền 1.100.000 vẫn thuộc phần A giữ cho hồ sơ hoàn, chưa ghi thực hoàn. Xử lý lần tiếp theo theo quy trình, duy trì liên kết và kiểm soát chống trùng; chỉ xem xét giải phóng khóa khi có quyết định hủy/điều chỉnh hồ sơ phù hợp, không tự coi tiền thành khả dụng. |

Các nhánh là lựa chọn thay thế, không cộng cả chi thành công lẫn thất bại thành hai lần hoàn. Không lấy tình trạng đối soát làm căn cứ tự động quyết định phục vụ chuyên môn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lịch hẹn B đã có không chứng minh chỉ định A đã được thực hiện hoặc được hủy?
2. Khi B nhận công việc của một mục, quyền sửa chứng từ tài chính A có tự chuyển theo không? Vì sao?
3. Trong FHIR R4, khác biệt nào giữa `completed`, `revoked` và `entered-in-error` khiến không thể dùng thay nhau để đóng việc tồn?
4. Vì sao “chờ hoàn” không được cộng thêm vào số dư còn giữ như một nguồn tiền riêng?
5. Một kết quả muộn từ A có được gắn thành kết quả của chỉ định mới B chỉ vì cùng người bệnh không?
6. `Account` và `PaymentReconciliation` của FHIR R4 có tự quy định cách hoàn tạm thu liên cơ sở hoặc thẩm quyền hủy chỉ định không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lịch hẹn là kế hoạch phục vụ tại B, không phải sự kiện thực hiện hay quyết định thay đổi hiệu lực của chỉ định A. Chỉ cập nhật chỉ định từ nguồn thực hiện hoặc quyết định đúng thẩm quyền và phiên bản.
2. Không. B chỉ nhận phạm vi công việc đã xác nhận; chứng từ A vẫn thuộc tài khoản và phân quyền A. Trách nhiệm điều phối, quyền xem và quyền sửa tài chính là những phạm vi riêng.
3. `completed` là đã thực hiện đầy đủ; `revoked` là chấm dứt trước khi hoàn tất; `entered-in-error` dành cho yêu cầu lẽ ra không nên tồn tại. Yêu cầu hợp lệ nhưng chưa làm không thể bị biến thành đã làm hoặc bị xóa nghĩa để giải quyết việc tồn.
4. Vì tiền mới chỉ được dành cho một giao dịch chưa xác nhận chi; nó vẫn nằm trong số dư A còn giữ. Cộng lần nữa tạo tổng giả, còn không khóa phần đó có thể gây phân bổ hoặc chi hai lần.
5. Không. Kết quả phải giữ cơ sở, chỉ định nguồn, thời điểm và phiên bản để B nhận biết đúng nguồn gốc. Cùng người bệnh không biến hai yêu cầu dịch vụ thành một; cập nhật muộn cần chia sẻ có kiểm soát.
6. Không. `Account` là đầu mối liên hệ phát sinh và bên chịu trách nhiệm; `PaymentReconciliation` phục vụ đối soát các khoản thanh toán trong phạm vi mô tả của nó. Không tài nguyên nào thay thế sổ tạm thu nội bộ, quy trình được phê duyệt hoặc xác định ai được hủy/hoàn trong tổ chức cụ thể.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt được hồ sơ, lịch hẹn, lượt, chỉ định, kết quả và nhiệm vụ điều phối; không dùng một trạng thái “đã chuyển” cho tất cả.
- [ ] Mỗi mục bàn giao có cơ sở/mã nguồn, phiên bản, phạm vi nhận và đầu mối theo dõi khi chờ phản hồi hoặc bị từ chối.
- [ ] Bằng chứng nhận thông điệp và nhận công việc được lưu riêng, chỉ mục/phiên bản được xác nhận mới cập nhật phạm vi trách nhiệm tương ứng.
- [ ] Hủy chỉ định kiểm tra thẩm quyền, phiên bản và tình trạng thực hiện mới nhất; xung đột được chặn và có người xử lý.
- [ ] Không tạo chỉ định đang có hiệu lực trùng tại B hoặc kết quả giả để đóng chỉ định A; kết quả muộn giữ nguyên nguồn và phiên bản.
- [ ] Ca chính đối chiếu đúng A nhận 1.500.000, phân bổ 400.000, thực hoàn 1.100.000; sau hoàn số dư A còn giữ bằng 0.
- [ ] B chỉ ghi khoản riêng 800.000 thực nhận; không nhân đôi khoản giữ trước 700.000 hay bản chụp 1.100.000 của A.
- [ ] Phần chờ hoàn nằm trong số dư còn giữ và bị khóa sử dụng lại; phê duyệt không được hiển thị như đã chi thành công.
- [ ] Tình huống mất phản hồi và gửi lặp giữ mã giao dịch gốc, có khóa chống trùng, nguồn đối soát và đầu mối theo dõi.
- [ ] Quyền xem/sửa chứng từ và dữ liệu bàn giao đúng phạm vi từng vai trò; nhật ký lưu được người thao tác, đối tượng và kết quả mà không thay chứng từ.
- [ ] Các con số, trạng thái vận hành và cách A hoàn/B thu riêng được ghi là giả lập; không biến thành chính sách phổ quát, tư vấn chuyên môn, tài chính hoặc pháp lý.

## Tóm tắt áp dụng

- Chuyển tiếp là phối hợp nhiều vòng đời, không phải đổi toàn bộ trạng thái bằng một cờ.
- Ghi rõ việc tồn và đầu mối theo dõi trước khi đóng một bước tại A; xác nhận nhận thông điệp không thay thế xác nhận nhận việc.
- Chỉ định chưa thực hiện không được đánh dấu hoàn tất; hủy phải có quyết định đúng thẩm quyền và kiểm tra trạng thái mới nhất.
- Phân biệt tiền thực nhận, phân bổ, giữ trước, chờ hoàn và đã thực hoàn; không cộng trùng các nhãn của cùng một số dư.
- Mỗi cơ sở có chứng từ và tài khoản thuộc phạm vi của mình. Liên kết hồ sơ không chuyển tiền; tóm tắt tài chính không phải chứng từ ghi có.
- Ngoại lệ, cập nhật muộn và giao dịch chưa rõ kết quả phải giữ được lịch sử, quyền truy cập và người chịu trách nhiệm xử lý.

## Tài liệu tham khảo

Các trang sau đã được mở đối chiếu để làm rõ ranh giới đối tượng và trạng thái. Bài sử dụng cố định **FHIR R4 v4.0.1** làm tài liệu tham chiếu, không trộn mã trạng thái của phiên bản khác:

1. [HL7 FHIR R4 – Encounter](https://hl7.org/fhir/R4/encounter.html): lượt phục vụ và quan hệ với lịch hẹn.
2. [HL7 FHIR R4 – ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): yêu cầu dịch vụ và quan hệ thực hiện.
3. [HL7 FHIR R4 – Task](https://hl7.org/fhir/R4/task.html): theo dõi công việc, trạng thái và đầu mối xử lý.
4. [HL7 FHIR R4 – RequestStatus](https://hl7.org/fhir/R4/valueset-request-status.html): phân biệt hiệu lực, tạm dừng, thu hồi và hoàn tất yêu cầu.
5. [HL7 FHIR R4 – Account](https://hl7.org/fhir/R4/account.html): đầu mối tài khoản và giới hạn của mô hình số dư trong R4.
6. [HL7 FHIR R4 – PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html): phạm vi đối soát thanh toán gộp, không thay thế sổ tạm thu nội bộ.
7. [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham chiếu nhật ký truy cập và sự kiện bảo mật.

FHIR hỗ trợ mô tả/trao đổi dữ liệu, không quyết định thẩm quyền hủy, cơ chế hoàn tiền, giá dịch vụ, điều kiện bảo hiểm hoặc trách nhiệm pháp lý của một cơ sở cụ thể. Những phần đó phải được xác minh với chủ quy trình có thẩm quyền trước khi triển khai.
