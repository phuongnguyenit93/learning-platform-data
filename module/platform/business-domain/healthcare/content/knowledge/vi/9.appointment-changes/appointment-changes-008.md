# Hủy lịch có tiền đặt trước và bàn giao yêu cầu hoàn tiền

> **Trọng tâm bài học:** Đặc tả hủy lịch có tiền đặt trước bằng hai tiến độ riêng: xử lý chỗ hẹn và xử lý từng dòng hoàn theo nguồn thu, bên nộp và bằng chứng. **Nguyên tắc cốt lõi:** Bàn giao chỉ đổi người chịu trách nhiệm khi có xác nhận nhận việc; tiền còn chờ hoặc chưa rõ kết quả phải tiếp tục được giữ để ngăn hoàn lặp, không được coi là đã trả hay đã thất bại.

## Mục tiêu học tập

- Phân biệt tác động của việc hủy lịch lên hồ sơ người bệnh, lượt khám, chỉ định, kết quả và khoản thu.
- Lập gói bàn giao có nguồn thu, bên nhận, căn cứ duyệt, người nhận việc và mốc kiểm tra tiếp.
- Tính `A = T - U - F - H` theo từng khoản thu và kiểm chứng bất biến khi giữ tiền, chi thành công hoặc nhận sự kiện lặp.
- Thiết kế tiêu chí chấp nhận cho hai bên nộp tiền, kết quả chưa rõ, bàn giao lỗi và chứng từ không khớp.
- Kiểm tra quyền thao tác, quyền xem thông tin và điều kiện đóng hồ sơ mà không gộp trạng thái lịch với trạng thái hoàn tiền.

## 1. Hủy một chỗ hẹn không đồng nghĩa đã hoàn tiền

Trong vận hành cơ sở y tế, một yêu cầu “hủy lịch giúp tôi” có thể tạo ra hai kết quả ở hai thời điểm khác nhau:

- Lịch hẹn được hủy đúng thẩm quyền, chỗ hẹn được giải phóng theo quy tắc tài nguyên.
- Khoản tiền đặt trước được xác minh, xét duyệt, thực hiện hoàn và đối soát qua một hồ sơ tài chính riêng.

Không dùng một nút “Hủy và hoàn tất” để che khuất khoảng cách này. Lịch có thể đã hủy trong khi yêu cầu hoàn đang thiếu chứng từ; yêu cầu hoàn có thể đã được duyệt nhưng chưa chi; một lần chi có thể chưa rõ kết quả dù màn hình đã hết thời gian chờ. BA cần mô tả riêng từng sự kiện, bằng chứng và người chịu trách nhiệm tiếp theo.

> **Phạm vi:** Bài học thuộc phân tích nghiệp vụ y tế, tập trung vào hủy lịch và bàn giao khoản đặt trước. Mọi người, mã, số tiền, thời hạn và điều kiện hoàn trong bài đều là giả lập. Đây không phải quy định hoàn tiền của một cơ sở thực tế, không phải tư vấn luật, thuế hoặc bảo hiểm, không hướng dẫn chẩn đoán hay điều trị và không thực hiện chuyển tiền thật.

Sau khi học, người học cần phân biệt được việc hủy lịch với việc hủy dịch vụ, lập được bộ hồ sơ bàn giao có người nhận, chỉ ra đúng nguồn tiền và bên đã nộp, đồng thời đặc tả cách ngăn hoàn lặp khi nhiều bộ phận cùng xử lý hoặc kết quả giao dịch chưa rõ.

## 2. Xác định đúng đối tượng trước khi đổi trạng thái

### 2.1. Các đối tượng không được dùng thay nhau

| Đối tượng | Ý nghĩa trong bài | Khi hủy lịch phải làm gì? |
|---|---|---|
| Hồ sơ người bệnh | Danh tính người sử dụng dịch vụ | Giữ nguyên hồ sơ và liên kết lịch sử; không xóa vì hủy lịch |
| Lịch hẹn | Cam kết sử dụng thời gian, phòng, nhân sự hoặc thiết bị cho một lần hẹn | Xác định đúng mã, cơ sở, thời điểm, phiên bản và phạm vi cần hủy |
| Lượt khám | Bản ghi vận hành của lần tiếp nhận/thực hiện | Kiểm tra có tồn tại, đã bắt đầu hay chưa; không suy ra “chưa sử dụng” chỉ từ trạng thái lịch |
| Chỉ định/yêu cầu dịch vụ | Công việc được yêu cầu thực hiện | Kiểm tra từng dòng; hủy lịch không tự hủy mọi chỉ định liên quan |
| Kết quả | Sản phẩm đã hình thành từ quá trình thực hiện | Không xóa, sửa hoặc che kết quả để hợp thức hóa hoàn tiền |
| Khoản thu đặt trước | Tiền đã được ghi nhận theo một giao dịch thu cụ thể | Xác minh đã thu thành công, chủ thể nộp, phương thức, phân bổ và phần còn có thể hoàn |
| Yêu cầu hoàn | Hồ sơ đề nghị xử lý tiền, có thể gồm nhiều dòng theo khoản thu | Theo dõi độc lập với lịch; có trạng thái, người phụ trách và lịch sử riêng |
| Lần thực hiện hoàn | Một lần gửi/ghi nhận thao tác chi cho một dòng hoàn | Có mã tham chiếu, kết quả và cơ chế truy vấn; không đồng nhất với quyết định duyệt |

HL7 FHIR R4 mô tả `Appointment` là một cuộc hẹn có thời gian, có thể dẫn tới một hoặc nhiều `Encounter`. Tài liệu cũng phân biệt tính hành chính của lịch hẹn với lượt thực hiện. Cách phân biệt này giúp tránh suy luận rằng đổi một trường lịch hẹn sẽ đóng toàn bộ hồ sơ nghiệp vụ. [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html).

### 2.2. Ba danh tính phải tách riêng

Trong hồ sơ hoàn tiền cần nhận diện ít nhất:

1. **Người bệnh:** người được đặt lịch sử dụng dịch vụ.
2. **Người yêu cầu:** người gửi yêu cầu hủy hoặc theo dõi tiến độ, được kiểm tra quyền đại diện theo quy trình cơ sở.
3. **Bên đã nộp tiền:** người/tổ chức gắn với khoản thu gốc, không mặc nhiên là hai chủ thể trên.

Ví dụ, người bệnh `NB-G008` được mẹ thanh toán một phần và doanh nghiệp thanh toán phần còn lại. Một yêu cầu hủy hợp lệ của người bệnh không tự cho phép trả cả hai khoản vào tài khoản cá nhân của người bệnh. Quyền hủy lịch, quyền nhận thông tin và quyền nhận tiền là ba quyền khác nhau.

Bài này dùng điều kiện giả lập: hoàn theo từng khoản thu về đúng bên đã nộp và tuyến nhận đã xác minh, ưu tiên tuyến hoàn gốc nếu phương thức hỗ trợ. Nếu tuyến gốc không dùng được, tạm giữ dòng hoàn để xác minh ngoại lệ và duyệt lại; không sửa số tài khoản theo tin nhắn rồi tiếp tục lần chi đang chạy. Điều kiện áp dụng ở cơ sở thực tế phải được người có thẩm quyền xác nhận, không suy ra từ ví dụ này.

### 2.3. “Có đặt trước” chưa chắc là “có tiền sẵn để hoàn”

Phải phân biệt khoản thu đã xác nhận với giao dịch đang chờ, thất bại hoặc chỉ giữ hạn mức. Một ảnh chụp thông báo chuyển tiền không thay thế được trạng thái xác nhận trong nguồn thu mà cơ sở đã thống nhất sử dụng.

| Tình trạng khoản thu | Xử lý vận hành giả lập |
|---|---|
| Đã thu thành công, còn số dư chưa phân bổ | Có thể đưa vào kiểm tra điều kiện hoàn |
| Đang chờ xác nhận thu | Theo dõi giao dịch thu; không phát sinh chi hoàn như thể đã nhận tiền |
| Chỉ giữ hạn mức, chưa ghi nhận thu | Chuyển đúng luồng giải tỏa/huỷ giữ của phương thức đó nếu có; không gắn nhãn “đã hoàn tiền đã thu” |
| Đã phân bổ một phần cho dịch vụ được xác nhận | Tách phần đã sử dụng và phần còn lại; cần căn cứ phê duyệt số được hoàn |
| Có yêu cầu hoàn khác đang xử lý | Trừ phần đã dành cho yêu cầu đó trước khi xác nhận số còn khả dụng |
| Bị tranh chấp hoặc phát hiện đảo giao dịch thu | Tạm giữ xử lý tài chính, xác minh qua đầu mối có thẩm quyền; không tự tạo thêm khoản chi |

Sự phân biệt giữa hủy thanh toán chưa hoàn tất và hoàn thanh toán đã thành công cũng xuất hiện trong tài liệu nhà cung cấp thanh toán. Đây là ví dụ kỹ thuật theo nhà cung cấp, không phải quy tắc chung cho mọi cơ sở y tế. [Stripe: Refund and cancel payments](https://docs.stripe.com/refunds).

## 3. Điều kiện tiếp nhận và ranh giới hủy lịch

### 3.1. Bộ kiểm tra trước khi xác nhận hủy

Bộ phận lịch hẹn kiểm tra theo một ảnh chụp trạng thái có phiên bản, không chỉ theo màn hình đã mở từ trước:

- Mã lịch và người bệnh khớp, đúng chi nhánh, đúng lần hẹn; người yêu cầu có quyền phù hợp.
- Lịch chưa bị hủy bởi yêu cầu khác. Nếu đã hủy, trả kết quả hiện có và nối vào hồ sơ đang theo dõi, không tạo một lần hủy mới.
- Trạng thái tiếp nhận, lượt khám và từng dịch vụ liên quan đã được kiểm tra. “Chưa đến giờ hẹn” không phải bằng chứng đủ rằng chưa phát sinh hoạt động.
- Khoản đặt trước thực sự thuộc phạm vi lịch đang hủy. Một khoản thu dùng chung nhiều lần hẹn cần bảng phân bổ, không lấy toàn bộ biên lai để hoàn.
- Có lý do hủy ở mức vận hành cần thiết, thời điểm yêu cầu, kênh tiếp nhận và phiên bản điều kiện áp dụng. Không thu thập thêm chi tiết sức khỏe không cần cho tác vụ này.
- Đã xác định việc giải phóng tài nguyên, xử lý nhắc lịch và thông báo cần thiết cho đúng người được nhận.

Nếu có cập nhật đồng thời, chẳng hạn nhân viên vừa mở lượt tiếp nhận trong lúc cổng người bệnh gửi hủy, hệ thống không ghi đè phiên bản mới bằng ảnh chụp cũ. Nó dừng bước tự động và yêu cầu đầu mối vận hành xác minh trạng thái hiện tại.

### 3.2. Nhánh thường và nhánh cần kiểm tra thủ công

**Nhánh thường trong bài:** lịch chưa thực hiện, không có lượt đang hoạt động, không có dịch vụ đã thực hiện; khoản đặt trước đã thu thành công; điều kiện giả lập cho phép hoàn toàn bộ phần chưa sử dụng. Có thể xác nhận hủy lịch và lập yêu cầu hoàn mà không đợi tài chính chi xong.

**Nhánh đã có hoạt động:** nếu đã có lượt khám, chỉ định đang thực hiện, dịch vụ đã thu tiền/đã thực hiện hoặc kết quả đã tạo, không dùng lệnh hủy lịch để đảo cả chuỗi. Tách phần lịch tương lai khỏi dịch vụ phát sinh, chuyển đơn vị phụ trách xác nhận tình trạng và chuyển tài chính xác minh phân bổ. Việc có được hoàn phần nào do điều kiện vận hành đã được phê duyệt quyết định; bài không phán định nghĩa vụ thanh toán của người bệnh hay bên bảo hiểm.

Với lịch bị tạo trùng, chỉ hủy bản ghi được xác nhận là trùng. Lịch được giữ lại vẫn giữ chỗ và liên kết khoản thu theo phân bổ đã kiểm tra. Không tự động chuyển tiền đặt trước sang lịch còn lại chỉ vì chúng có cùng người bệnh, cùng số điện thoại hoặc cùng ngày.

## 4. Bốn trục trạng thái độc lập

Không dùng một trường `status = done` cho mọi khâu. Mô hình dưới đây là thiết kế nghiệp vụ nội bộ giả lập, không phải danh sách mã FHIR chuẩn.

| Trục | Trạng thái gợi ý | Điều được khẳng định |
|---|---|---|
| Hủy lịch | `BOOKED → CANCEL_REQUESTED → CANCELLED`, hoặc `NEEDS_REVIEW` | Chỗ hẹn có còn hiệu lực hay đang chờ xử lý; không nói tiền đã trả |
| Duyệt yêu cầu hoàn | `DRAFT → SUBMITTED → UNDER_REVIEW → APPROVED / REJECTED / NEEDS_INFO` | Số tiền, nguồn tiền và tuyến nhận đã được chấp thuận hay chưa |
| Thực hiện hoàn, theo từng dòng | `NOT_SENT → SUBMITTED → PENDING / OUTCOME_UNKNOWN → SUCCEEDED / FAILED_CONFIRMED` | Mức độ chắc chắn về lần chi; `APPROVED` không có nghĩa `SUCCEEDED` |
| Đối soát hoàn | `NOT_READY → AWAITING_MATCH → MATCHED / DISCREPANCY` | Dữ liệu hoàn và chứng từ/nguồn thanh toán có khớp không; không phải một lần chi mới |

Lý do hủy, lý do từ chối duyệt và lý do thất bại chi phải tách thành các trường riêng. Không ghi mọi thứ vào một ô ghi chú khó lọc.

Một yêu cầu nhiều dòng có thể có tổng hợp `PARTIALLY_COMPLETED`: dòng thứ nhất đã hoàn, dòng thứ hai chưa rõ kết quả. Giao diện phải thể hiện số tiền tương ứng từng trạng thái, không gom thành “đã hoàn một phần” mà giấu phần còn đang bị giữ.

**Các kết thúc không tương đương:**

- `CANCELLED + NEEDS_INFO`: hủy lịch đã xong, hồ sơ hoàn còn thiếu thông tin và còn người theo dõi.
- `CANCELLED + REJECTED`: lịch vẫn hủy, quyết định không hoàn có căn cứ và lịch sử; không hiển thị “đã hoàn”.
- `CANCELLED + APPROVED + OUTCOME_UNKNOWN`: đã duyệt, chưa biết kết quả lần chi; tuyệt đối không cho chi một lần khác để “chắc ăn”.
- `CANCELLED + SUCCEEDED + DISCREPANCY`: đã có bằng chứng chi thành công nhưng đối soát lệch; mở xử lý chênh lệch, không tạo hoàn thay thế.
- Chỉ khi mọi dòng cần hoàn đã có kết quả và đối soát phù hợp, các ngoại lệ đã giải quyết, mới đóng hồ sơ hoàn là hoàn tất.

## 5. Bàn giao là chuyển trách nhiệm có xác nhận

### 5.1. Luồng nghiệp vụ tổng thể

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu hủy"] --> B{"Đúng lịch, đúng quyền và trạng thái?"}
    B -->|Chưa đủ| C["Giữ yêu cầu, xác minh và chỉ định người theo dõi"]
    B -->|Đủ điều kiện| D["Xác nhận hủy lịch và xử lý chỗ hẹn"]
    D --> E["Xác minh khoản thu, phân bổ và bên đã nộp"]
    E --> F{"Đủ căn cứ lập dòng hoàn?"}
    F -->|Chưa| G["Tạo hồ sơ chờ bổ sung, có hạn kiểm tra tiếp"]
    F -->|Đủ| H["Lập yêu cầu, giữ số tiền khả dụng và gửi tài chính"]
    H --> I["Tài chính nhận việc có xác nhận"]
    I --> J{"Xét duyệt"}
    J -->|Bổ sung hoặc từ chối| K["Ghi lý do, trả đúng đầu mối và cập nhật khoản giữ"]
    J -->|Duyệt| L["Đầu mối chi thực hiện trên mô phỏng"]
    L --> M{"Kết quả có chắc chắn?"}
    M -->|Chưa rõ| N["Giữ khoản tiền, tra soát lần hiện có"]
    N --> M
    M -->|Thất bại xác nhận| O["Xử lý thất bại trước khi cho phép lần mới"]
    M -->|Thành công| P["Đối soát theo từng khoản thu và tham chiếu"]
    P --> Q{"Khớp?"}
    Q -->|Không| R["Mở chênh lệch, không chi lặp"]
    Q -->|Có| S["Đóng hồ sơ hoàn, lưu vết và thông báo đúng quyền"]
```

Bước hủy lịch không được treo vô thời hạn chỉ vì tài chính chưa xử lý xong. Ngược lại, khi hủy đã thành công mà tạo hồ sơ hoàn lỗi, không được bỏ mất nghĩa vụ theo dõi. Cần hàng đợi ngoại lệ hoặc cơ chế bảo đảm sự kiện hủy được xử lý tiếp, có cảnh báo và đầu mối chịu trách nhiệm cho tới khi hồ sơ hoàn được tạo hoặc xác định không cần hoàn.

### 5.2. Gói thông tin tối thiểu gửi tài chính

| Nhóm dữ liệu | Nội dung bàn giao |
|---|---|
| Nhận diện yêu cầu | Mã yêu cầu hoàn, mã hủy lịch, cơ sở, thời điểm, mã liên kết xuyên các hệ thống |
| Phạm vi hủy | Mã và phiên bản lịch, trạng thái sau hủy, thời điểm có hiệu lực, lý do vận hành, lịch được giữ lại nếu là ca trùng |
| Căn cứ tình trạng | Liên kết lượt khám/chỉ định/dịch vụ liên quan, xác nhận phần chưa thực hiện và phần cần kiểm tra riêng |
| Nguồn tiền | Mã khoản thu/biên nhận, tiền tệ, số đã thu xác nhận, bên nộp và phương thức thu, mã giao dịch gốc |
| Phân bổ | Phần đã dùng, đã hoàn, đang giữ cho hồ sơ khác, còn khả dụng và phần đề nghị hoàn theo từng khoản thu |
| Quyết định áp dụng | Phiên bản điều kiện hoàn, căn cứ và người xác nhận; không chỉ ghi “theo quy định” |
| Bên nhận | Mã bên nộp đã xác minh, tuyến nhận được phép, dấu vết xác minh; chỉ hiển thị dữ liệu tài khoản ở mức cần thiết |
| Trách nhiệm | Người/bộ phận gửi, nơi nhận, người phụ trách hiện tại, thời hạn nhận việc và kiểm tra tiếp, mức ưu tiên vận hành |
| Bằng chứng | Tham chiếu chứng từ trong nơi lưu được phân quyền, không sao chép hồ sơ sức khỏe vào thư bàn giao |
| Kiểm soát lặp | Mã yêu cầu nghiệp vụ, dấu vết yêu cầu trùng, khoản giữ và trạng thái các lần chi đã tồn tại |

“Đã gửi email cho kế toán” không phải bằng chứng tài chính đã nhận trách nhiệm. Bàn giao chỉ chuyển chủ sở hữu khi nơi nhận đã xác nhận nhận việc. Nếu chưa nhận, bên gửi vẫn theo dõi hàng đợi; nếu bị trả bổ sung, hồ sơ phải nêu thiếu gì, ai bổ sung và khi nào kiểm tra lại. Đổi ca hoặc nghỉ phép phải chuyển đầu mối rõ ràng, không để một mã nhân viên không còn trực làm nơi giữ hồ sơ.

Có thể dùng `Task` để biểu diễn một việc có người phụ trách, thời gian và tiến độ nếu hệ thống tích hợp FHIR. `Task` theo dõi thực hiện công việc, không tự chứng minh một khoản tiền đã di chuyển. Các trạng thái hoàn và điều kiện chứng từ ở đây vẫn là thiết kế nội bộ cần đặc tả riêng. [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html).

### 5.3. Phân quyền theo trách nhiệm

| Vai trò giả lập | Được thực hiện | Không tự thực hiện |
|---|---|---|
| Nhân viên lịch hẹn | Xác minh quyền hủy, hủy đúng lịch, lập hồ sơ và theo dõi bàn giao | Tự duyệt số hoàn hoặc đánh dấu đã chi |
| Đơn vị dịch vụ/tiếp nhận | Xác nhận trạng thái thực hiện và phạm vi dịch vụ liên quan | Xóa kết quả hoặc thay bằng chứng tài chính |
| Nhân viên rà soát tài chính | Kiểm tra nguồn tiền, phân bổ, bên nộp, hồ sơ đang giữ | Đổi tuyến nhận và coi đó là quyết định đã duyệt |
| Người duyệt | Chấp thuận/từ chối từng dòng theo thẩm quyền, ghi căn cứ | Duyệt sửa ngầm một số tiền đã gửi chi |
| Người thực hiện chi | Thực hiện đúng dòng được duyệt, theo dõi mã giao dịch và kết quả | Tự tăng số tiền, đổi người nhận hoặc gửi lần mới khi lần trước chưa rõ |
| Người đối soát | Ghép chứng từ, ghi chênh lệch, xác nhận khớp | Tạo khoản hoàn để chữa chênh lệch chưa rõ nguyên nhân |
| Hỗ trợ người bệnh | Xem trạng thái cần thiết và hướng dẫn theo dõi | Xem toàn bộ tài khoản bên nộp khác hoặc công bố chi tiết hồ sơ không thuộc quyền |

Mức tách người lập, người duyệt, người chi và người đối soát là quyết định kiểm soát của cơ sở. Khi người phụ trách vắng mặt, dùng cơ chế ủy quyền được ghi nhận, không dùng chung tài khoản. Lịch sử cần lưu ai làm, vai trò nào, thay gì, lúc nào và theo quyết định nào.

## 6. Kiểm soát số tiền và ngăn hoàn lặp

### 6.1. Theo dõi hạn mức theo từng khoản thu

Với mỗi khoản thu, bài dùng các đại lượng giả lập sau, cùng tiền tệ và cùng phạm vi phân bổ:

- `T`: số tiền thu gốc đã được xác nhận, chưa có biến động đang tranh chấp.
- `U`: phần đã phân bổ cho các mục sử dụng hợp lệ, không nằm trong quỹ còn có thể hoàn của yêu cầu này.
- `F`: tổng tiền hoàn đã có bằng chứng thành công đáng tin cậy, kể cả khi còn chờ bước ghép đối soát.
- `H`: phần đang giữ cho những yêu cầu hoàn hoạt động; bao gồm khoản đã gửi nhưng còn chờ hoặc chưa rõ kết quả.
- `A`: phần còn khả dụng để tiếp nhận một dòng hoàn mới.

```text
A = T - U - F - H
U + F + H <= T
Dòng hoàn mới chỉ được giữ khi: 0 < số đề nghị <= A
```

Đây là sổ kiểm soát nghiệp vụ giả lập, không phải mẫu hạch toán hay quy tắc kế toán. Bảng phân bổ phải tránh tính cùng một phần tiền vào cả `U` và `H`. Nếu khoản thu gốc bị điều chỉnh khiến công thức không còn thỏa, khóa việc giữ/chi mới và mở xử lý chênh lệch, không tự ép số dư về không để che sai lệch.

Việc đọc số khả dụng và giữ số tiền phải có hiệu lực như một thao tác thống nhất trên sổ nguồn. Hai người cùng nhìn thấy `A = 300.000 VND` không được cùng giữ mỗi người `300.000 VND`. Sau thao tác giữ thành công thứ nhất, thao tác thứ hai phải đọc lại và bị từ chối hoặc trả về hồ sơ hiện có.

Khi có bằng chứng chi thành công `x`, chuyển đúng `x` từ `H` sang `F` một lần. Không vừa giữ `x` trong `H` vừa cộng vào `F`. Khi hồ sơ bị từ chối trước khi gửi chi, có thể giải phóng khoản giữ theo quyết định được lưu. Khi đã gửi chi mà chưa rõ kết quả, không được giải phóng chỉ vì quá thời hạn chờ.

Trả hồ sơ để bổ sung không mặc nhiên giải phóng `H`: phải ghi rõ giữ tiếp hay giải phóng theo quy trình, điều kiện và người quyết định. Nếu giải phóng một phần chưa gửi, lần trình lại phải kiểm tra số khả dụng và giữ lại thành công trước khi duyệt/chi; phê duyệt cũ không thay thế kiểm tra số dư hiện tại. Với lần chi đang chờ hoặc chưa rõ, không được dùng thao tác trả hồ sơ hay từ chối duyệt để bỏ qua việc tra soát và mở lại hạn mức.

### 6.2. Chống lặp phải có nhiều lớp

1. **Lớp yêu cầu nghiệp vụ:** gửi lại cùng yêu cầu hủy/hoàn trả về cùng mã hồ sơ và trạng thái. Một lịch có thể gắn nhiều khoản thu, nhưng không tạo lại các dòng đã được xử lý chỉ vì người dùng bấm lại.
2. **Lớp số dư:** kiểm soát `A` theo khoản thu, không chỉ theo số lịch. Hoàn từng phần hợp lệ vẫn có thể tồn tại nhiều dòng với tổng không vượt hạn mức.
3. **Lớp lần chi:** mã lần chi và khóa chống thực hiện lặp gắn với một dòng đã duyệt cùng số tiền, tiền tệ, tuyến nhận và phiên bản. Gửi lại không sinh một khoản chi khác.
4. **Lớp sự kiện:** cùng một thông báo kết quả đến nhiều lần chỉ cập nhật một lần; sự kiện cũ không được đưa dòng `SUCCEEDED` trở về `PENDING`.
5. **Lớp đối soát:** một tham chiếu thành công chỉ được ghép vào đúng lần chi; một chênh lệch không tự sinh khoản hoàn bổ sung.

Không dùng duy nhất cặp `mã lịch + số tiền` làm khóa: hai khoản thu khác nguồn có thể cùng số tiền, còn một khoản thu có thể được hoàn từng phần ở các quyết định khác nhau. Cũng không đặt họ tên, số tài khoản hoặc định danh người bệnh vào khóa chống lặp.

Tài liệu Stripe minh họa cơ chế khóa idempotency cho việc gửi lại yêu cầu, đồng thời nêu điều kiện lưu khóa và so khớp tham số. Vì nhà cung cấp có thể chỉ giữ khóa trong một khoảng thời gian, cơ sở vẫn cần sổ kiểm soát lâu dài và kiểm tra kết quả trước khi gửi lại; không coi khóa bên ngoài là bảo đảm duy nhất. [Stripe API: Idempotent requests](https://docs.stripe.com/api/idempotent_requests).

### 6.3. Kết quả chưa rõ không phải thất bại

Nếu sau khi gửi, hệ thống hết thời gian chờ hoặc mất phản hồi:

- Lưu mã yêu cầu, mã lần chi, tham chiếu đã nhận được, thời điểm và trạng thái `OUTCOME_UNKNOWN`.
- Giữ nguyên phần tiền `H`, chỉ định người tra soát và thời điểm kiểm tra tiếp. Không tạo lần chi bằng tiền mặt hay kênh khác để thay thế khi chưa biết giao dịch gốc đã thành công chưa.
- Tra cứu lần hiện có qua nguồn được chấp thuận, tiếp nhận thông báo kết quả đã xác thực và ghép chứng từ theo quy trình.
- Chỉ chuyển thành công khi có bằng chứng đủ tin cậy. Chỉ kết luận thất bại khi có kết quả xác nhận phù hợp của tuyến thanh toán; việc không tìm thấy trên một màn hình hoặc hết thời gian nội bộ chưa đủ.
- Nếu cần thử lại, phân biệt gửi lại cùng thao tác theo cơ chế chống lặp còn hiệu lực với tạo một lần chi mới. Lần mới chỉ được phép sau khi xác minh lần cũ không còn khả năng chi, kiểm tra lại hạn mức và thẩm quyền.

Thông báo gửi đúng bên được quyền xem dòng đó có thể là: “Khoản hoàn thuộc hồ sơ của bạn đang được xác minh kết quả giao dịch; chưa thể xác nhận tiền đã về.” Người bệnh chỉ được quyền hủy lịch, chưa được cấp quyền xem tiền của bên nộp khác, nhận thông báo: “Lịch đã hủy. Yêu cầu xử lý khoản đặt trước đã được ghi nhận; thông tin tài chính chi tiết được cung cấp cho bên có quyền.” Không đưa ra lời hứa “sẽ nhận ngay” từ trạng thái được duyệt hoặc gửi thành công yêu cầu.

## 7. Sản phẩm mẫu: một lịch, hai bên đã nộp

### 7.1. Dữ kiện và điều kiện cố định

Cơ sở giả lập `CS-MINHHOA`, người bệnh `NB-G008`, lịch `LH-G008-A`. Lịch chưa tiếp nhận, chưa mở lượt thực hiện, chưa có chỉ định thực hiện hay kết quả. Người bệnh có quyền yêu cầu hủy; quyền này không bao gồm thay người nhận tiền của bên khác.

Điều kiện hoàn giả lập `HT-LH-v3` quy định cho đúng ca này: phần đặt trước đã thu xác nhận, chưa dùng và chưa dành cho yêu cầu khác được hoàn toàn bộ; không có phí hủy trong ví dụ. Đây không phải quy định áp dụng ngoài bài.

| Khoản thu | Bên đã nộp, đã xác minh | Tuyến thu/hoàn giả lập | T | U | F trước ca | H trước ca |
|---|---|---|---:|---:|---:|---:|
| `TH-G008-1` | Người mẹ `BN-01` | Thẻ gốc qua bộ mô phỏng, chỉ hiển thị đuôi `1111` | 600.000 | 0 | 0 | 0 |
| `TH-G008-2` | Doanh nghiệp `DN-02` | Tuyến nhận tổ chức đã xác minh, tham chiếu khoản thu gốc | 300.000 | 0 | 0 | 0 |
| **Tổng VND** | Hai bên nộp khác nhau | Không gom thành một tuyến nhận | **900.000** | **0** | **0** | **0** |

Không có tiền bảo hiểm thực thu trong ca này. Một thông tin dự kiến bên bảo hiểm có thể chịu chi phí không tạo thành khoản tiền đang giữ và không được cộng vào số hoàn. Bài không tính quyền lợi bảo hiểm.

### 7.2. Dòng xử lý và điểm bàn giao

1. **T0, tiếp nhận:** nhân viên xác minh `LH-G008-A`, quyền người yêu cầu và phiên bản lịch `7`. Hệ thống xác nhận không có hoạt động phát sinh trước khi đổi thành `CANCELLED`, phiên bản `8`. Chỗ hẹn được giải phóng theo quy tắc tài nguyên; nhắc lịch của đúng lịch này bị ngừng. Hồ sơ người bệnh vẫn tồn tại.
2. **T0 + 3 phút, lập hồ sơ:** tạo `YC-HOAN-G008`, gồm `D1 = 600.000 VND` từ `TH-G008-1` và `D2 = 300.000 VND` từ `TH-G008-2`. Mỗi dòng giữ riêng số tiền và bên nhận. Lưu căn cứ `HT-LH-v3` cùng các tham chiếu thu.
3. **T0 + 5 phút, nhận bàn giao:** hàng đợi tài chính xác nhận nhận việc, gán nhân viên phụ trách. Hạn nhận việc 15 phút và hạn kiểm tra tiếp 1 ngày làm việc là mục tiêu nội bộ giả lập, không phải thời hạn pháp lý hay cam kết tiền về. Nếu quá hạn mà chưa nhận, hồ sơ xuất hiện ở hàng đợi cảnh báo của bên gửi.
4. **T0 + 20 phút, duyệt:** người có thẩm quyền duyệt hai dòng với tổng `900.000 VND`, không đổi tuyến nhận. Mọi thay đổi số tiền hoặc bên nhận sau thời điểm này làm mất hiệu lực duyệt cho phần thay đổi; không được sửa ngầm hồ sơ đã duyệt.
5. **Thực hiện trên mô phỏng:** `D1` có kết quả thành công `600.000 VND`, còn chờ ghép chứng từ. `D2` đã gửi nhưng mất phản hồi, đặt `OUTCOME_UNKNOWN`; vẫn giữ `300.000 VND` và mở việc tra soát. Chưa được đóng hồ sơ `YC-HOAN-G008`.
6. **Yêu cầu lặp:** người bệnh bấm hoàn lại `900.000 VND`. Hệ thống trả `YC-HOAN-G008`, hiển thị trạng thái phù hợp quyền truy cập; không tạo dòng chi mới và không chuyển hai khoản sang tài khoản người bệnh.
7. **Có bằng chứng bổ sung:** bộ mô phỏng trả xác nhận `D2` đã thành công, đúng `300.000 VND`, đúng tham chiếu và tuyến nhận. Hệ thống chuyển phần giữ sang phần đã hoàn một lần. Người đối soát ghép cả hai dòng với chứng từ tương ứng.
8. **Đóng hồ sơ:** chỉ sau khi hai dòng khớp, không còn ngoại lệ mở, tổng đã hoàn là `900.000 VND`. Ghi người đối soát và thời điểm đóng; người yêu cầu được báo kết quả trong phạm vi được phép, không được xem thông tin tài khoản của doanh nghiệp.

Không có giao dịch tiền thật trong các bước trên. Kết quả và chứng từ là dữ liệu kiểm thử được tạo sẵn cho ca học tập.

### 7.3. Kiểm tra số dư qua các mốc

| Mốc | T tổng | U | F | H | A | Diễn giải |
|---|---:|---:|---:|---:|---:|---|
| Trước lập hồ sơ | 900.000 | 0 | 0 | 0 | 900.000 | Chưa dành tiền cho yêu cầu nào |
| Đã giữ cho hai dòng | 900.000 | 0 | 0 | 900.000 | 0 | Chưa có lần chi thành công |
| D1 thành công, D2 chưa rõ | 900.000 | 0 | 600.000 | 300.000 | 0 | Không còn phần nào để tạo hoàn mới |
| D2 thành công, chờ đối soát | 900.000 | 0 | 900.000 | 0 | 0 | Thành công chi không có nghĩa đã đối soát xong |
| Đối soát khớp và đóng | 900.000 | 0 | 900.000 | 0 | 0 | Chứng từ đã khớp; không phát sinh thêm chi |

Tính tổng để theo dõi ca là hữu ích nhưng kiểm soát vẫn phải chạy theo từng khoản thu. Không lấy phần khả dụng của doanh nghiệp để bù một yêu cầu hoàn vượt tiền người mẹ đã nộp.

**Sổ kiểm từng bên**, đơn vị VND; `T` giữ nguyên `600.000` cho `BN-01` và `300.000` cho `DN-02`, `U = 0` tại mọi mốc:

| Mốc | BN-01: F | BN-01: H | BN-01: A | DN-02: F | DN-02: H | DN-02: A |
|---|---:|---:|---:|---:|---:|---:|
| Trước lập hồ sơ | 0 | 0 | 600.000 | 0 | 0 | 300.000 |
| Đã giữ cho hai dòng | 0 | 600.000 | 0 | 0 | 300.000 | 0 |
| D1 thành công, D2 chưa rõ | 600.000 | 0 | 0 | 0 | 300.000 | 0 |
| Nhận lại yêu cầu hoặc sự kiện D1 trùng | 600.000 | 0 | 0 | 0 | 300.000 | 0 |
| D2 thành công và sau khi đối soát khớp | 600.000 | 0 | 0 | 300.000 | 0 | 0 |

Mỗi hàng đều thỏa `U + F + H + A = T` riêng từng bên; tổng hai bên tái lập đúng bảng tổng. Ca không phát sinh phí dịch vụ hay phí hủy: nghĩa vụ xử lý khoản đặt trước còn mở của cơ sở sau mốc D1 là `300.000 VND` với `DN-02`, không phải khoản người bệnh còn nợ. Phần bảo hiểm trong sổ này bằng `0`; không biến quyền lợi dự kiến thành tiền đã thu.

Tại mốc D1 thành công/D2 chưa rõ, tài chính có quyền thấy cả hai dòng; `BN-01` chỉ thấy dòng `600.000 VND` có xác nhận thành công, còn chờ đối soát; người đại diện được xác minh của `DN-02` chỉ thấy dòng `300.000 VND` đang tra soát. `NB-G008` trong ca chỉ có quyền hủy, không mặc nhiên xem số tiền, tài khoản hoặc tiến độ dòng của hai bên nộp. Đây là quy tắc truy cập giả lập của ca; cấp thêm quyền đại diện cần căn cứ riêng được lưu.

### 7.4. Tiêu chí chấp nhận cho ca

- Hủy đúng phiên bản lịch và không xóa hồ sơ người bệnh; nếu xuất hiện lượt đang hoạt động trước khi ghi, hệ thống chuyển kiểm tra thay vì ghi đè.
- Xem lịch đã hủy không được suy ra tiền đã hoàn. Màn hình và thông báo thể hiện độc lập hai tiến độ.
- Mỗi dòng hoàn truy ngược được về khoản thu, bên nộp, quyết định duyệt và tham chiếu lần chi.
- Hai nhân viên nhận cùng sự kiện hủy không tạo hai bộ giữ tiền hoặc hai hồ sơ hoàn cho cùng phần tiền.
- Khi `D2` chưa rõ kết quả, tổng `A = 0`; không cho chi thay thế. Quá hạn tra soát chỉ tạo cảnh báo, không tự đổi sang thất bại.
- Thông báo thành công `D1` lặp hai lần vẫn ghi `F = 600.000 VND` cho dòng đó, không thành `1.200.000 VND`.
- Chứng từ không khớp số tiền, tuyến nhận hoặc tham chiếu làm xuất hiện chênh lệch, không làm hồ sơ tự đóng.
- Nhân viên lịch hẹn không thể đánh dấu đã chi; người không được phép không xem được chứng từ hay tài khoản chi tiết của bên nộp khác.

### 7.5. Bộ nghiệm thu đầu-cuối và lý do thiết kế

Bộ đầu ra gồm lịch phiên bản `8`, hồ sơ `YC-HOAN-G008` có hai dòng, xác nhận nhận việc, quyết định duyệt, hai tham chiếu lần chi, nhật ký sự kiện và chứng từ đối soát giả lập. Bảng dưới là các phép kiểm trên dữ liệu được cung cấp sẵn, không phải lời gọi API hay lệnh thanh toán:

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| AC-01 | Lịch phiên bản 7 chưa có hoạt động; quyền hủy hợp lệ | Xác nhận hủy trên phiên bản hiện tại | Lịch thành `CANCELLED` phiên bản 8; giải phóng chỗ hẹn, dừng nhắc đúng lịch; giữ nguyên hồ sơ người bệnh |
| AC-02 | Hai khoản thu xác nhận lần lượt 600.000 và 300.000, chưa dùng/chưa giữ | Lập hồ sơ và gửi tài chính | Có đúng D1/D2 theo nguồn, đúng tuyến; H lần lượt 600.000/300.000; bên gửi giữ trách nhiệm tới khi nơi nhận xác nhận |
| AC-03 | D1 thành công; D2 `OUTCOME_UNKNOWN` | Người bệnh gửi lại đề nghị 900.000 hoặc hết hạn tra soát | Dùng lại hồ sơ cũ, không tạo chi mới; F/H/A từng bên đúng bảng; có người theo dõi và cảnh báo, không đổi D2 sang thất bại |
| AC-04 | Đã ghi sự kiện thành công D1 | Nhận lại sự kiện đó hoặc sự kiện chờ cũ | F của BN-01 vẫn 600.000, H vẫn 0; không lùi trạng thái hay tạo chứng từ chi thứ hai |
| AC-05 | D2 còn giữ 300.000 | Nhận xác nhận thành công đúng lần chi, số tiền và tuyến | H của DN-02 về 0, F lên 300.000 một lần; hồ sơ chưa đóng nếu còn thiếu ghép chứng từ |
| AC-06 | Cả hai lần chi thành công | Ghép chứng từ | Nếu khớp và hết ngoại lệ thì đóng; nếu chứng từ D2 chỉ ghi 290.000 thì mở chênh lệch 10.000, không tự chi thêm hay xóa bằng chứng thành công 300.000 |
| AC-07 | NB-G008 chỉ có quyền hủy lịch | Xem tiến độ hoặc yêu cầu đổi cả hai tuyến về mình | Hiển thị thông tin lịch và xác nhận đã ghi nhận yêu cầu; không lộ dòng của BN-01/DN-02 và không đổi bên nhận |

**Bốn điểm phân tích thiết kế:**

1. **Hai dòng theo nguồn thu thay vì một dòng 900.000:** giữ được bên nhận và trần số dư riêng; không bù sai tiền của doanh nghiệp sang người mẹ hay người bệnh.
2. **Bàn giao có xác nhận và đầu mối tiếp theo:** ngăn khoảng trống trách nhiệm nếu gửi lỗi hoặc chưa có ai nhận; hạn nội bộ tạo cảnh báo chứ không tạo kết luận tài chính.
3. **Khoản giữ tồn tại xuyên trạng thái chưa rõ:** bảo toàn hạn mức trong khi phản hồi bị mất; quá hạn không tạo tiền khả dụng mới và không cấp phép chi thay thế.
4. **Tách thành công, đối soát và quyền xem:** chứng từ lệch là việc cần xử lý, không phải lý do hoàn lần nữa; mỗi bên chỉ xem phần được phép thay vì toàn bộ hồ sơ có hai bên nộp.

Ngoại lệ chứng từ `290.000` ở AC-06 là một nhánh kiểm thử độc lập, không cộng vào ca kết thúc khớp `900.000`. Đầu mối đối soát ghi kỳ vọng `300.000`, thực tế chứng từ `290.000`, độ lệch `10.000`, nguồn bằng chứng và mốc tra soát; chưa được tự xác định nguyên nhân hoặc ghi giảm `F` khi chưa xác minh bản chất chênh lệch.

## 8. Các nhánh ngoại lệ cần đưa vào đặc tả

| Tình huống | Quyết định vận hành cần đặc tả | Dấu vết phải giữ |
|---|---|---|
| Hai kênh gửi hủy cùng một lúc | Một lần hủy hiệu lực; trả cùng kết quả cho yêu cầu lặp | Mã yêu cầu, phiên bản lịch và hồ sơ hoàn được dùng lại |
| Khoản thu gắn nhiều lịch hoặc dịch vụ | Tách phân bổ; chỉ xét phần thuộc phạm vi hủy và còn khả dụng | Bảng phân bổ trước/sau, người xác nhận và lý do |
| Người bệnh xin nhận thay bên đã nộp | Không đổi tuyến theo yêu cầu hủy; chuyển xác minh ngoại lệ riêng nếu quy trình cho phép | Nguồn yêu cầu, căn cứ đại diện và quyết định có thẩm quyền |
| Yêu cầu hoàn gửi tài chính lỗi sau khi lịch đã hủy | Giữ kết quả hủy, tạo việc ngoại lệ có người phụ trách để bàn giao lại | Sự kiện hủy, lỗi giao nhận, số lần xử lý lại, xác nhận nhận việc |
| Đã thu nhưng dịch vụ đã thực hiện một phần | Không hoàn toàn bộ biên lai theo trạng thái lịch; xác minh phần đã dùng và căn cứ hoàn phần còn lại | Trạng thái dịch vụ, phân bổ số tiền và phiên bản quyết định |
| Dòng chi thất bại được xác nhận | Lưu kết quả thất bại; xử lý khoản giữ theo quy trình rồi mới cho phép lần mới có liên kết | Bằng chứng không chi thành công, lần cũ và lần mới, kiểm tra lại hạn mức |
| Dòng chi còn chưa rõ | Giữ tiền và tra soát lần hiện có; không hoàn qua kênh khác | Tham chiếu, nguồn truy vấn, chủ sở hữu, hạn kiểm tra tiếp |
| Có thành công muộn sau phản hồi chờ | Kiểm tra xác thực, cập nhật đúng lần một lần; bỏ qua sự kiện trùng | Mã sự kiện, thời điểm xảy ra và thời điểm nhận |
| Đã chi thành công nhưng đối soát lệch | Giữ sự kiện chi; mở hồ sơ chênh lệch, không hoàn lần nữa | Chứng từ lệch, số kỳ vọng/thực tế và đầu mối xử lý |
| Gộp hồ sơ người bệnh trùng | Giữ mã khoản thu, bên nộp và lịch sử; chỉ cập nhật liên kết danh tính có phê duyệt | Mã hồ sơ trước/sau, quyết định gộp và liên kết giao dịch không đổi |
| Có kết quả đã phát hành hoặc được điều chỉnh | Không xóa kết quả theo lệnh hủy; giữ phiên bản, truy cập và lịch sử điều chỉnh ở quy trình riêng | Mã kết quả, chuỗi phiên bản và liên kết đến lượt/dịch vụ gốc |
| Người bệnh đặt lại sau khi đã hủy | Tạo/xác định lịch mới đúng quy trình; không tự khôi phục lịch cũ hay sử dụng khoản tiền đang hoàn | Liên kết lịch mới nếu có, quyết định thu/phân bổ riêng |

Ví dụ nhánh một phần, độc lập với ca mục 7: một khoản thu đã xác nhận `500.000 VND`, trong đó `100.000 VND` đã được xác nhận phân bổ hợp lệ, không có hoàn trước hoặc khoản giữ khác. Phần khả dụng là `400.000 VND`. Điều đó chỉ là trần số dư, chưa phải quyết định phải hoàn `400.000 VND`; số được duyệt vẫn cần điều kiện và bằng chứng tương ứng. Không cộng nhánh này vào tổng `900.000 VND` của ca chính.

## 9. Màn hình, thông báo và dấu vết vận hành

### 9.1. Hiển thị theo câu hỏi của từng bên

**Đối với lịch hẹn:** mã lịch, trạng thái hủy, thời điểm hiệu lực, phạm vi và mã hồ sơ hoàn nếu có. Không dùng màu xanh “hoàn tất” của lịch để đại diện tiến độ tài chính.

**Đối với bàn giao:** đang ở bộ phận nào, ai nhận việc, đã xác nhận nhận lúc nào, thiếu thông tin gì và mốc kiểm tra tiếp. Không cần hiển thị toàn bộ hồ sơ sức khỏe để tài chính biết một dịch vụ chưa thực hiện.

**Đối với tiền:** tổng đề nghị, tổng được duyệt, đã hoàn có bằng chứng, còn đang giữ/chờ và chênh lệch; từng dòng có nguồn thu, bên nộp và tham chiếu được che phù hợp. Tổng tiền phải có đơn vị `VND`, không trộn tiền tệ hoặc tự làm tròn để ghép chứng từ.

Thông báo giả lập nên nói đúng sự kiện:

- “Lịch LH-G008-A đã hủy. Hồ sơ hoàn YC-HOAN-G008 đã được chuyển tài chính, đang chờ xác nhận nhận việc.”
- “Hồ sơ đã được duyệt; chưa có xác nhận chi hoàn.”
- “Một phần đã có xác nhận hoàn thành công; phần còn lại đang được tra soát. Bộ phận phụ trách sẽ kiểm tra tiếp theo mốc đã ghi nhận.”

Không gửi số tài khoản, tên tổ chức nộp thay hay trạng thái của dòng không thuộc quyền người nhận vào thông báo chung. Nội dung chi tiết được mở qua kênh và tài khoản có phân quyền.

### 9.2. Nhật ký và kiểm soát chỉnh sửa

Nhật ký tối thiểu ghi mã sự kiện, đối tượng, phiên bản trước/sau, người/hệ thống thực hiện, vai trò, thời điểm, căn cứ, giá trị cũ/mới của thông tin quan trọng và mã liên kết nghiệp vụ. Thời điểm sự kiện xảy ra và thời điểm hệ thống nhận được cần phân biệt khi có phản hồi đến muộn.

Số tiền, tuyến nhận hoặc căn cứ thay đổi sau duyệt phải tạo phiên bản/điều chỉnh có thể truy vết và được duyệt lại theo phạm vi ảnh hưởng. Nếu lần chi đã gửi, không sửa tham số của lần đó; xử lý kết quả và quyết định tiếp theo qua hồ sơ liên kết. Không xóa một lần chi thất bại hoặc chưa rõ để làm lịch sử “sạch” hơn.

## Lỗi thường gặp và cách sửa

| Sai sót | Hậu quả | Cách sửa đặc tả |
|---|---|---|
| Hủy lịch là đánh dấu hoàn tiền xong | Người bệnh được báo sai, tài chính mất việc cần xử lý | Tách bốn trục trạng thái và điều kiện kết thúc |
| Chỉ lưu tên người bệnh làm người nhận | Tiền có thể trả nhầm người khi có người nộp thay | Truy nguyên từng khoản thu, kiểm tra bên nộp và tuyến nhận |
| Chặn tổng hoàn theo lịch thay vì theo khoản thu | Không kiểm soát được nhiều nguồn tiền hoặc khoản thu dùng chung | Giữ sổ phân bổ và hạn mức ở khoản thu, tổng hợp ở hồ sơ |
| Hết thời gian chờ là thất bại | Chi lại khi lần trước đã thành công nhưng phản hồi muộn | Có `OUTCOME_UNKNOWN`, giữ tiền và tra soát |
| Duyệt xong là đóng yêu cầu | Không ai theo dõi lần chi chờ hoặc chứng từ lệch | Giao chủ sở hữu tới khi có kết quả và đối soát |
| Gửi một bản tin là coi đã bàn giao | Hồ sơ rơi vào khoảng trống giữa hai bộ phận | Xác nhận nhận việc, trả bổ sung có lý do, cảnh báo quá hạn |
| Sửa kết quả/dịch vụ cho khớp số hoàn mong muốn | Mất tính toàn vẹn của nghiệp vụ y tế | Giữ lịch sử, xác nhận thực tế trước, dùng quy trình điều chỉnh riêng |
| Thấy thông báo thành công lặp là cộng tiền tiếp | Sổ hoàn bị nhân đôi, số dư sai | Khử lặp theo sự kiện/lần chi và chỉ chuyển khoản giữ một lần |

## Bài thực hành

Các bài độc lập, dùng dữ liệu giả lập VND; không cộng số tiền giữa các bài hoặc với ca mục 7. Chỉ lập bảng/quy tắc nghiệm thu, không chuyển tiền, kết nối hệ thống hay gọi API.

### Bài 1. Ranh giới quyền hủy và quyền nhận tiền

**Đầu vào:** lịch `LH-B1` của `NB-B1` chưa tiếp nhận, không có lượt/chỉ định/kết quả. Cha `BN-B1` nộp thành công `200.000`, chưa phân bổ/chưa hoàn/chưa giữ. `NB-B1` có quyền hủy nhưng không có ủy quyền tài chính; điều kiện giả lập cho hoàn phần chưa dùng về bên nộp gốc.

**Đầu ra:** lập bảng tác động lên lịch, hồ sơ người bệnh và khoản thu; xác định người nhận, trần khả dụng và thông báo cho người bệnh không lộ dữ liệu tài chính của cha. Nêu điều kiện cần trước khi khẳng định đã hoàn.

### Bài 2. Số dư và hai đề nghị đồng thời

**Đầu vào:** khoản `TH-B2` có `T = 800.000`, `U = 150.000`, `F = 200.000`, `H = 100.000`; các phần không trùng nhau, cùng tiền tệ. Hai nhân viên đồng thời đề nghị giữ thêm mỗi người `250.000` trên cùng khoản thu cho hai hồ sơ khác nhau. Giả định hồ sơ thứ nhất được giữ trước.

**Đầu ra:** tính A trước/sau thao tác thứ nhất, quyết định thao tác thứ hai và kiểm tra bất biến. Sau đó dòng giữ cũ `100.000` được xác nhận thành công: tính lại F/H/A, nêu kết quả nếu cùng sự kiện thành công được gửi lặp.

### Bài 3. Hủy thành công nhưng bàn giao lỗi

**Đầu vào:** `LH-B3` đã hủy phiên bản 4, khoản thu đủ điều kiện xét hoàn `400.000`. Hồ sơ `YC-B3` đã được tạo và giữ đủ `400.000`, nhưng nơi nhận tài chính chưa xác nhận do lỗi gửi. Mục tiêu nội bộ nhận việc là 15 phút; đã qua 20 phút. Nhân viên gửi sắp hết ca, yêu cầu hủy cùng mã được gửi lại.

**Đầu ra:** viết bảng 4 hàng gồm chủ sở hữu hiện tại, hành động khôi phục bàn giao, xử lý yêu cầu lặp và thông báo cho bên có quyền. Ghi mã liên kết, thời điểm, người nhận ca tiếp theo và điều kiện chuyển trách nhiệm; không làm tăng khoản giữ.

### Bài 4. Kết quả chưa rõ và yêu cầu đổi kênh

**Đầu vào:** `TH-B4`: `T = 500.000`, `U = F = 0`, `H = 500.000`. Dòng duyệt `D-B4` đã gửi trên mô phỏng với lần chi `CHI-B4-1`, bị mất phản hồi và mang `OUTCOME_UNKNOWN`. Bên nộp yêu cầu nhận tiền mặt ngay; sau đó dữ liệu kiểm thử trả thành công `500.000`, rồi lặp cùng sự kiện và gửi thêm trạng thái chờ cũ. Chưa có chứng từ ghép đối soát.

**Đầu ra:** mô tả quyết định ở từng mốc, F/H/A trước và sau xác nhận thành công, người chịu trách nhiệm và điều kiện đóng hồ sơ. Chỉ ra vì sao không đổi kênh hoặc lùi trạng thái khi nhận bản tin cũ.

### Bài 5. Thiết kế nghiệm thu hai bên nộp và chênh lệch

**Đầu vào:** `LH-B5` chưa thực hiện; hai khoản thu độc lập của người thân `BN-B5 = 450.000` và tổ chức `TC-B5 = 250.000`; `U = F = H = 0` ban đầu. Điều kiện giả lập hoàn toàn bộ về từng bên đã xác minh, không phí hủy. Hai dòng đã được giữ, duyệt và có bằng chứng thành công đúng số tiền. Chứng từ người thân khớp; chứng từ tổ chức cùng tham chiếu chỉ ghi `240.000`. Người bệnh chỉ có quyền hủy; không bên nộp nào có quyền xem dòng của bên còn lại.

**Đầu ra:** lập bộ ít nhất 4 tiêu chí Given–When–Then phủ nguồn tiền, bàn giao, chênh lệch và quyền xem; kèm bảng F/H/A từng bên sau thành công, số lệch cần tra soát và điều kiện được đóng. Không tự chọn nguyên nhân chênh lệch hay đề xuất chi bù.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Bảng tác động:

| Đối tượng | Kết quả cần đặc tả |
|---|---|
| Lịch LH-B1 | Chuyển hủy khi kiểm tra quyền và trạng thái hiện tại đạt; xử lý chỗ hẹn và nhắc lịch riêng |
| Hồ sơ NB-B1 | Giữ nguyên danh tính và lịch sử, không xóa vì hủy lịch |
| Khoản thu của BN-B1 | A = 200.000; xét hoàn về BN-B1 theo tuyến gốc đã xác minh, không tự đánh dấu đã hoàn hoặc đổi cho người bệnh |

`A = 200.000` là trần xét hoàn, còn cần lập/duyệt hồ sơ. Có thể báo NB-B1: “Lịch LH-B1 đã hủy; yêu cầu xử lý khoản đặt trước đã được ghi nhận.” Chỉ xác nhận hoàn khi có bằng chứng thành công; đóng hồ sơ cần đối soát khớp và hết ngoại lệ. Quyền hủy không chuyển quyền nhận tiền hay quyền xem chứng từ của cha.

**Bài 2.** Ban đầu `A = 800.000 - 150.000 - 200.000 - 100.000 = 350.000`. Lần giữ thứ nhất thêm `250.000` làm `H = 350.000`, `A = 100.000`. Thao tác thứ hai không được giữ `250.000`; yêu cầu điều chỉnh phải được xử lý riêng, không tự giảm còn `100.000`. Bất biến là `150.000 + 200.000 + 350.000 = 700.000 <= 800.000`. Khi dòng giữ cũ thành công, `F = 300.000`, `H = 250.000`, `A = 100.000`. Bản tin lặp không đổi các số này vì cùng lần chi chỉ chuyển H sang F một lần.

**Bài 3.** Bảng xử lý tối thiểu:

| Hạng mục | Kết quả gợi ý |
|---|---|
| Chủ sở hữu | Bộ phận gửi vẫn theo dõi YC-B3; chuyển ca có ghi người/nhóm nhận ca và xác nhận, không để nhân viên đã hết ca là đầu mối duy nhất |
| Khôi phục bàn giao | Ghi lỗi và thời điểm, cảnh báo quá 15 phút, gửi lại cùng YC-B3/mã liên kết; chỉ đổi trách nhiệm khi tài chính xác nhận nhận việc và có người phụ trách, mốc kiểm tra tiếp |
| Yêu cầu lặp | Trả cùng kết quả hủy phiên bản 4 và hồ sơ YC-B3; H vẫn 400.000, không tạo giữ mới hay mở lại lịch |
| Thông báo | Báo bên có quyền rằng lịch đã hủy, hồ sơ hoàn chờ tài chính nhận; không nói đã chi hoặc hứa thời điểm tiền về |

Gói khôi phục dùng mã `YC-B3`, liên kết `LH-B3` phiên bản 4, thời điểm phát hiện `T_gửi + 20 phút` và lịch sử lần gửi cũ. Cần điền mã người nhận ca tiếp theo cùng thời điểm xác nhận thực tế; đề không cấp các giá trị này nên không tự ghi đã chuyển ca thành công. Gửi lại gói bàn giao không phải gửi chi; giữ riêng mã việc và tham chiếu nguồn thu để không tăng số tiền khi khôi phục luồng.

**Bài 4.** Khi chưa rõ: `F = 0`, `H = 500.000`, `A = 0`; giữ CHI-B4-1 và giao người tra soát, mốc kiểm tra tiếp. Không chi tiền mặt vì lần gốc vẫn có thể đã thành công. Khi nhận bằng chứng đúng tham chiếu/số tiền/tuyến nhận: `F = 500.000`, `H = 0`, `A = 0`. Bản tin lặp và chờ cũ không làm tăng F hay lùi trạng thái. Người phụ trách theo dõi tới khi đối soát khớp; thiếu chứng từ thì chưa đóng dù đã có bằng chứng thành công. Thứ tự nhận bản tin không thay thế việc kiểm tra sự kiện và lần chi.

**Bài 5.** Bảng sau thành công, đơn vị VND:

| Bên nộp | T | U | F | H | A |
|---|---:|---:|---:|---:|---:|
| BN-B5 | 450.000 | 0 | 450.000 | 0 | 0 |
| TC-B5 | 250.000 | 0 | 250.000 | 0 | 0 |

Tổng F là `700.000`. Chứng từ tổ chức lệch `250.000 - 240.000 = 10.000`; mở tra soát, không tạo khoản chi bù và không tự sửa F theo một chứng từ chưa rõ bản chất. Bộ nghiệm thu tối thiểu:

- **Cho trước** hai nguồn đã xác minh, **khi** lập yêu cầu, **thì** có hai dòng 450.000/250.000, đúng bên nhận và khoản giữ riêng, không gom cho người bệnh.
- **Cho trước** hồ sơ đã gửi nhưng chưa có xác nhận nhận việc, **khi** kiểm tra bàn giao, **thì** bên gửi còn chịu trách nhiệm và có mốc kiểm tra; tài chính chỉ nhận trách nhiệm khi xác nhận.
- **Cho trước** hai dòng có bằng chứng thành công, **khi** ghép chứng từ 240.000 của TC-B5, **thì** mở chênh lệch 10.000 với người tra soát, chưa đóng hồ sơ và không hoàn lặp.
- **Cho trước** tài khoản người bệnh chỉ có quyền hủy và các bên nộp chỉ có quyền xem dòng của mình, **khi** truy vấn chi tiết, **thì** mỗi bên chỉ thấy phạm vi được cấp, không lộ chứng từ bên khác.

Chỉ đóng sau khi bằng chứng/chênh lệch được giải quyết có căn cứ, đối soát từng dòng khớp và không còn ngoại lệ; nếu cần điều chỉnh phải có phiên bản/quyết định phù hợp, không sửa ngầm lịch sử chi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lịch `CANCELLED` vẫn có thể đi cùng yêu cầu hoàn `NEEDS_INFO` mà không mâu thuẫn?
2. Quyền yêu cầu hủy, quyền xem tiến độ tài chính và quyền nhận tiền khác nhau thế nào khi có bên nộp thay?
3. Vì sao phải trừ H khỏi phần khả dụng dù chưa có bằng chứng chi thành công?
4. Hết hạn nội bộ hoặc không thấy kết quả trên một màn hình có đủ để xác nhận thất bại và chi lại không?
5. Khóa chống lặp của nhà cung cấp còn hiệu lực có thay thế được sổ số dư và kiểm soát sự kiện nội bộ không?
6. Đã có bằng chứng thành công nhưng chứng từ đối soát lệch: bộ phận đối soát được kết luận và không được tự làm gì?
7. Khi hai hồ sơ người bệnh được gộp có phê duyệt, quyền xem lịch ở hồ sơ gốc có tự tạo quyền nhận tiền hoặc cho phép xóa lịch sử khoản thu không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. **Không mâu thuẫn:** trạng thái lịch nói về chỗ hẹn; NEEDS_INFO nói hồ sơ tài chính còn thiếu căn cứ. Cần người bổ sung và mốc kiểm tra tiếp, không treo việc hủy hợp lệ để đợi hoàn.
2. **Ba quyền được kiểm tra riêng:** người yêu cầu có thể được hủy lịch nhưng chỉ bên nộp/đại diện được xác minh mới xem hoặc nhận phần tiền theo điều kiện cho phép. Không suy quyền tài chính từ quan hệ cùng người bệnh.
3. **H là phần đã dành cho việc hoàn đang hoạt động:** nếu bỏ H, nhiều yêu cầu có thể cùng sử dụng một phần tiền, đặc biệt khi phản hồi chi chưa rõ. Khi chi thành công chỉ chuyển H sang F, không cộng trùng.
4. **Không:** đó là tín hiệu cần tra soát chứ không phải bằng chứng không chi. Giữ H, tham chiếu cũ và đầu mối theo dõi; chỉ xét lần mới sau khi đủ căn cứ lần cũ không còn khả năng chi và kiểm tra lại thẩm quyền/số dư.
5. **Không:** khóa bên ngoài có phạm vi và thời gian lưu riêng, không bao quát yêu cầu qua kênh khác, nhiều nguồn thu hoặc lỗi cộng trùng sự kiện. Nội bộ vẫn cần hạn mức theo nguồn và sổ lần chi bền vững.
6. **Được ghi nhận chênh lệch, nguồn bằng chứng, người phụ trách và mốc xử lý;** không tự coi thành công là thất bại, sửa số đã hoàn, chi bù hoặc đóng hồ sơ. Phải xác minh nguyên nhân và có quyết định điều chỉnh phù hợp trước khi đổi dữ liệu tài chính.
7. **Không:** gộp hồ sơ chỉ cập nhật liên kết danh tính theo phê duyệt; mã khoản thu, bên nộp, lịch sử và căn cứ phân quyền được giữ. Quyền nhận tiền vẫn cần xác minh riêng để tránh chi sai bên sau gộp.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định đúng lịch, phiên bản, quyền hủy; có nhánh cập nhật đồng thời và lịch tạo trùng.
- [ ] Phân biệt hồ sơ người bệnh, lượt khám, chỉ định, kết quả và khoản thu; không xóa các đối tượng để hợp thức hóa hoàn.
- [ ] Mỗi dòng hoàn truy về khoản thu đã xác nhận, đúng bên nộp, tiền tệ, tuyến nhận và phiên bản điều kiện hoàn.
- [ ] Tính lại T/U/F/H/A riêng từng nguồn; không tính bảo hiểm dự kiến như tiền thực thu hoặc bù số dư giữa hai bên.
- [ ] Kiểm tra số dư và giữ tiền cùng một thao tác có hiệu lực; yêu cầu đồng thời không làm vượt hạn mức.
- [ ] Gói bàn giao có xác nhận nhận việc, chủ sở hữu trước/sau, mốc kiểm tra, cảnh báo và phương án chuyển ca.
- [ ] Tách duyệt, lần chi và đối soát; thay đổi sau duyệt có phiên bản và duyệt lại phần ảnh hưởng.
- [ ] Giữ H khi PENDING/OUTCOME_UNKNOWN; không chi thay thế hoặc kết luận thất bại do hết hạn.
- [ ] Sự kiện thành công lặp không tăng F; sự kiện chờ cũ không làm lùi trạng thái; từng tham chiếu chỉ ghép đúng một lần chi.
- [ ] Chứng từ lệch hoặc bàn giao lỗi mở việc có người chịu trách nhiệm; chỉ đóng hồ sơ khi từng dòng khớp và hết ngoại lệ.
- [ ] Mỗi bên chỉ xem phần được phép, thông báo không lộ thông tin bên nộp khác; không dùng định danh nhạy cảm trong khóa chống lặp.
- [ ] Ca và bài tập dùng dữ liệu mô phỏng, không hướng dẫn điều trị, không thao tác tiền thật hay gọi API; nguồn chuẩn được phân biệt với quy tắc nội bộ giả lập.

## 10. Tóm tắt để áp dụng khi phân tích yêu cầu

Một luồng hủy lịch có đặt trước chỉ đáng tin khi trả lời được năm câu hỏi: **hủy đúng cái gì, tiền gốc từ đâu, ai được duyệt, ai đang chịu trách nhiệm tiếp theo và bằng chứng nào cho phép khẳng định đã hoàn**. Chỗ hẹn, hồ sơ người bệnh, dịch vụ, kết quả và tiền là những đối tượng liên kết nhưng có vòng đời riêng.

Trong đặc tả, cần chốt ít nhất: điều kiện hủy theo trạng thái thực hiện; phạm vi khoản thu; quyền người yêu cầu và bên nộp; công thức số dư có khoản giữ; quy trình nhận bàn giao; tách duyệt/chi/đối soát; xử lý kết quả chưa rõ và yêu cầu lặp; quyền xem; lịch sử phiên bản và tiêu chí đóng từng hồ sơ. Những điều kiện chưa được cơ sở xác nhận phải ghi là câu hỏi còn mở, không tự biến thành chính sách hoàn tiền.

## Tài liệu tham khảo

Các nguồn dưới đây đã được mở để đối chiếu cách biểu diễn lịch hẹn, công việc và ví dụ thanh toán kỹ thuật. Chúng không quy định điều kiện hoàn tiền, thời hạn hay nghĩa vụ pháp lý của cơ sở giả lập trong bài.

- [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html): tham khảo ranh giới giữa lịch hẹn và lượt thực hiện. Bài cố định phiên bản R4 khi dẫn thuật ngữ, không trộn trường dữ liệu các phiên bản.
- [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html): tham khảo theo dõi công việc, trạng thái và trách nhiệm; không thay thế chứng từ chi.
- [Stripe: Refund and cancel payments](https://docs.stripe.com/refunds): ví dụ chính thức của một nhà cung cấp về phân biệt hủy thanh toán và hoàn tiền; các điều kiện của nhà cung cấp không được mặc định thành chính sách cơ sở.
- [Stripe API: Idempotent requests](https://docs.stripe.com/api/idempotent_requests): tham khảo cơ chế gửi lại an toàn và giới hạn lưu khóa; sổ nghiệp vụ nội bộ vẫn phải ngăn hoàn lặp qua thời gian.
