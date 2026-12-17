# Xác nhận điều kiện hành chính và thanh toán trước khi xếp thực hiện

> **Trọng tâm bài học:** tách sáu tuyến điều kiện hành chính, quyền lợi và tài chính để biết bằng chứng nào đã được xác minh, việc nào còn mở và ai nhận trách nhiệm khi xếp thực hiện. **Nguyên tắc cốt lõi:** bàn giao đúng hồ sơ, yêu cầu và phiên bản; không dùng số tiền, phản hồi bảo hiểm hay trạng thái chứng từ để tự suy ra quyết định chăm sóc.

## Mục tiêu học tập

- Phân biệt ít nhất sáu nhóm điều kiện: định danh, lịch/nguồn lực, quyền lợi, chứng từ, thanh toán và quyết định có thẩm quyền.
- Diễn giải đúng khác biệt giữa quyền lợi dự kiến, phản hồi đã nhận và số tiền thực tế được quyết toán.
- Theo dõi giữ chỗ, xếp lịch và trạng thái thực hiện mà không gộp chúng thành một cờ “đủ điều kiện”.
- Đối chiếu phần viện phí dự kiến của từng bên, số đã thu và số chưa đối chiếu mà không ghi nhận hai lần.
- Mô tả bàn giao có phiên bản, ngoại lệ có người chịu trách nhiệm, quyền truy cập và dấu vết kiểm toán.

## 1. Bài toán điều phối và giới hạn của việc xác nhận

Trong điều phối dịch vụ y tế, một yêu cầu có thể đã có lịch nhưng chưa được đối chiếu đúng hồ sơ, đã có phản hồi bảo hiểm nhưng chưa được phân bổ khoản thu, hoặc đã đủ chứng từ nhưng vị trí thực hiện vừa được người khác đặt. Vì vậy, câu hỏi cần trả lời không phải chỉ là **“đã đóng tiền chưa?”**, mà là:

> Với đúng người, đúng yêu cầu dịch vụ, đúng thời điểm và đúng phạm vi thẩm quyền, những điều kiện hành chính nào đã có bằng chứng, điều kiện nào còn chưa rõ, ai đang xử lý, và bản xác nhận nào được dùng để bàn giao xếp thực hiện?

Bài học thuộc phạm vi **BUSINESS_DOMAIN_HEALTHCARE**: vận hành từ lịch, tiếp nhận, lượt khám và chỉ định đến kết quả, viện phí/bảo hiểm. Kiến thức BA nền tảng đã có ở BUSINESS_ANALYSIS; ở đây tập trung vào các đối tượng, trạng thái, chứng từ và điểm bàn giao đặc thù của nghiệp vụ y tế.

**Ranh giới bắt buộc:** toàn bộ mã, số tiền, thời hạn và chính sách trong bài đều giả lập để học mô hình nghiệp vụ. Đây không phải quy trình áp dụng cho một cơ sở thực tế, không phải tư vấn pháp lý hay hướng dẫn chuyên môn. Đánh giá mức ưu tiên chăm sóc, quyết định chuyên môn và quyết định ngoại lệ của người có thẩm quyền là **đầu vào từ quy trình khác**, không phải kết quả do bộ phận thu phí hoặc hệ thống điều phối tự suy ra. Thiếu tiền, thiếu phản hồi bảo hiểm hoặc thiếu chứng từ không tạo thành quyền tự động trì hoãn hay từ chối chăm sóc.

## 2. Tách đúng đối tượng trước khi kiểm tra điều kiện

### 2.1. Những đối tượng không được coi là một

| Đối tượng | Ý nghĩa trong bài | Không được suy ra từ đối tượng này |
|---|---|---|
| Hồ sơ người bệnh | Hồ sơ định danh được tham chiếu bởi các giao dịch | Cùng tên là cùng người; được phép tự gộp hồ sơ |
| Lịch hẹn | Cam kết hoặc đề nghị về thời gian, bên tham gia và nguồn lực | Đã tiếp nhận; đã thực hiện; đã thanh toán |
| Lượt tiếp nhận/lượt khám | Ngữ cảnh của một lần người bệnh được tiếp nhận theo quy trình của cơ sở giả lập | Mọi dịch vụ trong lượt đều sẵn sàng hoặc đã được thực hiện |
| Yêu cầu/chỉ định dịch vụ | Dịch vụ được yêu cầu từ nguồn có thẩm quyền, có phiên bản | Đã có chỗ; đã có bảo lãnh; điều phối được thay nội dung chuyên môn |
| Đợt kiểm tra điều kiện | Tập hợp các bằng chứng dùng cho một lần quyết định điều phối | Quyền lợi luôn còn hiệu lực; một lần kiểm tra dùng cho mọi lần thực hiện |
| Giữ chỗ | Quyền giữ tạm tài nguyên cụ thể trong thời hạn xác định | Đặt lịch chính thức; xác nhận thanh toán; kết quả thực hiện |
| Giao dịch thu/phân bổ/hoàn | Bằng chứng và diễn biến tài chính riêng | Chỉ định còn hiệu lực; dịch vụ đã hoàn thành |
| Kết quả dịch vụ | Đầu ra do quy trình thực hiện và phát hành kết quả quản lý | Có lịch hoặc có biên lai là đã có kết quả |

Một lượt có ba dịch vụ có thể có ba bộ điều kiện khác nhau. Dịch vụ A đã rõ hồ sơ; dịch vụ B đang chờ phản hồi quyền lợi; dịch vụ C đã bị hủy theo nguồn yêu cầu. Không dùng trạng thái chung của lượt để tự động xác nhận cả ba.

FHIR R4 cũng phân biệt lịch hẹn với lượt tương tác thực tế: một Appointment có thể dẫn tới một hoặc nhiều Encounter. Tài nguyên Slot báo còn khả dụng không tự bảo đảm đặt lịch thành công. Bài học dùng phân biệt này ở mức nghiệp vụ, không trình bày cấu hình tích hợp. [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html)

### 2.2. Bộ định danh cho một lần xác nhận

Một bản xác nhận hành chính cần liên kết tối thiểu:

- Hồ sơ người bệnh, cơ sở và đơn vị thực hiện được phép xử lý yêu cầu.
- Lượt tiếp nhận nếu đã tồn tại; không tạo lượt giả để làm đầy dữ liệu.
- Yêu cầu dịch vụ và phiên bản, mã dịch vụ, số lượng, địa điểm dự kiến.
- Lịch hẹn hoặc nhu cầu xếp lịch; giữ chỗ nếu có.
- Bản giá/báo phí áp dụng, phản hồi quyền lợi và các chứng từ liên quan.
- Chính sách giả lập, quyết định ngoại lệ đầu vào và thời hạn/phạm vi áp dụng.
- Người thực hiện kiểm tra, người tiếp nhận bàn giao, thời điểm và phiên bản xác nhận.

Các liên kết phải trả lời được: **“Bằng chứng này xác nhận cho yêu cầu nào, của ai, tại đâu, vào thời điểm nào?”** Không dùng ảnh chụp biên lai không rõ đối tượng để gỡ một khoản còn treo, cũng không lấy phản hồi bảo hiểm của ngày thực hiện cũ cho lịch đã chuyển sang ngày khác.

## 3. Sáu tuyến kiểm tra độc lập

### 3.1. Định danh và sự nhất quán của liên kết

Mục đích là bảo đảm đang kiểm tra đúng chủ thể và đúng yêu cầu, không phải đánh giá khả năng chi trả.

Nhân sự được phân quyền đối chiếu các thuộc tính định danh theo quy trình giả lập đã cung cấp, ghi nguồn và kết quả. Nếu có hai hồ sơ nghi trùng, hệ thống ghi nhận `IDENTITY_REVIEW_REQUIRED`, giao cho đầu mối quản trị hồ sơ và giữ nguyên các liên kết đang có. Điều phối không tự gộp hồ sơ, chuyển khoản thu hay dồn kết quả chỉ vì tên và số điện thoại giống nhau.

Bằng chứng cần có: mã đối chiếu, người kiểm tra, thời điểm, bộ thông tin đã sử dụng và tham chiếu quyết định xử lý nếu có. Không sao chép toàn bộ giấy tờ định danh vào ghi chú chung. Nếu chưa xác lập chắc liên kết, trạng thái phải thể hiện **chưa xác nhận**, đồng thời chuyển đúng đầu mối xử lý; không tự diễn dịch thành quyết định chăm sóc.

### 3.2. Yêu cầu dịch vụ, lịch và nguồn lực

Điều phối kiểm tra phiên bản yêu cầu đang có hiệu lực, số lượng, đơn vị thực hiện, ngày dự kiến và dấu hiệu yêu cầu đã được thay thế/hủy. Đây là kiểm tra sự nhất quán của dữ liệu đầu vào, không phải đánh giá tính phù hợp chuyên môn của chỉ định.

Kiểm tra trùng lịch cần phân biệt:

- Hai thao tác gửi lại cùng một yêu cầu: có thể là lặp giao dịch, không phải hai dịch vụ mới.
- Hai lịch cho cùng người và cùng yêu cầu: cần làm rõ lịch hiện hành và lịch bị thay thế.
- Hai yêu cầu độc lập có thời gian giao nhau: chuyển đầu mối điều phối xử lý xung đột; không tự hủy yêu cầu nào chỉ dựa vào thứ tự tạo.
- Nguồn lực còn trống ở lần tìm kiếm nhưng đã bị giữ ở lần xác nhận: kết quả cũ không còn đủ căn cứ cam kết chỗ.

Nếu thông tin chuyên môn hoặc mức ưu tiên cần làm rõ, điều phối ghi `AWAITING_AUTHORIZED_INPUT` và chuyển đúng vai trò. Không dùng tình trạng thu tiền để tự xếp lại thứ tự chuyên môn.

### 3.3. Quyền lợi và bảo lãnh: xác nhận điều gì?

“Đã xác nhận bảo hiểm” là nhãn quá rộng. Cần tách các phát biểu nhỏ và bằng chứng của từng phát biểu.

| Mức thông tin | Có thể ghi nhận | Chưa được kết luận |
|---|---|---|
| Người bệnh cung cấp thông tin thẻ | Đã nhận số tham chiếu/thông tin khai báo | Hợp đồng có hiệu lực, dịch vụ được chi trả |
| Ước tính nội bộ | Phân bổ dự kiến theo bản giá và quy tắc giả lập đang dùng | Bên bảo hiểm đã đồng ý trả |
| Đã gửi yêu cầu kiểm tra | Mã yêu cầu, ngày dịch vụ, phạm vi đã hỏi | Không phản hồi nghĩa là từ chối hoặc đồng ý |
| Đã nhận phản hồi | Nội dung chính xác mà bên trả phản hồi, nguồn, phiên bản, ngày áp dụng | Mọi dịch vụ và toàn bộ số tiền đều được bảo đảm |
| Có xác nhận/bảo lãnh theo phạm vi | Mã tham chiếu, giới hạn, điều kiện và thời hạn đã được nguồn có thẩm quyền xác nhận | Ngoài hạn mức, ngoài ngày hoặc ngoài phạm vi cũng được bảo lãnh |
| Có kết quả quyết toán | Khoản được chấp nhận theo chứng từ quyết toán cụ thể | Tiền đã vào tài khoản nếu chưa có đối soát thu |

Mỗi dòng phản hồi cần giữ được `serviceScope`, ngày dự kiến thực hiện, bên trả, yêu cầu chứng từ, điều kiện/hạn mức nếu có và nội dung chưa được trả lời. `Không biết` khác `không được hưởng`; `chờ phản hồi` khác `bị từ chối`; `được chấp nhận quyết toán` khác `đã thu tiền`.

FHIR R4 CoverageEligibilityResponse mô tả hiệu lực bảo hiểm, quyền lợi và yêu cầu phê duyệt trước theo phạm vi phản hồi; HL7 phân biệt nó với ClaimResponse dùng cho phản hồi xét duyệt/ủy quyền của bên trả. Vì vậy bài học không coi kiểm tra quyền lợi là cam kết thanh toán cuối cùng. [HL7 FHIR R4: CoverageEligibilityResponse](https://hl7.org/fhir/R4/coverageeligibilityresponse.html)

### 3.4. Chứng từ và phạm vi cho phép sử dụng thông tin

Danh sách chứng từ là đầu vào của chính sách giả lập, không phải danh mục pháp lý áp dụng chung. Mỗi yêu cầu chứng từ cần có: loại, mục đích, người cung cấp, trạng thái, người xác minh, thời hạn, phạm vi sử dụng và nơi lưu được bảo vệ.

Phân biệt các trạng thái: `CHƯA_NHẬN`, `ĐÃ_NHẬN_CHƯA_XÁC_MINH`, `ĐÃ_XÁC_MINH`, `CẦN_BỔ_SUNG`, `KHÔNG_ÁP_DỤNG`. Tài liệu được tải lên không đồng nghĩa nội dung đã được kiểm tra. Đánh dấu không áp dụng cần căn cứ, không phải cách làm biến mất việc còn thiếu.

Cũng phải tách giấy tờ tài chính, giấy tờ hành chính và quyết định/đồng ý thuộc quy trình chuyên môn. Một biên lai, một bản khai quyền lợi hoặc một đồng ý chia sẻ dữ liệu không thay thế nhau. Bài học chỉ theo dõi trạng thái và tham chiếu; không hướng dẫn xác định giá trị pháp lý hay thay người có thẩm quyền đánh giá chuyên môn.

Quyền đọc chứng từ phải xét vai trò, mục đích, đối tượng và phạm vi dữ liệu. Đồng ý sử dụng/chia sẻ dữ liệu, nếu là đầu vào của quy trình, cần được mô tả theo người nhận, hành động, mục đích và thời gian; không diễn dịch một chữ ký thành quyền chia sẻ vô hạn. Đây là cách phân tách được tham khảo từ mô hình Consent, không phải kết luận về hiệu lực pháp lý của một biểu mẫu. [HL7 FHIR R4: Consent](https://hl7.org/fhir/R4/consent.html)

### 3.5. Báo phí, thu tiền và trách nhiệm từng bên

Cần quản lý riêng các con số sau:

1. **Tổng phí dự kiến:** dựa trên mã, số lượng và phiên bản giá.
2. **Phần dự kiến của từng bên:** người bệnh, bảo hiểm, tổ chức tài trợ nếu có; kèm giả định và mức độ chắc chắn.
3. **Số tiền đã thu được đối soát:** có bằng chứng giao dịch, không chỉ ảnh chụp hay lời khai.
4. **Số đã phân bổ vào yêu cầu này:** một khoản thu của lượt không tự động thuộc mọi dịch vụ trong lượt.
5. **Phần chưa phân bổ hoặc chưa đối soát:** phải được nhìn thấy, không quy thành đã thu hoặc đã mất.
6. **Phần còn cần làm rõ:** không nhất thiết là khoản phải đòi từ người bệnh.
7. **Khoản được quyết toán, giảm trừ hoặc hoàn:** có chứng từ và chuỗi điều chỉnh riêng.

Ở mức dự kiến, nếu không có bên thứ ba khác:

```text
Tổng phí dự kiến = Phần NB dự kiến + Phần BH dự kiến
Phần NB chưa được bù bằng tiền đã phân bổ
  = Phần NB dự kiến - Số thu thuần đã phân bổ cho NB của yêu cầu
```

Công thức thứ hai chỉ mô tả số chênh lệch tại một bản ước tính. Không tự biến số chênh thành nợ đã xác lập, không tự thu thêm, không tự coi số âm là lệnh hoàn tiền. Nếu khoản thu đang treo, giá thay đổi hoặc quyền lợi chưa rõ, phải trình bày sự chưa chắc chắn thay vì nhập `0` để hoàn thành biểu mẫu.

Số thu thuần phải loại ảnh hưởng của giao dịch đã hủy/hoàn theo sổ đối soát. Lần gửi lại thông báo cùng một mã giao dịch không được tạo khoản thu thứ hai. Nếu chuyển phân bổ từ dịch vụ này sang dịch vụ khác, phải có quyền phù hợp và dấu vết điều chỉnh; không sửa ngầm đối tượng của biên lai cũ.

### 3.6. Quyết định có thẩm quyền và ngoại lệ giả lập

Quyết định đầu vào có thể yêu cầu tiếp tục một tuyến tác nghiệp đồng thời xử lý hành chính/tài chính còn mở. Điều phối cần nhận diện đúng mã quyết định, người/đơn vị phát hành, phạm vi yêu cầu, ngày hiệu lực, thời hạn và trách nhiệm tiếp theo.

Ngoại lệ không phải một cờ “bỏ qua mọi thứ”. Ví dụ, đầu vào `EX-1502` có thể chỉ cho phép tiếp tục xếp lịch cho `ORD-1502/v2` khi chênh lệch tài chính đang được xử lý. Nó không cho phép bỏ qua nhầm định danh, tự xác nhận bảo lãnh, đổi chỉ định hay xóa số tiền còn đang làm rõ.

Không định nghĩa quy tắc thực tế kiểu “thiếu dưới X đồng thì được thực hiện”. Các mức tiền và điều kiện phê duyệt cụ thể trong một cơ sở phải đến từ chính sách và người có thẩm quyền; ở bài học, chúng chỉ là dữ kiện mô phỏng có sẵn.

## 4. Mô hình trạng thái: một bộ điều kiện, không phải một nút khóa chăm sóc

### 4.1. Trạng thái thành phần và bản xác nhận

Một bộ điều kiện có thể được trình bày như sau:

```text
Identity:        VERIFIED | REVIEW_REQUIRED | NOT_CHECKED
Request:         CURRENT | CHANGED | CANCELLED | UNKNOWN
Benefits:        ESTIMATED | REQUESTED | RESPONSE_RECEIVED | NEEDS_REVIEW
Documents:       VERIFIED | PENDING | NOT_APPLICABLE | NEEDS_REVIEW
Finance:         RECONCILED | PARTIAL | UNRECONCILED | NOT_YET_DETERMINED
Slot:            NONE | HELD | CONFIRMED | EXPIRED | RELEASED
AuthorityInput:  RECEIVED_IN_SCOPE | NEEDS_CLARIFICATION | NOT_APPLICABLE
AdminReview:     COLLECTING | REVIEW_REQUIRED | RECORDED_FOR_HANDOFF | SUPERSEDED
```

Đây là nhãn nội bộ giả lập, không phải các mã trạng thái FHIR. `RECORDED_FOR_HANDOFF` chỉ nghĩa có bản kết luận hành chính có căn cứ, không nghĩa đã được phép thực hiện về chuyên môn. Bản xác nhận có thể ghi rõ “còn chênh lệch tài chính; xử lý tiếp theo quyết định đầu vào EX-1502” thay vì làm sai dữ liệu bằng cách đánh dấu `đã thanh toán đủ`.

Không tính một cờ tổng hợp theo công thức `định danh AND chứng từ AND đủ tiền = được chăm sóc`. Thay vào đó, bản xác nhận chứa:

- Kết quả và nguồn bằng chứng của từng tuyến.
- Vấn đề chưa giải quyết, người nhận trách nhiệm và thời điểm rà soát.
- Quyết định có thẩm quyền đã nhận, đúng phạm vi nào và còn hiệu lực hay không.
- Hành động điều phối cụ thể đã được xác định trong phạm vi tác nghiệp.
- Tham chiếu phiên bản đầu vào, thời điểm lập và điều kiện phải xác nhận lại.

Khi chưa rõ, kết quả là **cần làm rõ và chuyển đầu mối**, không phải hệ thống tự ban hành quyết định trì hoãn chăm sóc. Nếu có quyết định về ưu tiên hoặc tuyến chuyên môn, điều phối tiếp nhận quyết định đó như đầu vào độc lập và không diễn giải lại bằng số dư viện phí.

### 4.2. Những thay đổi làm bản xác nhận cũ không còn đủ căn cứ

Cần đối chiếu lại phần chịu ảnh hưởng khi có:

- Đổi người/đổi liên kết hồ sơ sau quyết định quản trị dữ liệu.
- Đổi ngày, địa điểm, số lượng, mã hoặc phiên bản yêu cầu dịch vụ.
- Bản giá hoặc phân bổ dự kiến được thay thế.
- Phản hồi quyền lợi bị sửa, hết phạm vi ngày dịch vụ hoặc có điều kiện mới.
- Khoản thu bị đảo, phân bổ được điều chỉnh hoặc phát hiện giao dịch chưa đối soát.
- Chứng từ hoặc quyết định đầu vào bị thay thế, thu hồi, hết hiệu lực.
- Giữ chỗ hết hạn hoặc nguồn lực thay đổi.

Không xóa bản cũ. Tạo bản xác nhận mới, chỉ ra lý do thay thế và phần đã kiểm tra lại. Việc bản hành chính cũ bị thay thế không tự động hủy lịch, hủy dịch vụ hay thay đổi kế hoạch chăm sóc; đó là các sự kiện riêng cần được xử lý theo thẩm quyền.

## 5. Giữ chỗ và bàn giao xếp thực hiện

### 5.1. Giữ chỗ không phải đặt lịch vĩnh viễn

Một giữ chỗ giả lập gồm: mã, yêu cầu dịch vụ, nguồn lực, khoảng thời gian dự kiến sử dụng, thời điểm hết hạn giữ, người tạo và phiên bản. Phải phân biệt **giờ thực hiện dịch vụ** với **hạn giữ chỗ**. Giữ đến 09:20 cho dịch vụ lúc 10:00 không có nghĩa dịch vụ kết thúc lúc 09:20.

Tại thời điểm xác nhận đặt lịch, hệ thống đối chiếu lại quyền giữ chỗ, phiên bản dữ liệu và tính sẵn có của nguồn lực. Hai nhân viên cùng nhìn thấy một chỗ trống không được đồng thời xác nhận hai lịch cho một đơn vị công suất. Một thao tác xác nhận được gửi lại phải trả về kết quả cũ của cùng yêu cầu, không sinh lịch mới.

Khi giữ chỗ hết hạn:

- Đánh dấu giữ chỗ đã hết hạn và phản ánh công suất được giải phóng theo mô hình đang dùng.
- Không tự ghi yêu cầu dịch vụ là đã hủy hoặc người bệnh là không đến.
- Không hoàn tiền chỉ vì giữ chỗ hết hạn.
- Giữ nhiệm vụ điều phối còn mở; đầu mối phụ trách tiếp nhận lại nhu cầu và quyết định đầu vào liên quan.
- Nếu một xác nhận tới muộn, trả kết quả hết hiệu lực và đề nghị đầu mối điều phối xác lập chỗ mới, không ghi lùi thời gian để hợp thức hóa.

### 5.2. Luồng phối hợp

```mermaid
flowchart TD
    A["Nhận yêu cầu và quyết định có thẩm quyền nếu có"] --> B["Tạo đợt kiểm tra đúng hồ sơ và phiên bản"]
    B --> C["Đối chiếu định danh, yêu cầu, lịch"]
    B --> D["Thu thập phản hồi quyền lợi và chứng từ"]
    B --> E["Đối soát báo phí, khoản thu, phân bổ từng bên"]
    C --> F["Tổng hợp bằng chứng và điểm còn mở"]
    D --> F
    E --> F
    F --> G{"Có điểm chưa rõ hoặc ngoài thẩm quyền?"}
    G -->|Có| H["Chuyển đúng đầu mối, giữ việc còn mở"]
    H --> I["Nhận phản hồi hoặc quyết định đầu vào mới"]
    I --> F
    G -->|Không còn điểm mơ hồ cho hành động đã xác định| J["Lập bản xác nhận hành chính có phiên bản"]
    J --> K["Đối chiếu giữ chỗ và nguồn lực hiện tại"]
    K --> L{"Giữ chỗ còn hiệu lực và dữ liệu khớp?"}
    L -->|Có| M["Ghi nhận lịch và bàn giao có xác nhận nhận"]
    L -->|Không| N["Không dùng giữ chỗ cũ, chuyển lại điều phối"]
    N --> F
```

Sơ đồ không mô tả một cổng cho phép/từ chối chăm sóc. Các nhánh thể hiện quản lý thông tin và trách nhiệm điều phối; quyết định về chăm sóc nằm ngoài sơ đồ.

### 5.3. Gói bàn giao tối thiểu

Đơn vị nhận cần thấy đủ thông tin để không phải kiểm tra lại từ đầu nhưng cũng không bị buộc truy cập dữ liệu vượt nhiệm vụ:

| Nhóm | Nội dung bàn giao |
|---|---|
| Đối tượng | Mã hồ sơ, yêu cầu/phiên bản, lượt nếu có, mã lịch |
| Lịch | Nguồn lực, khoảng thực hiện, giữ chỗ đã được xác nhận hay chưa |
| Kết quả kiểm tra | Bản xác nhận hành chính và thời điểm, trạng thái từng tuyến |
| Điểm còn mở | Nội dung, chủ trách nhiệm, thời điểm rà soát; không chỉ ghi “đã báo” |
| Tài chính | Nhãn tóm tắt cần thiết; chi tiết chỉ mở cho vai trò được phép |
| Quyết định đầu vào | Mã, phạm vi, hạn hiệu lực, người/đơn vị phát hành |
| Phản hồi tiếp nhận | Ai nhận, lúc nào, chấp nhận gói bàn giao hay cần bổ sung thông tin |

Thông báo đã gửi không đồng nghĩa bên nhận đã nhận trách nhiệm. Nếu bàn giao lỗi, duy trì trạng thái đang chờ, có người theo dõi và cơ chế xử lý gửi lại không tạo lịch/thu tiền trùng.

## 6. Sản phẩm mẫu: xác nhận và bàn giao một yêu cầu còn khoản đối chiếu

### 6.1. Dữ kiện mô phỏng

Tất cả dữ kiện sau độc lập với cơ sở thực tế. Ngày thao tác là **18/03/2027, múi giờ UTC+07:00**.

| Thành phần | Dữ kiện |
|---|---|
| Người bệnh | `NB-1502`; định danh đã được vai trò có quyền đối chiếu |
| Lượt | `ENC-1502`, do quy trình tiếp nhận cung cấp |
| Yêu cầu | `ORD-1502/v2`, dịch vụ giả lập `DV-A`, số lượng 1; có nguồn phát hành hợp lệ trong mô hình |
| Nhu cầu lịch | 10:00–10:30 tại đơn vị giả lập `U-02` |
| Báo phí | `Q-1502/v1`: 1.800.000 đồng, hiệu lực theo dữ kiện đến 10:30 |
| Ước tính ban đầu | Bảo hiểm 1.200.000 đồng; người bệnh 600.000 đồng; chưa phải phản hồi bên trả |
| Phản hồi quyền lợi | `ELR-1502/v1`: đã nhận lúc 09:05; phản hồi về hiệu lực và nhóm dịch vụ cho ngày 18/03; không có cam kết quyết toán cuối cùng |
| Phân bổ dự kiến cập nhật | `ALLOC-1502/v2`: BH 1.000.000 đồng; NB 800.000 đồng, theo quy tắc giả lập `POL-FIN/v3` và thông tin phản hồi; cả hai phần vẫn là dự kiến |
| Khoản đã thu | `RCPT-1502`: 500.000 đồng đã đối soát và đã phân bổ vào phần NB của đúng yêu cầu; không có thu khác |
| Chứng từ | `DOC-1502/v1` đã được xác minh trong phạm vi hành chính giả lập |
| Quyết định đầu vào | `EX-1502/v1` do vai trò `AUTH-07` có thẩm quyền trong mô hình phát hành lúc 09:12, hiệu lực đến 10:30; cho phép tiếp tục xếp lịch cho riêng `ORD-1502/v2`, giữ nhiệm vụ tài chính mở |
| Quyết định chuyên môn | Do quy trình chuyên môn có thẩm quyền cung cấp; điều phối không tự xác lập hoặc thay đổi |

`POL-FIN/v3` và `EX-1502/v1` là dữ kiện của bài tập, không phải gợi ý về chính sách thu hoặc quyền hạn ngoài đời. Không dùng mức 300.000 đồng của ca này để tạo ngưỡng cho phép hay trì hoãn dịch vụ.

### 6.2. Diễn biến và sổ trách nhiệm

**09:00 – tiếp nhận yêu cầu.** Điều phối liên kết `NB-1502`, `ENC-1502`, `ORD-1502/v2`; lập đợt kiểm tra `CHK-1502`. Chưa có lịch chính thức. Không tạo kết quả dịch vụ.

**09:05 – nhận phản hồi quyền lợi.** Ghi `RESPONSE_RECEIVED`, lưu nguồn phản hồi và ngày dịch vụ. Lập `ALLOC-1502/v2`, giữ `v1` để thấy lý do thay đổi. Không đổi tên phản hồi thành “BH đã trả”.

**09:08 – đối soát khoản thu.** `RCPT-1502` đã thu và phân bổ 500.000 đồng vào phần người bệnh. Các con số tại bản dự kiến cập nhật là:

| Chỉ tiêu | Số tiền | Diễn giải |
|---|---:|---|
| Tổng phí dự kiến | 1.800.000 | Chưa phải doanh thu hay phí quyết toán cuối cùng |
| Phần BH dự kiến | 1.000.000 | Chưa ghi nhận đã thu BH |
| Phần NB dự kiến | 800.000 | Theo bản phân bổ v2 |
| Tiền NB đã đối soát và phân bổ | 500.000 | Một giao dịch, không phải hai khoản thu |
| Phần NB dự kiến chưa được bù | 300.000 | Chênh lệch tài chính cần xử lý, không phải căn cứ tự động chặn chăm sóc |
| Tiền BH đã thu | 0 | Không đồng nghĩa BH đã từ chối |

Đối chiếu: `1.800.000 = 1.000.000 + 800.000` và `800.000 = 500.000 + 300.000`. Không cộng 500.000 vào 1.800.000 vì tiền thu là nguồn bù cho phí, không phải một dịch vụ mới. Chênh lệch toàn bộ giữa phí dự kiến và tiền đã thu là 1.300.000, gồm 1.000.000 phần BH dự kiến và 300.000 phần NB chưa được bù; không được gán cả 1.300.000 thành khoản NB phải nộp.

**09:10 – giữ chỗ.** `HOLD-1502` giữ `U-02`, khoảng 10:00–10:30, hết hạn giữ lúc 09:20. Việc giữ chỗ tuân theo khả năng và quy trình tác nghiệp của mô hình, không phải bảo đảm chuyên môn hay thu phí.

**09:12 – tiếp nhận quyết định đầu vào.** Gắn `EX-1502/v1` đúng yêu cầu và phiên bản. Việc tài chính `FIN-TASK-1502` vẫn mở, chủ trách nhiệm là vai trò tài chính `FIN-03`. Ghi rõ “xử lý chênh lệch 300.000 theo phân bổ dự kiến v2; chưa quyết toán”. Không sửa biên lai thành 800.000 và không đánh dấu đủ tiền.

**09:15 – lập bản xác nhận.** `CHK-1502/v1` ghi định danh đã đối chiếu, yêu cầu hiện hành, chứng từ đã xác minh, quyền lợi đã có phản hồi, tài chính `PARTIAL` và quyết định đầu vào còn hiệu lực. Trạng thái hành chính là `RECORDED_FOR_HANDOFF`; các điểm còn mở vẫn được nhìn thấy theo quyền.

**09:17 – xác nhận lịch và bàn giao.** Điều phối kiểm tra giữ chỗ chưa hết hạn, yêu cầu vẫn là v2, quyết định đầu vào còn đúng phạm vi và nguồn lực vẫn hợp lệ. Hệ thống xác nhận `AP-1502`; gửi gói bàn giao cho `U-02`. Đơn vị nhận ghi nhận người và thời điểm tiếp nhận. Chưa có bằng chứng thực hiện thì không đổi yêu cầu sang hoàn thành hoặc tạo kết quả.

### 6.3. Sản phẩm đầu ra: bản bàn giao và quy tắc nghiệm thu

Bản dưới là **mẫu nghiệp vụ đã điền đủ cho ca chính**, không phải thông điệp FHIR hay lệnh thu tiền. Để hoàn chỉnh trường theo dõi, bổ sung giả định mô phỏng: `FIN-03` nhận việc tài chính và hẹn rà soát lúc 09:30 cùng ngày. Đây là mốc rà soát công việc, không phải thời hạn đóng tiền hoặc điều kiện chăm sóc.

| Trường của gói `HANDOFF-1502/v1` | Giá trị tại 09:17 ngày 18/03/2027, UTC+07:00 |
|---|---|
| Chủ thể và ngữ cảnh | `NB-1502`; `ENC-1502`; `ORD-1502/v2`; `DV-A`, số lượng 1 |
| Bản xác nhận | `CHK-1502/v1`, lập 09:15; `RECORDED_FOR_HANDOFF` |
| Tuyến định danh | `VERIFIED`; tham chiếu lần đối chiếu trong `CHK-1502/v1`; không kèm bản chụp giấy tờ |
| Tuyến yêu cầu/lịch/nguồn lực | Yêu cầu `CURRENT`; giữ `HOLD-1502` đã chuyển sang lịch `AP-1502`; `U-02`, 10:00–10:30; lịch `CONFIRMED` |
| Tuyến quyền lợi | `RESPONSE_RECEIVED`; `ELR-1502/v1`, đúng ngày và nhóm dịch vụ; không có cam kết quyết toán; thực thu BH 0 đồng |
| Tuyến chứng từ | `VERIFIED` cho phạm vi hành chính của `DOC-1502/v1`; tài liệu gốc chỉ mở theo quyền |
| Tuyến tài chính | `PARTIAL`; `Q-1502/v1`, `ALLOC-1502/v2`: phí dự kiến 1.800.000, BH dự kiến 1.000.000, NB dự kiến 800.000; `RCPT-1502` đã đối soát và phân bổ 500.000; NB dự kiến chưa được bù 300.000 đồng |
| Tuyến quyết định có thẩm quyền | `RECEIVED_IN_SCOPE`; `EX-1502/v1`, do `AUTH-07` phát hành; chỉ cho `ORD-1502/v2`, còn hiệu lực đến 10:30; tiếp tục xếp lịch, giữ việc tài chính mở |
| Việc còn mở | `FIN-TASK-1502`, chủ việc `FIN-03`; xử lý chênh lệch dự kiến 300.000; rà soát 09:30; chưa quyết toán |
| Giao và nhận | `COORD-02/U-01` lập bàn giao; `STAFF-09/U-02` xác nhận nhận lúc 09:17; liên kết `FLOW-1502` |
| Giới hạn đầu ra | Chưa ghi bắt đầu/hoàn thành dịch vụ; chưa tạo kết quả; không ghi đủ tiền hoặc BH đã trả |

Mẫu đầy đủ này phục vụ đối soát giữa các vai trò có quyền. Bản hiển thị cho đơn vị nhận chỉ giữ dữ liệu cần cho điều phối, nhãn “có việc tài chính đang xử lý”, người phụ trách và tham chiếu quyết định; không gửi đại trà sổ thu hay chứng từ nhạy cảm. Người có quyền tài chính mới mở các chi tiết tiền ở bảng.

Ba lựa chọn thiết kế cần giải thích được:

1. **Giữ sáu tuyến thay vì một cờ tổng hợp:** `Finance=PARTIAL` vẫn đúng dù đã nhận quyết định cho tiếp tục xếp lịch. Nhờ vậy ngoại lệ không che sai lệch và không biến thành quyền tự quyết định chăm sóc.
2. **Chốt tham chiếu phiên bản cùng thời điểm:** `ORD/v2`, `CHK/v1`, `ALLOC/v2` và `EX/v1` cho phép tái dựng bằng chứng đã dùng. Nếu một đầu vào đổi, kiểm tra lại phần liên quan, không viết đè lịch sử.
3. **Tách lịch, việc bàn giao và sổ tiền:** xác nhận `AP-1502` không ghi thêm khoản thu; xác nhận nhận bàn giao mới hoàn tất trách nhiệm chuyển giao. Mã yêu cầu thao tác được gửi lại phải cho cùng một kết quả để tránh trùng lịch và đếm đôi tiền.

| Mã | Given – Dữ kiện | When – Sự kiện | Then – Kết quả kiểm chứng được |
|---|---|---|---|
| AC-01 | Đúng v2, nguồn lực còn khả dụng, giữ chỗ và quyết định còn hiệu lực | Xác nhận lúc 09:17 | Có đúng một `AP-1502`; giữ liên kết các phiên bản; tài chính vẫn `PARTIAL` |
| AC-02 | `RCPT-1502` đã đối soát 500.000 | Nhận lại thông báo cùng giao dịch | Tiền đã thu vẫn 500.000; không tạo biên lai hoặc phân bổ thứ hai |
| AC-03 | `HOLD-1502` hết hạn lúc 09:20 | Xác nhận lần đầu lúc 09:21 | Trả kết quả giữ chỗ hết hiệu lực; chuyển người điều phối tìm phương án mới; không tự hoàn tiền |
| AC-04 | Đầu vào đã đổi sang v3 trước xác nhận | Dùng `CHK/v1` và `EX/v1` vốn chỉ cho v2 | Không dùng bộ bằng chứng cũ cho thao tác đó; ghi việc cần xác minh, không tự ra quyết định chăm sóc |
| AC-05 | Lịch đã xác nhận nhưng chưa có xác nhận nhận bàn giao | Thông báo gửi thành công | Giữ việc bàn giao mở, có người theo dõi; không ghi đơn vị nhận đã nhận trách nhiệm |
| AC-06 | Người dùng chỉ có quyền xem lịch | Yêu cầu mở chứng từ hoặc sửa khoản thu | Từ chối ngoài quyền và ghi sự kiện phù hợp; lịch và sổ tiền không bị thay đổi |

### 6.4. Điểm kiểm chứng bổ sung

- Gửi lại cùng giao dịch `RCPT-1502` vẫn cho tổng tiền đã thu là 500.000 đồng; gửi lại lệnh xác nhận lịch không tạo `AP-1502` thứ hai.
- Lịch phải tham chiếu đúng `ORD-1502/v2`, `CHK-1502/v1`, `HOLD-1502` và quyết định đầu vào trong phạm vi được phép xem.
- Người nhận thấy có việc tài chính còn mở nhưng không tự diễn giải thành cấm thực hiện; việc xử lý chuyên môn tiếp tục thuộc quy trình có thẩm quyền.
- Phản hồi `ELR-1502/v1` không được hiển thị thành “BH đã trả 1.000.000”. Giao diện phải phân biệt dự kiến, được xét duyệt và thực thu.
- Mọi chỉnh sửa tiếp theo tạo bản mới và giữ được quan hệ thay thế. Chỉ xem lịch không được tự làm thay đổi sổ tiền.

### 6.5. Các nhánh độc lập để kiểm tra mô hình

Các nhánh sau là **phương án thay thế**, không cộng dồn số liệu với nhau.

**Nhánh A – xác nhận đến lúc 09:21.** Giữ chỗ đã hết hạn lúc 09:20. Không dùng `HOLD-1502` để chiếm lại vị trí, không ghi lùi giờ xác nhận. Việc điều phối được chuyển lại người phụ trách để có chỗ hiện hành phù hợp với đầu vào được cung cấp. Khoản 500.000 vẫn là giao dịch tài chính hiện có; giữ chỗ hết hạn không tự sinh hoàn tiền hay hủy yêu cầu.

**Nhánh B – yêu cầu đổi từ v2 sang v3 trước 09:17.** Dừng việc dùng bản xác nhận cũ cho thao tác đặt lịch đó; xác định phần nào bị ảnh hưởng và nhận đầu vào có thẩm quyền cần thiết. `EX-1502/v1` chỉ cho v2 nên không được tự áp sang v3. Không xóa v2, không tự hủy chăm sóc hay tự đổi giá khi chưa có dữ kiện.

**Nhánh C – nghi trùng hồ sơ.** Xuất hiện `NB-1502B` có tên giống nhau. Ghi vấn đề định danh và chuyển người có quyền quản trị hồ sơ; không chuyển `RCPT-1502`, không gộp lịch/kết quả, không dùng ngoại lệ tài chính để bỏ qua xác minh liên kết.

**Nhánh D – nguồn có thẩm quyền hủy yêu cầu trước thực hiện.** Dữ kiện bổ sung của riêng nhánh này: giá trị phí sau xác nhận hủy là 0 đồng; không có phí giữ chỗ hoặc phí đã phát sinh; khoản NB 500.000 đủ điều kiện đưa vào yêu cầu hoàn theo quyết định tài chính giả lập. Điều phối cập nhật yêu cầu/lịch và giải phóng nguồn lực theo các sự kiện riêng, không xóa biên lai. Phần phí cuối trong nhánh là NB 0, BH 0; không phát sinh yêu cầu BH thanh toán 1.000.000 dự kiến ban đầu. Khi yêu cầu hoàn 500.000 đang chờ xử lý, cơ sở vẫn đang giữ 500.000, chưa được ghi “đã hoàn”. Chỉ sau giao dịch hoàn được thực hiện và đối soát mới ghi thu thuần `500.000 - 500.000 = 0`. Nếu dữ kiện phí hủy không được cung cấp, kết quả đúng là chờ xác định, không tự áp dụng công thức hoàn toàn bộ.

## 7. Phân quyền và dấu vết kiểm toán

### 7.1. Quyền theo nhiệm vụ, không theo khả năng nhìn thấy màn hình

| Vai trò giả lập | Quyền cần cho nhiệm vụ | Việc không tự thực hiện |
|---|---|---|
| Tiếp nhận | Đối chiếu định danh trong phạm vi được giao, liên kết hồ sơ, tiếp nhận chứng từ | Tự gộp hồ sơ, cam kết quyền lợi hoặc sửa chỉ định |
| Điều phối | Xem trạng thái cần thiết, giữ/xác nhận chỗ trong phạm vi, lập bàn giao | Sửa biên lai, phê duyệt ngoại lệ của chính mình, thay quyết định chuyên môn |
| Tài chính | Đối soát thu, phân bổ, theo dõi phần từng bên; lập hồ sơ điều chỉnh theo quyền | Tự xác nhận kết quả thực hiện hoặc tự quyết định ưu tiên chăm sóc |
| Đầu mối quyền lợi | Gửi/nhận thông tin trong phạm vi cho phép, ghi nguồn và điều kiện phản hồi | Biến ước tính thành cam kết vô điều kiện |
| Người có thẩm quyền ngoại lệ | Phát hành/thu hồi quyết định đúng phạm vi đã được tổ chức giả lập quy định | Xóa dữ liệu gốc để làm hồ sơ có vẻ đầy đủ |
| Đơn vị thực hiện | Nhận gói bàn giao đủ dùng, xác nhận tiếp nhận, phản hồi điều phối | Tự mở toàn bộ hồ sơ tài chính hoặc thay người khác đối soát thu |
| Kiểm toán | Đọc dấu vết theo quyền và phạm vi được giao | Sửa lịch sử tác nghiệp |

Hệ thống không nên cung cấp một nút chung “bỏ qua kiểm tra” cho mọi vai trò. Tách người nhập thông tin, người xác minh và người phê duyệt khi mô hình tổ chức yêu cầu; không cho phép đổi tài khoản để né phân tách trách nhiệm.

### 7.2. Ghi gì để truy vết được quyết định?

Các sự kiện cần được liên kết bằng mã đợt kiểm tra/yêu cầu, ví dụ:

- Ai xem hoặc thay đổi bằng chứng nhạy cảm, với vai trò và mục đích nào.
- Ai chuyển quyền lợi từ ước tính sang đã có phản hồi, nguồn và phiên bản nào.
- Ai đối soát/điều chỉnh phân bổ tiền, số cũ/số mới và chứng từ điều chỉnh.
- Ai phát hành, nhận hoặc thu hồi quyết định ngoại lệ.
- Ai tạo giữ chỗ, xác nhận/hết hạn/giải phóng, nguồn lực và thời điểm liên quan.
- Ai lập, thay thế hoặc tiếp nhận bản xác nhận và gói bàn giao.
- Các thao tác bị từ chối do thiếu quyền hoặc tham chiếu bản dữ liệu đã cũ.

Một bản ghi có thể mô tả ở mức nghiệp vụ như sau; đây không phải thông điệp FHIR:

```text
Event: HANDOFF_ACCEPTED
Actor: COORD-02, role=COORDINATOR, unit=U-01
RecordedAt: 2027-03-18T09:17:00+07:00
Subject: NB-1502
Request: ORD-1502/v2
Review: CHK-1502/v1
Appointment: AP-1502
AuthorityReference: EX-1502/v1
OpenTask: FIN-TASK-1502, owner=FIN-03
Receiver: U-02/STAFF-09
Outcome: accepted
CorrelationId: FLOW-1502
```

Giới hạn dữ liệu trong nhật ký: lưu tham chiếu cần thiết, không đổ toàn bộ giấy tờ, nội dung nhạy cảm hay thông tin thanh toán vào trường lý do tự do. Chỉnh sai bằng sự kiện hiệu chỉnh có liên kết, không xóa lịch sử để che lỗi. Nhật ký bảo mật và lịch sử phiên bản giải quyết hai câu hỏi khác nhau: ai đã truy cập/thao tác, và dữ liệu nào đã tạo nên bản xác nhận hiện tại.

FHIR R4 AuditEvent hướng tới ghi nhận sự kiện phục vụ kiểm toán, bao gồm tác nhân, thời điểm và kết quả; tài liệu cũng phân biệt AuditEvent với Provenance về nguồn gốc hình thành dữ liệu. Bài học dùng cách phân biệt đó, không coi việc có nhật ký là bằng chứng mọi thao tác đã hợp lệ. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html)

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Một cờ “đủ điều kiện” | Che khuất điều kiện nào chưa rõ; dễ biến tiền thành quyền quyết định chăm sóc | Trạng thái từng tuyến, bản xác nhận và quyết định đầu vào riêng |
| “Đã xác nhận BH” không có phạm vi | Người đọc tưởng bên trả bảo đảm mọi khoản | Ghi nội dung phản hồi, ngày, nhóm dịch vụ, điều kiện và giới hạn |
| Nhận ảnh chuyển khoản là ghi đủ tiền | Khoản chưa đối soát bị dùng như tiền thực thu | Tách khai báo, chờ đối soát, đã đối soát và đã phân bổ |
| Khoản thu của lượt được dùng cho nhiều yêu cầu | Đếm đôi tiền, sai phần NB còn cần xử lý | Theo dõi số thu và phân bổ riêng; mỗi điều chỉnh có chứng từ |
| Bảo hiểm chưa phản hồi thì gán toàn bộ cho NB | Sai trách nhiệm từng bên | Giữ trạng thái chưa rõ và chủ việc theo dõi, không tự chuyển nghĩa vụ |
| Ngoại lệ tài chính xóa hết cờ cảnh báo | Mất dấu nhầm hồ sơ hoặc chỉ định đã đổi | Ngoại lệ có phạm vi, hạn hiệu lực và không làm sai trạng thái gốc |
| Lịch có chỗ là cho rằng đã thực hiện | Sai kết quả, phí và báo cáo công suất | Phân biệt giữ chỗ, lịch xác nhận, bắt đầu và hoàn thành |
| Giữ chỗ hết hạn thì tự hoàn tiền | Nguồn lực và sổ tiền tác động sai sang nhau | Sự kiện riêng, kiểm tra căn cứ hủy/hoàn riêng |
| Ghi “đã báo bên thực hiện” | Không rõ ai đã nhận trách nhiệm | Có người nhận, thời điểm, kết quả bàn giao và việc còn mở |
| Sửa phản hồi/biên lai cũ để khớp số mới | Mất khả năng giải thích lịch sử | Phiên bản, quan hệ thay thế và điều chỉnh có dấu vết |

Khi làm rõ yêu cầu, nên hỏi theo điểm bàn giao: “Ai cung cấp quyết định này?”, “Quyết định cho đúng dịch vụ và phiên bản nào?”, “Số tiền là dự kiến, được xét duyệt hay thực thu?”, “Chứng từ đã nhận hay đã được xác minh?”, “Khi lịch đổi ngày, ai xác nhận lại phạm vi phản hồi?”. Các câu hỏi này cụ thể hơn việc hỏi chung “quy trình đã chuẩn chưa?”.

## Bài thực hành

Các bài dưới đây là **năm ca độc lập**, không cộng số tiền hoặc sự kiện giữa các bài. Toàn bộ chính sách và quyền hạn là giả lập; không bài nào yêu cầu suy ra quyết định chuyên môn.

### Bài 1 – Mô tả đúng sáu tuyến

**Đầu vào:** `NB-P1` đã được đối chiếu; `ENC-P1`; yêu cầu `ORD-P1/v2` hiện hành; giữ `H-P1` còn hiệu lực; chứng từ `D-P1/v1` đã xác minh hành chính. Phản hồi `ELR-P1/v1` chỉ xác nhận hiệu lực/nhóm dịch vụ, chưa quyết toán và chưa thu BH. Phí dự kiến 1.800.000 đồng, BH dự kiến 1.000.000, NB dự kiến 800.000; biên lai `R-P1` đã đối soát và phân bổ 500.000 cho NB. `EX-P1/v1` do `AUTH-P1` phát hành, còn hiệu lực và đúng v2, cho tiếp tục xếp lịch đồng thời việc `FIN-P1` do `FIN-01` phụ trách theo dõi phần tài chính, rà soát 09:30; chưa có lịch chính thức hoặc bằng chứng thực hiện.

Một đề xuất ghi: “Chưa thu đủ 800.000 nên chặn mọi thao tác và ghi không được thực hiện.”

**Đầu ra:** chỉ ra trạng thái bị gộp sai; lập sáu dòng kết luận có tham chiếu và một dòng việc mở; tính chênh lệch dự kiến; nêu thông tin bàn giao cho đơn vị nhận và thông tin cần giới hạn theo quyền. Không xác lập chính sách thu mới.

### Bài 2 – Phản hồi, thu và giữ chỗ hết hạn

**Đầu vào:** phí dự kiến của `ORD-P2/v1` là 2.000.000 đồng, BH dự kiến 1.400.000, NB dự kiến 600.000. NB khai đã chuyển 600.000, nhưng chỉ 400.000 được đối soát và phân bổ; 200.000 còn chờ đối soát. Có phản hồi về hiệu lực thẻ, chưa có kết quả quyết toán hay thu từ BH. Giữ chỗ đã hết hạn trước khi xác nhận; chưa có lịch chính thức. Không cung cấp quyết định về chăm sóc hay ngoại lệ.

**Đầu ra:** lập bảng dự kiến/đã đối soát/đang đối soát/chưa được bù; nêu trạng thái quyền lợi và giữ chỗ, việc chuyển đầu mối tài chính và điều phối; liệt kê ít nhất ba kết luận không được tự suy ra về BH, hoàn tiền và chăm sóc.

### Bài 3 – Yêu cầu thay phiên bản trước xác nhận

**Đầu vào:** `CHK-P3/v1` dựa trên `ORD-P3/v2`, `Q-P3/v1` và `EX-P3/v1`. Quyết định chỉ cho v2 và ngày 20/03/2027. Trước thao tác xác nhận lịch, nguồn có thẩm quyền thay yêu cầu thành `ORD-P3/v3` cho ngày 21/03/2027; nội dung dịch vụ không đổi. Chưa có phản hồi quyền lợi cho ngày mới, chưa biết bản giá có đổi không; chưa có lịch được xác nhận, chưa có quyết định hủy hoặc hoàn.

**Đầu ra:** lập bảng giữ nguyên/bản cần lập hoặc xác minh lại, các chủ trách nhiệm và tối thiểu ba sự kiện cần truy vết. Giải thích vì sao không dùng ngoại lệ cũ hoặc mặc định giá/tiền hoàn; nêu có thể nói “đã hủy lịch” hay chưa.

### Bài 4 – Hủy và hoàn là các sự kiện riêng

**Đầu vào:** `ORD-P4/v1` và lịch `AP-P4` chưa thực hiện. NB đã có một khoản thu đối soát 500.000 đồng; chưa thu BH. Tại T1, nguồn có thẩm quyền hủy yêu cầu; hệ thống xác nhận hủy lịch và giải phóng nguồn lực. Tại T2, vai trò tài chính xác định phí cuối bằng 0 cho cả NB/BH, không có phí hủy/phí phát sinh, phê duyệt yêu cầu hoàn toàn bộ 500.000; giao dịch hoàn chưa xảy ra. Tại T3, có giao dịch hoàn 500.000 đã được đối soát.

**Đầu ra:** lập bảng T1/T2/T3 cho trạng thái yêu cầu, lịch, căn cứ hoàn và số tiền còn giữ/thu thuần; nêu chủ trách nhiệm và dữ liệu không được xóa. Tại T1, nếu chưa có kết luận phí ở T2, có được mặc định khoản hoàn không? Nếu thông báo hoàn T3 gửi lại cùng mã giao dịch, số thu thuần là bao nhiêu?

### Bài 5 – Thiết kế bàn giao có giới hạn quyền và xử lý gửi lại

**Đầu vào:** `ORD-P5/v1` đúng hồ sơ, sáu tuyến đã được ghi trong `CHK-P5/v1`; lịch `AP-P5` đã xác nhận. Có việc tài chính `FIN-P5` do `FIN-05` nhận, hẹn rà soát 14:30. Gói `HO-P5/v1` gửi tới `U-05` bị mất phản hồi; chưa rõ đã tiếp nhận hay chưa. `COORD-05` theo dõi bàn giao; `STAFF-05` có quyền nhận, xem lịch và tóm tắt công việc mở, không có quyền sửa biên lai hoặc mở toàn bộ giấy tờ tài chính. Không thay đổi dịch vụ hoặc lịch trong thời gian gửi lại.

**Đầu ra:** thiết kế một mẫu bàn giao tối thiểu, một quy tắc gửi lại không trùng lịch/thu, bốn tiêu chí Given–When–Then và một mẫu sự kiện kiểm toán đủ người, thời điểm, đối tượng, hành động, kết quả. Bao gồm xử lý chưa nhận phản hồi, xác nhận nhận, yêu cầu vượt quyền và bảo vệ dữ liệu nhạy cảm.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án Bài 1

Đề xuất đã trộn tình trạng tiền với quyền xếp lịch và quyết định chăm sóc; đồng thời biến “NB dự kiến 800.000” thành nghĩa vụ đã chốt. Sáu dòng có thể ghi:

| Tuyến | Kết luận đúng |
|---|---|
| Định danh | Đã xác minh `NB-P1`, liên kết đúng `ENC-P1` |
| Yêu cầu/lịch/nguồn lực | `ORD-P1/v2` hiện hành, `H-P1` còn hiệu lực; chưa có lịch chính thức |
| Quyền lợi | Đã nhận `ELR-P1/v1` trong phạm vi phản hồi; chưa quyết toán, chưa thu BH |
| Chứng từ | `D-P1/v1` đã xác minh cho phạm vi hành chính, không thay quyết định chuyên môn |
| Tài chính | Phí dự kiến 1.800.000 = BH 1.000.000 + NB 800.000; NB đã bù 500.000 theo `R-P1`; NB dự kiến chưa bù 300.000 |
| Quyết định | `EX-P1/v1` đúng v2, còn hiệu lực; tiếp tục xếp lịch trong phạm vi, không ghi đủ tiền |

Việc mở: `FIN-P1`, chủ việc `FIN-01`, theo dõi 300.000 dự kiến, rà soát 09:30. Chênh lệch toàn bộ 1.300.000 gồm BH dự kiến 1.000.000 và NB 300.000, không phải toàn bộ NB phải nộp. Bàn giao mã hồ sơ/yêu cầu, lịch khi đã xác nhận, bản kiểm tra, phạm vi quyết định, nhãn công việc và người phụ trách; chỉ vai trò có quyền mới xem số tiền chi tiết/chứng từ. Bằng chứng tài chính và quyết định chăm sóc độc lập nên không có căn cứ cho nút chặn mọi thao tác.

### Đáp án Bài 2

| Chỉ tiêu | Kết quả |
|---|---:|
| Tổng phí dự kiến | 2.000.000 |
| BH dự kiến / BH thực thu | 1.400.000 / 0 |
| NB dự kiến | 600.000 |
| NB khai chuyển | 600.000 |
| NB đã đối soát và phân bổ | 400.000 |
| NB còn chờ đối soát | 200.000 |
| NB dự kiến chưa bù bằng tiền đã đối soát | 200.000 |

Khoản 200.000 đang đối soát nằm trong chênh lệch 200.000, không cộng thành 400.000. Tổng phí trừ tiền đã đối soát là 1.600.000, gồm BH dự kiến 1.400.000 và NB 200.000 chưa được bù. Quyền lợi là đã có phản hồi **về hiệu lực**, không phải cam kết trả 1.400.000. Giữ chỗ `EXPIRED`; chưa có lịch chính thức. Giao tài chính kiểm tra 200.000 và phản hồi phạm vi quyền lợi; giao điều phối tìm chỗ hiện hành theo đầu vào có thẩm quyền. Không kết luận BH đã trả/từ chối; không tự hoàn 400.000 vì hết giữ; không yêu cầu NB nộp lại 200.000 khi chưa làm rõ; không tự hoãn hay từ chối chăm sóc. Các sự kiện có bằng chứng khác nhau nên không thay thế nhau.

### Đáp án Bài 3

| Nhóm dữ liệu | Xử lý và chủ trách nhiệm |
|---|---|
| `ORD-P3/v2`, `CHK-P3/v1`, `EX-P3/v1`, `Q-P3/v1` và phản hồi cũ | Giữ để tái dựng lịch sử; không dùng mặc định cho ngày mới |
| `ORD-P3/v3`, ngày 21/03/2027 | Ghi từ nguồn phát hành; điều phối kiểm tra lại ngày, giữ chỗ và nguồn lực |
| Quyền lợi cho ngày mới | Đầu mối quyền lợi nhận phản hồi theo phạm vi cần xác minh |
| Giá và phân bổ | Tài chính xác minh bản áp dụng; chưa tự đặt số mới hoặc mặc định bản cũ còn dùng được |
| Quyết định cho v3 và bản xác nhận thay thế | Vai trò có thẩm quyền làm rõ quyết định mới; sau khi có đầu vào đủ dùng, điều phối lập bản kiểm tra mới, liên kết lý do và bản cũ |

Bản kiểm tra cũ không còn đủ căn cứ cho lần xác nhận ngày mới; việc rà soát không đồng nghĩa tự hủy dịch vụ.

Ghi ít nhất: nhận phiên bản v3 kèm nguồn/thời điểm; đánh dấu bản kiểm tra cần rà soát do đổi ngày; giao việc từng đầu mối; sau đó ghi nhận phản hồi/phiên bản mới và lần xác nhận nếu có. Không tự mở rộng `EX-P3/v1` ngoài v2/ngày cũ. Không có dữ kiện để mặc định giá mới, số phải thu hoặc hoàn; đổi ngày chưa phải hủy. Chưa có lịch chính thức và sự kiện hủy nên không thể nói “đã hủy lịch”; cũng không suy ra quyết định chăm sóc.

### Đáp án Bài 4

| Mốc | Yêu cầu/lịch | Căn cứ và trạng thái hoàn | Tiền còn giữ/thu thuần từ chuỗi đã đối soát |
|---|---|---|---:|
| T1 | Đã hủy từ nguồn có thẩm quyền; `AP-P4` đã hủy, nguồn lực giải phóng | Chưa xác định khoản hoàn vì chưa có kết luận phí T2 | 500.000 |
| T2 | Giữ nguyên dấu vết hủy | Phí cuối NB 0, BH 0; yêu cầu hoàn 500.000 đã duyệt, chưa thực hiện hoàn | 500.000 |
| T3 | Giữ nguyên dấu vết hủy | Giao dịch hoàn 500.000 đã thực hiện và đối soát | 0 |

T1 có thể nói “đã hủy lịch”; T2 mới nói “đã xác định và duyệt khoản hoàn”; T3 mới nói “đã hoàn tiền”. Điều phối quản lý lịch/nguồn lực, nguồn phát hành quản lý hủy yêu cầu, tài chính có quyền xác định phí và thực hiện/đối soát hoàn theo phân công giả lập. Không xóa biên lai gốc, yêu cầu/lịch, quyết định hủy, chứng từ điều chỉnh, yêu cầu hoàn hay nhật ký. T1 chưa được mặc định hoàn toàn bộ. T3 thu thuần `500.000 - 500.000 = 0`; gửi lại cùng giao dịch không tạo lần hoàn thứ hai. Phí cuối và dòng tiền là hai trục khác nhau nên T2 phí bằng 0 nhưng vẫn còn giữ tiền.

### Đáp án Bài 5

Mẫu tối thiểu: `HO-P5/v1`; tham chiếu hồ sơ trong `CHK-P5/v1`; `ORD-P5/v1`, `AP-P5`; nguồn lực/thời gian lấy từ lịch hiện hành; `CHK-P5/v1` với tóm tắt sáu tuyến; `FIN-P5`, chủ việc `FIN-05`, rà soát 14:30; người giao `COORD-05`, đơn vị nhận `U-05`; trạng thái `AWAITING_ACK`, người nhận/thời điểm để trống khi chưa có bằng chứng. Không sao chép giấy tờ tài chính. Những giá trị lịch chưa được đề cho không tự bịa, phải lấy từ bản lịch đã tham chiếu.

Quy tắc gửi lại: cùng khóa nghiệp vụ `HO-P5/v1` và cùng nội dung nhận cùng kết quả tiếp nhận; không tạo `AP`, khoản thu hay việc tài chính mới. Nếu nội dung thay đổi phải tạo phiên bản bàn giao mới và đánh dấu quan hệ thay thế, không giả là lần gửi lại cũ.

Bốn tiêu chí:

1. **Given** đã gửi nhưng mất phản hồi; **When** tra cứu/gửi lại cùng khóa; **Then** giữ chờ xác nhận cho tới khi có bằng chứng, không đánh dấu đã nhận chỉ dựa trên gửi thành công.
2. **Given** `STAFF-05` được phép nhận; **When** xác nhận nhận đúng v1; **Then** lưu người/thời điểm, đóng việc bàn giao nhưng `FIN-P5` vẫn mở.
3. **Given** cùng xác nhận nhận được gửi lại; **When** xử lý lần nữa; **Then** trả trạng thái đã nhận, không tạo thêm lịch, khoản thu hoặc lần nhận nghiệp vụ.
4. **Given** `STAFF-05` không có quyền chi tiết tài chính; **When** mở giấy tờ hoặc sửa biên lai; **Then** từ chối, không đổi dữ liệu và ghi sự kiện kiểm soát truy cập theo quyền.

Sự kiện mẫu giả lập tại lúc nhận: `action=HANDOFF_ACCEPTED; actor=STAFF-05; role=RECEIVER; at=2027-03-22T14:10:00+07:00; request=ORD-P5/v1; appointment=AP-P5; handoff=HO-P5/v1; outcome=accepted; correlation=FLOW-P5`. Đây là thời điểm minh họa do người làm đặt cho đáp án, không phải dữ kiện thực tế. Nhật ký chỉ giữ tham chiếu và kết quả cần thiết, không chép nội dung giấy tờ. Nhờ tách xác nhận giao nhận với sổ tiền, mất phản hồi không biến thành thu hoặc đặt lịch lặp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phản hồi quyền lợi hợp lệ cho ngày dịch vụ vẫn chưa chứng minh BH đã chuyển tiền?
2. Giữ chỗ hết hạn khác gì lịch đã hủy và người bệnh không đến?
3. Tại sao hồ sơ trùng tên không đủ căn cứ chuyển biên lai sang hồ sơ khác?
4. Một quyết định ngoại lệ tài chính còn hiệu lực có làm trạng thái chứng từ chưa xác minh thành đã xác minh không? Vì sao?
5. Khi đổi ngày dịch vụ nhưng mã dịch vụ không đổi, phải kiểm tra lại những phạm vi nào?
6. Hai đơn vị cùng có nhật ký cho một bàn giao có nhất thiết là tạo hai lịch hoặc thu tiền hai lần không?
7. “Đã gửi thông báo” thiếu bằng chứng gì để kết luận bàn giao hoàn tất?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Phản hồi quyền lợi nói về hiệu lực, phạm vi và điều kiện được trả theo nội dung nguồn phản hồi; chuyển tiền là một sự kiện riêng cần giao dịch được đối soát. Ngay cả kết quả quyết toán cũng chưa chứng minh đã thực thu.
2. Hết giữ chỗ chỉ chấm dứt quyền giữ tạm nguồn lực. Hủy lịch cần sự kiện thay đổi lịch; không đến cần bằng chứng theo quy trình tương ứng. Không được đổi trạng thái yêu cầu hay hoàn tiền chỉ từ hết giữ.
3. Trùng tên chưa chứng minh hai hồ sơ cùng người, và khoản thu có đối tượng/phân bổ riêng. Cần đầu mối quản trị hồ sơ xác minh và vai trò tài chính xử lý đúng quyền, có dấu vết, thay vì đổi liên kết ngầm.
4. Không. Ngoại lệ chỉ tác động hành động trong phạm vi được phát hành; tình trạng bằng chứng vẫn phải trung thực. Nếu cho ngoại lệ xóa mọi cờ thì sẽ mất thông tin định danh, chứng từ hoặc quyền lợi đang mở.
5. Kiểm tra lại giữ chỗ/nguồn lực, ngày áp dụng quyền lợi/bảo lãnh, phiên bản giá và phân bổ, chứng từ có thời hạn, cùng phạm vi quyết định đầu vào. Chỉ rà soát phần bị ảnh hưởng, giữ bản cũ và chưa mặc định mọi phản hồi còn dùng được.
6. Không. Nhiều tác nhân có thể ghi các góc nhìn kiểm toán của cùng sự kiện; phải nối bằng mã liên kết. Trùng giao dịch nghiệp vụ là tạo thêm lịch/thu không có căn cứ, còn nhiều bản ghi kiểm toán không tự thay đổi số giao dịch.
7. Thiếu bằng chứng bên nhận có quyền đã tiếp nhận đúng phiên bản: người/đơn vị nhận, thời điểm và kết quả. Trước đó cần giữ việc bàn giao mở với người theo dõi để không đánh rơi trách nhiệm.

</details>

## Checklist nghiệm thu

- [ ] Liên kết đúng hồ sơ, lượt nếu có, yêu cầu và phiên bản; không tự gộp hồ sơ nghi trùng.
- [ ] Ghi đủ sáu tuyến bằng chứng, trạng thái chưa rõ và nguồn xác minh; không dùng một cờ chung “được chăm sóc”.
- [ ] Phản hồi quyền lợi nêu ngày, nhóm dịch vụ, nguồn và phạm vi; không hiển thị ước tính thành BH đã trả.
- [ ] Tổng phí dự kiến bằng tổng phần các bên theo cùng phiên bản; phân biệt số dự kiến, quyết toán và thực thu.
- [ ] Khoản đã thu/phân bổ, chờ đối soát và khoản hoàn có mã riêng; gửi lại cùng giao dịch không bị đếm đôi.
- [ ] Giữ chỗ có nguồn lực, giờ dùng, hạn giữ; xác nhận muộn hoặc tranh chỗ không tạo hai lịch cho một đơn vị công suất.
- [ ] Quyết định đầu vào còn đúng phiên bản, ngày và phạm vi; không tự mở rộng ngoại lệ hoặc gắn tiền với trì hoãn chăm sóc.
- [ ] Đổi yêu cầu, ngày hoặc bằng chứng làm rà soát lại phần liên quan; giữ được bản cũ và lý do thay thế.
- [ ] Hủy yêu cầu, hủy lịch, xác định khoản hoàn và hoàn đã đối soát là sự kiện riêng, không xóa biên lai.
- [ ] Bàn giao có bản dữ liệu, người giao/nhận, xác nhận nhận; mọi việc còn mở có chủ trách nhiệm và mốc rà soát.
- [ ] Quyền xem/sửa tách theo nhiệm vụ; bản hiển thị tối thiểu không làm lộ chứng từ hay chi tiết tiền ngoài quyền.
- [ ] Dấu vết ghi tác nhân, thời điểm, đối tượng, phiên bản, kết quả và mã liên kết; hiệu chỉnh không xóa lịch sử.

## Ghi nhớ

**Điểm cốt lõi:** một bản xác nhận tốt không làm mọi ô thành “xanh”. Nó cho thấy bằng chứng nào đã rõ, điểm nào còn mở, ai chịu trách nhiệm, quyết định nào đã được người có thẩm quyền cung cấp và đúng phiên bản nào được bàn giao. Tiền, lịch, hồ sơ và chuyên môn liên quan với nhau nhưng không được dùng thay cho nhau.

## Tài liệu tham khảo

Các tài liệu dưới đây là nguồn mô hình thông tin chính thức đã được mở đối chiếu cho bài học. Dùng phiên bản **FHIR R4 4.0.1** để tránh trộn cách mô tả giữa các bản phát hành. Chúng không quy định chính sách thu, quyền trì hoãn chăm sóc hoặc hiệu lực pháp lý tại Việt Nam.

- [HL7 FHIR R4 – Appointment](https://hl7.org/fhir/R4/appointment.html): ranh giới lịch hẹn, nguồn lực và lượt tương tác thực tế.
- [HL7 FHIR R4 – CoverageEligibilityResponse](https://hl7.org/fhir/R4/coverageeligibilityresponse.html): nội dung phản hồi kiểm tra quyền lợi và khác biệt với phản hồi xét duyệt.
- [HL7 FHIR R4 – Consent](https://hl7.org/fhir/R4/consent.html): cách mô tả phạm vi hành động, người nhận, mục đích và thời gian của lựa chọn cho phép/hạn chế sử dụng dữ liệu.
- [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html): dữ liệu sự kiện kiểm toán và phân biệt với nguồn gốc hình thành bản dữ liệu.

