# Đổi cơ sở khám và xác minh lại điều kiện tiếp nhận

> **Trọng tâm bài học:** Đổi cơ sở phải xác minh lại dịch vụ, khả năng tiếp nhận, quyền hồ sơ và dự toán tại đích, không chỉ sửa địa chỉ trên lịch nguồn. **Nguyên tắc cốt lõi:** Chỉ nhả nguồn sau bằng chứng cam kết đích; kết quả chưa rõ phải được đối chiếu trước khi bù, còn tiền và quyền truy cập phải được theo dõi theo đúng bên chịu trách nhiệm.

## Mục tiêu học tập

- Lập bảng điều kiện phải xác minh lại khi lịch đổi cơ sở, kèm bằng chứng và cách chặn từng điều kiện chưa đạt.
- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả để xác định dữ liệu được tham chiếu hay phải xác nhận mới.
- Thiết kế chuỗi giữ chỗ, cam kết đích, nhả nguồn và nhánh bù có kiểm soát khi phản hồi chưa rõ.
- Tính phần dự kiến mỗi bên chịu, tiền thực thu và số còn phải nộp mà không cộng trùng tiền chuyển nội bộ.
- Viết kiểm thử nghiệm thu phát hiện đặt trùng, mất lịch, mở quá quyền hồ sơ và thu tiền hai lần.

## 1. Đổi cơ sở là một giao dịch tiếp nhận mới có liên kết lịch cũ

Một lịch hẹn đã được cơ sở A xác nhận không có nghĩa cơ sở B chắc chắn tiếp nhận cùng dịch vụ, cùng khung giờ, cùng phạm vi hồ sơ hoặc cùng mức quyền lợi dự kiến. Vì vậy, đổi cơ sở không nên được thiết kế thành thao tác sửa mỗi trường `facility_id` rồi giữ nguyên mọi điều kiện còn lại.

Trong bài này, **đổi cơ sở** là chuyển nơi tiếp nhận của một lịch hẹn chưa bắt đầu thực hiện dịch vụ, theo yêu cầu đã được người có quyền xác nhận. Hệ thống phải kiểm tra lại điều kiện tại cơ sở đích, bảo vệ lịch nguồn trong lúc chuẩn bị và lưu liên kết giữa hai đầu. Cơ sở đích không được mặc nhiên kế thừa sự chấp thuận của cơ sở nguồn.

Toàn bộ cơ sở, mã dịch vụ, số tiền, quyền lợi và thời hạn dưới đây là dữ liệu giả lập. Bài học chỉ phân tích ràng buộc hành chính và vận hành: danh mục dịch vụ, nguồn lực, giờ tiếp nhận, hồ sơ và ủy quyền, dự toán chi phí, giao nhận tiền và lưu vết. Bài không hướng dẫn chọn cơ sở thật, không đánh giá sự phù hợp chuyên môn, không diễn giải luật bảo hiểm và không đưa ra chẩn đoán hay điều trị. Nếu yêu cầu thay đổi nội dung chuyên môn, quy trình hành chính phải chuyển đến vai trò có thẩm quyền thay vì tự suy luận dịch vụ thay thế.

## 2. Những đối tượng không được nhập làm một

| Đối tượng | Ý nghĩa trong yêu cầu đổi cơ sở | Không được suy ra tự động |
|---|---|---|
| Hồ sơ người bệnh | Nhận diện người được tiếp nhận, liên kết mã nội bộ A và B với bằng chứng xác minh | Trùng họ tên hoặc số điện thoại là cùng người; đổi lịch là cho phép gộp hồ sơ |
| Lịch hẹn | Cam kết dành thời gian và nguồn lực tại một cơ sở | Lịch nguồn đã xác nhận thì lịch đích cũng đã xác nhận |
| Lượt khám | Sự kiện tiếp nhận/thực hiện có vòng đời riêng | Đổi cơ sở trên lịch là được sửa nơi diễn ra một lượt đã bắt đầu |
| Chỉ định/yêu cầu dịch vụ | Yêu cầu cụ thể, có đơn vị ban hành, trạng thái và phạm vi sử dụng | Cứ sao chép lịch sang B là mọi chỉ định tại A có hiệu lực tại B |
| Kết quả | Bản ghi gắn với lần thực hiện, cơ sở phát hành và phiên bản | Có thể đổi cơ sở phát hành hoặc xóa bản cũ theo lịch mới |
| Khoản thu và dự toán | Chứng từ đã thu khác với khoản dự kiến từng bên chịu | Tiền A đang giữ đã trở thành tiền B được sử dụng |

Nếu người bệnh đã được tiếp nhận và lượt khám đang hoạt động, hệ thống không được dùng luồng đổi lịch đơn giản để viết lại lịch sử. Phải dừng ở điểm kiểm tra trạng thái và chuyển sang quy trình xử lý lượt đang diễn ra được tổ chức quy định. Đây là ranh giới vận hành, không phải quyết định chuyên môn của phần mềm đặt lịch.

### Giữ mã hay tạo lịch mới?

Một tổ chức có thể cập nhật có phiên bản trên cùng lịch hẹn hoặc tạo lịch thay thế. Bài dùng phương án **tạo lịch đích mới và liên kết lịch nguồn**, vì dễ biểu diễn trách nhiệm giữa hai cơ sở. Dù chọn cách nào, lịch sử phải trả lời được: lịch ban đầu là gì, thay đổi vì lý do nào, ai chấp thuận, điều kiện nào được đánh giá lại, và cơ sở nào chịu trách nhiệm ở trạng thái hiện tại.

Giữ nguyên lịch nguồn để tra cứu không đồng nghĩa giữ nguồn lực nguồn mãi mãi. Sau khi giao dịch hoàn tất, lịch nguồn có trạng thái đã hủy do đổi cơ sở, nguồn lực được nhả và mã lịch đích được liên kết. Không xóa vật lý lịch nguồn để làm báo cáo trông như chưa từng có thay đổi.

## 3. Bộ điều kiện tiếp nhận cần kiểm tra lại

Đầu vào tối thiểu gồm người bệnh đã xác minh, lịch nguồn và phiên bản hiện hành, cơ sở đích, dịch vụ cần tiếp nhận, thời gian mong muốn, người đề nghị và căn cứ đại diện nếu có. Các điều kiện phải được đánh giá trong **bối cảnh cơ sở đích và thời điểm lịch mới**, không chỉ ở thời điểm bấm nút.

| Nhóm điều kiện | Câu hỏi nghiệp vụ tại cơ sở đích | Bằng chứng cần giữ | Khi chưa đạt |
|---|---|---|---|
| Danh mục | Dịch vụ còn hoạt động tại B? Mã A đã được ánh xạ sang mã B theo phiên bản được phê duyệt chưa? | Mã dịch vụ hai đầu, phiên bản ánh xạ, ngày hiệu lực | Chặn xác nhận; không thay dịch vụ bằng mã có tên gần giống |
| Nguồn lực | Đủ phòng, quầy, thiết bị hoặc vai trò nhân sự theo cấu hình vận hành của dịch vụ chưa? | Tập nguồn lực, thời lượng, sức chứa, mã giữ chỗ | Chưa được cam kết tiếp nhận |
| Giờ tiếp nhận | Khung hẹn nằm trong lịch hoạt động và trước hạn tiếp nhận hành chính của B không? | Múi giờ, giờ mở cửa, ngoại lệ ngày, hạn nhận | Yêu cầu chọn lại thời gian trong phạm vi đã được chấp thuận |
| Người bệnh | Mã tại B đã liên kết với đúng người trong yêu cầu chưa? Có nghi trùng hồ sơ không? | Kết quả đối chiếu, người xác minh, liên kết mã | Chuyển xử lý hồ sơ; không tự gộp |
| Hồ sơ đầu vào | Những tài liệu được B yêu cầu cho khâu hành chính đã đủ và đúng phiên bản chưa? | Danh sách tài liệu, nguồn, phiên bản, thời hạn | Giữ yêu cầu ở trạng thái chờ bổ sung |
| Quyền truy cập | Người thao tác và người nhận tại B có quyền đúng mục đích, loại dữ liệu và thời hạn không? | Phạm vi quyền, căn cứ ủy quyền/đồng ý áp dụng trong mô hình | Không mở hồ sơ rộng hơn để “cho kịp lịch” |
| Quyền lợi dự kiến | Kết quả xác minh có áp dụng cho B, mã dịch vụ đích và ngày dự kiến không? | Mã yêu cầu/phản hồi, cơ sở, ngày dịch vụ, giới hạn và hạn dùng | Ghi chưa xác minh; không tái sử dụng kết quả của A như đã chắc chắn |
| Tài chính | Bảng giá B, phần dự kiến người bệnh chịu và cách xử lý tiền A đã thu là gì? | Phiên bản giá, bảng dự toán, chứng từ nguồn, phương án chuyển/hoàn | Không ghi đã chuyển tiền khi chưa có chứng từ xác nhận |
| Lịch liên quan | Người bệnh hoặc nguồn lực có lịch khác giao nhau không? Lịch nguồn có đang bị đổi bởi giao dịch khác không? | Kết quả kiểm tra trùng, phiên bản lịch, giao dịch đang giữ | Chặn cạnh tranh hoặc chuyển nhân viên xử lý |

Một khung giờ hiển thị còn trống chỉ là một tín hiệu. Nó chưa chứng minh đủ mọi tài nguyên liên quan, đủ hồ sơ hay có quyền tiếp nhận. Tài liệu [HL7 FHIR R4 Appointment](https://hl7.org/fhir/R4/appointment.html) cũng phân biệt thông tin sẵn chỗ với quyết định đặt hẹn thành công. Đây là cơ sở để BA không gộp hai thao tác “tra cứu khả dụng” và “cam kết đặt hẹn”.

### Mã dịch vụ cùng tên không bảo đảm cùng phạm vi

Ví dụ giả lập, danh mục A có `A-SV-020`, danh mục B có `B-SV-077`. Bảng ánh xạ quản trị xác nhận hai mã có cùng phạm vi nghiệp vụ được phép tiếp nhận trong bài tập, hiệu lực từ ngày mô phỏng đã cho. Hệ thống dùng bản ánh xạ này, không tự kết luận từ tên hiển thị. Nếu ánh xạ chỉ đáp ứng một phần hoặc chưa có người phê duyệt, yêu cầu phải chờ làm rõ.

Ngay cả khi hai cơ sở thuộc một tổ chức, phiên bản danh mục, lịch hoạt động và sổ thu vẫn có thể khác nhau. Ngược lại, khác mã không nhất thiết là khác dịch vụ nếu đã có ánh xạ được duyệt. BA cần ghi điều kiện cụ thể thay vì dùng một cờ “cùng hệ thống” thay cho mọi kiểm tra.

## 4. Dữ liệu của một yêu cầu đổi cơ sở

Mô hình minh họa dưới đây là thiết kế phục vụ tình huống học tập, không phải bộ trạng thái hoặc hồ sơ tuân thủ FHIR bắt buộc.

| Nhóm | Trường đề xuất | Mục đích kiểm soát |
|---|---|---|
| Nhận diện giao dịch | `change_request_id`, `idempotency_key`, `requested_by`, `requested_at`, `reason` | Phân biệt yêu cầu nghiệp vụ với lần gửi lại do lỗi kết nối |
| Lịch nguồn | `source_appointment_id`, `source_version`, `source_facility`, `source_status` | Tránh đổi một bản lịch đã lỗi thời hoặc đã bắt đầu tiếp nhận |
| Lịch đích | `target_facility`, `target_service`, `target_start`, `target_end`, `timezone` | Ghi đầy đủ điều kiện mới thay vì chỉ địa chỉ |
| Giữ chỗ | `hold_id`, `hold_expires_at`, `resource_set` | Biết đúng chỗ nào đang được giữ và đến lúc nào |
| Xác minh | `check_results`, `checked_at`, `valid_until`, `input_versions` | Biết kiểm tra nào hết hạn hoặc bị thay đổi đầu vào |
| Hồ sơ được chia sẻ | `patient_link_id`, `document_refs`, `document_versions`, `access_scope`, `authorization_ref` | Chia sẻ đúng người, đúng phiên bản, đúng mục đích |
| Dự toán | `price_version`, `expected_patient_share`, `expected_payer_share`, `eligibility_response_ref` | Phân biệt ước tính với kết quả quyết toán |
| Chấp thuận thay đổi | `accepted_terms_version`, `accepted_by`, `accepted_at` | Chứng minh người có quyền đã thấy cơ sở, giờ và chi phí mới |
| Bàn giao | `target_commitment_ref`, `source_release_ref`, `schedule_state` | Không tuyên bố thành công khi mới tạo chỗ tạm |
| Đối chiếu tiền | `source_receipt_ref`, `transfer_or_refund_ref`, `financial_state` | Theo dõi tiền mà không sửa lén chứng từ đã phát hành |

Không lưu toàn bộ nội dung hồ sơ vào nhật ký giao dịch nếu tham chiếu phiên bản đã đủ. Nhật ký nên giữ mã, hành động, vai trò, thời điểm, kết quả, lý do và đường dẫn truy vết được phân quyền; tránh đưa dữ liệu nhạy cảm vào thông báo hoặc bản ghi lỗi thông thường.

## 5. Luồng vận hành: chuẩn bị đích trước khi nhả nguồn

Nguyên tắc chính là **không hủy lịch nguồn chỉ vì người dùng chọn được cơ sở đích trên màn hình**. Chuẩn bị và giữ chỗ tạm không có cùng mức bảo đảm với cam kết tiếp nhận.

```mermaid
flowchart TD
    A["Nhận yêu cầu đổi cơ sở"] --> B["Kiểm tra quyền và phiên bản lịch nguồn"]
    B --> C{"Lịch nguồn còn đủ điều kiện đổi?"}
    C -- Không --> D["Dừng hoặc chuyển xử lý có thẩm quyền"]
    C -- Có --> E["Giữ chỗ đích có thời hạn"]
    E --> F["Xác minh dịch vụ, nguồn lực, giờ, hồ sơ, quyền và dự toán"]
    F --> G{"Tất cả điều kiện bắt buộc đạt?"}
    G -- Không --> H["Nhả giữ chỗ đích; lịch nguồn không đổi"]
    G -- Có --> I["Người có quyền chấp thuận điều kiện mới"]
    I --> J["Kiểm tra lại dữ kiện nhạy với thời gian"]
    J --> K{"Đích cam kết tiếp nhận thành công?"}
    K -- Bị từ chối chắc chắn --> H
    K -- Chưa rõ kết quả --> R["Tra cứu cam kết theo mã giao dịch"]
    R -- Có kết quả xác định --> K
    R -- Vẫn chưa rõ --> O
    K -- Có --> L["Nhả lịch nguồn có xác nhận"]
    L --> M{"Nguồn đã nhả?"}
    M -- Có --> N["Chốt bàn giao lịch; cập nhật nhắc hẹn"]
    M -- Chưa rõ hoặc lỗi --> O["Chờ đối chiếu; giữ bằng chứng hai đầu"]
    O --> P["Chỉ hoàn tất hoặc bù sau khi rõ trạng thái và đủ thẩm quyền"]
    N --> Q["Theo dõi chuyển tiền hoặc hoàn tiền riêng"]
```

### 5.1 Tiếp nhận và bảo vệ lịch nguồn

Nhân viên mở đúng lịch, kiểm tra quyền thay đổi và người yêu cầu. Yêu cầu phải tham chiếu phiên bản lịch nguồn. Nếu người khác vừa hủy lịch, sửa giờ hoặc bắt đầu tiếp nhận, phiên bản không còn khớp thì dừng để đọc trạng thái mới, không ghi đè.

Có thể đặt cờ nguồn “đang đổi cơ sở” cùng mã giao dịch để chặn hai yêu cầu thay đổi đồng thời. Cờ này **không nhả nguồn lực và không hủy lịch**. Nếu yêu cầu thất bại trước cam kết đích, bỏ cờ theo điều kiện kiểm tra phiên bản và giữ nguyên lịch nguồn.

### 5.2 Giữ chỗ đích và xác minh

Đích cấp mã giữ chỗ kèm hạn dùng và tập nguồn lực. Khi một phòng hoặc vai trò bắt buộc không còn đủ chỗ, không được giữ phần còn lại rồi hiển thị như lịch đã chắc chắn. Quy tắc sức chứa phải kiểm tra đúng các khoảng thời gian giao nhau, kể cả thời gian đệm đã được tổ chức cấu hình.

Các bước xác minh phải tham chiếu cùng bộ đầu vào. Nếu người dùng đổi giờ sau khi nhận dự toán hoặc đổi mã dịch vụ sau khi kiểm tra quyền lợi, những kết quả phụ thuộc phải được đánh dấu cần kiểm tra lại. Không tái sử dụng phản hồi thành công nhưng sai cơ sở, sai ngày hoặc sai phiên bản.

### 5.3 Chấp thuận và cam kết tiếp nhận

Trước khi chốt, người có quyền cần thấy ít nhất: cơ sở và địa chỉ mô phỏng mới, thời gian, dịch vụ, khác biệt chi phí dự kiến, phần quyền lợi còn chờ xác minh, cách xử lý tiền đã thu và các tài liệu còn thiếu. Không mặc định im lặng là đồng ý với phần tiền người bệnh chịu tăng lên.

Lúc xác nhận cuối, hệ thống kiểm tra lại hiệu lực giữ chỗ, phiên bản nguồn, tình trạng bắt buộc của tài liệu/ủy quyền, dự toán và phản hồi quyền lợi theo chính sách giả lập. Thay đổi trọng yếu làm điều kiện không còn đúng thì phải xin chấp thuận lại bộ điều kiện mới.

Đích trả **bằng chứng cam kết tiếp nhận** có mã lịch, thời gian, dịch vụ và phiên bản. Từ lúc này, chỗ đích không còn là chỗ tạm có thể tự hết hạn theo bộ đếm giữ chỗ ban đầu. Việc hủy nó phải là một hành động có trạng thái và lưu vết riêng.

### 5.4 Nhả nguồn và thông báo kết quả

Chỉ sau khi có bằng chứng cam kết đích, điều phối yêu cầu nguồn hủy lịch với lý do đổi cơ sở và liên kết lịch đích. Nguồn xác nhận đã nhả các nguồn lực tương ứng. Khi đó mới kết luận bàn giao lịch hoàn tất và thay nhắc hẹn nguồn bằng nhắc hẹn đích.

Trong khoảng ngắn giữa hai bước có thể tồn tại hai chỗ đã dành. Đây phải là trạng thái chuyển tiếp có mã giao dịch, có người chịu trách nhiệm và có cơ chế đối chiếu, không phải hai lịch hợp lệ được phép sử dụng đồng thời. Bộ kiểm tra trùng chỉ nhận diện ngoại lệ chuyển giao cho đúng cặp lịch của đúng giao dịch; không bỏ kiểm tra các lịch độc lập khác.

Nếu cùng một kho dữ liệu hỗ trợ giao dịch nguyên tử phù hợp thì việc chốt có thể đơn giản hơn. Nếu hai hệ thống độc lập, không được giả định một lần bấm nút sẽ khiến cả hai đầu cùng thành công hoặc cùng thất bại. BA phải đặc tả từng xác nhận và nhánh bù.

## 6. Lỗi giữa chừng và trách nhiệm bù

| Điểm lỗi | Trạng thái phải bảo vệ | Cách xử lý mong đợi |
|---|---|---|
| Đích không đủ điều kiện trước cam kết | Nguồn vẫn xác nhận, nguồn lực nguồn còn nguyên | Nhả giữ chỗ đích; báo lý do nghiệp vụ có thể hành động được |
| Người dùng bỏ dở, giữ chỗ hết hạn | Chưa có lịch đích cam kết | Nhả chỗ tạm, giải phóng cờ thay đổi nguồn khi an toàn; nguồn vẫn giữ |
| Gửi cam kết đích nhưng hết thời gian chờ phản hồi | Chưa biết đích đã tạo lịch hay chưa | Truy vấn theo mã giao dịch; không tạo yêu cầu mới và không hủy nguồn theo suy đoán |
| Đích đã cam kết, nguồn từ chối nhả | Có nguy cơ hai lịch còn hiệu lực | Chuyển chờ đối chiếu, không báo hoàn tất; thử lại có kiểm soát hoặc hủy đích sau khi xác nhận nguồn vẫn còn dùng được |
| Nguồn đã nhả nhưng kết nối mất trước khi nhận xác nhận | Trạng thái thực có thể đã thay đổi | Đọc trạng thái nguồn bằng mã giao dịch; không tự khôi phục nguồn và tạo lịch trùng |
| Chuyển tiền chưa hoàn tất | Lịch có thể đã bàn giao nhưng tiền còn tại A | Hiển thị riêng trạng thái tài chính; không báo B đã nhận tiền |
| Đích không thể duy trì cam kết sau khi nguồn đã nhả | Không được tự tuyên bố lịch cũ đã phục hồi | Giao người phụ trách xử lý; chỉ khôi phục nguồn nếu nguồn chấp nhận lại và còn tài nguyên, hoặc lập phương án mới có chấp thuận |

**Thao tác bù không phải quay ngược lịch sử.** Nếu cần hủy lịch đích vì nguồn không nhả được, phải tạo hành động hủy đích có tham chiếu giao dịch và kiểm tra hoàn tất; không xóa dấu vết cam kết. Nếu cần phục hồi lịch nguồn, đó là yêu cầu đặt lại có kiểm tra khả dụng, không phải đổi nhãn trạng thái cho đẹp.

Trong mô hình ưu tiên nhả nguồn trước do giới hạn kỹ thuật, BA bắt buộc phải làm rõ từ đầu: bằng chứng nào bảo đảm phục hồi, bước nào vẫn có thể thất bại, ai nhận xử lý khi cả hai đầu không còn chỗ, và người dùng được báo gì. Không nên chọn phương án này chỉ để giảm một lệnh gọi hệ thống. Bài tập này dùng phương án đích cam kết trước.

### Gửi lại không được tạo thêm lịch hoặc thu thêm tiền

Mỗi yêu cầu đổi cơ sở có khóa chống xử lý lặp. Gửi lại cùng khóa và cùng nội dung phải nhận cùng kết quả hoặc trạng thái đang xử lý. Cùng khóa nhưng nội dung khác phải bị từ chối để người dùng tạo yêu cầu sửa đổi rõ ràng. Khóa của yêu cầu đổi lịch không thay thế khóa riêng cho chứng từ chuyển/hoàn tiền; mỗi hành động có thể được gửi lại độc lập.

Trạng thái “không nhận phản hồi” khác “bị từ chối”. Trước khi thử một hành động mới, điều phối phải đối chiếu xem hành động cũ đã thành công chưa. Tác vụ chờ đối chiếu cần có người nhận, thời hạn xử lý nội bộ và tiêu chí đóng; không được nằm vô hạn trong hàng đợi không ai biết.

## 7. Phạm vi hồ sơ và ủy quyền khi đổi cơ sở

Đổi cơ sở không cấp cho mọi nhân viên tại B quyền xem toàn bộ hồ sơ người bệnh. Trong tình huống học tập:

- Điều phối lịch được xem mã người bệnh đã xác minh, thông tin liên hệ cần thiết, trạng thái lịch và trạng thái đủ/thiếu tài liệu; không được mặc nhiên xem toàn bộ kết quả.
- Nhân viên phụ trách tiếp nhận tại B được nhận tập tài liệu hành chính đã được xác định cho mục đích tiếp nhận, trong phạm vi quyền có hiệu lực.
- Bộ phận tài chính được xem dự toán, chứng từ và tham chiếu đối chiếu cần thiết; quyền đó không tự kéo theo quyền đọc toàn bộ nội dung hồ sơ khác.
- Người đại diện chỉ được xác nhận đổi cơ sở trong phạm vi đại diện đã được ghi nhận. Quyền đổi lịch không tự có nghĩa quyền nhận mọi tài liệu hay quyền chấp thuận mọi phương án thanh toán.

Cần tách **người thực hiện thao tác**, **người yêu cầu thay đổi** và **người có quyền chấp thuận**. Ba vai trò có thể là một người nhưng hệ thống không nên mặc định như vậy.

Nếu phát hiện hai mã hồ sơ có khả năng trùng, luồng đổi cơ sở chỉ tạo vấn đề cần xác minh. Không gộp hồ sơ dựa trên tên giống nhau để vượt qua bước đặt lịch. Việc gộp cần quy trình riêng có người phê duyệt, lưu liên kết nguồn gốc và khả năng tra cứu lịch sử.

Nếu B được phép nhận một kết quả đã có, phải tham chiếu cơ sở phát hành và đúng phiên bản còn hiệu lực. Đổi lịch không đổi cơ sở tác giả của kết quả. Khi kết quả được điều chỉnh, bản cũ không bị ghi đè mất dấu; tập hồ sơ chia sẻ phải chỉ rõ phiên bản thay thế và thông báo cập nhật theo phạm vi đã được phép. Nhân viên điều phối không tự đánh giá nội dung kết quả.

Khi căn cứ quyền bị thu hồi trước cam kết, các điều kiện phụ thuộc phải được đánh giá lại. Nếu giao dịch đã hoàn tất, hạn chế truy cập tiếp theo theo quy trình của tổ chức; không xóa bằng chứng lịch sử hoặc các chứng từ cần lưu chỉ để giả lập như quyền chưa từng tồn tại.

## 8. Quyền lợi dự kiến và dòng tiền là hai đường theo dõi khác nhau

Phản hồi quyền lợi của lịch tại A không được sao chép thành phản hồi của B. Cần kiểm tra dữ kiện liên quan đến cơ sở, người được bảo đảm, dịch vụ, ngày dự kiến và điều kiện trong mô hình hợp đồng giả lập. Bài không giả định bất kỳ tỷ lệ hay quyền lợi nào theo luật hoặc chương trình bảo hiểm thật.

Một phản hồi quyền lợi có thể hỗ trợ dự toán nhưng **không phải bằng chứng đã quyết toán hoặc bên chi trả đã chuyển tiền**. [HL7 FHIR R4 CoverageEligibilityResponse](https://hl7.org/fhir/R4/coverageeligibilityresponse.html) phân biệt phản hồi về hiệu lực/quyền lợi/điều kiện ủy quyền trước với phản hồi xét duyệt yêu cầu thanh toán. Phân biệt đó giúp màn hình không đặt nhãn “đã được thanh toán” cho số tiền mới dự kiến.

Các trạng thái nên độc lập:

1. **Xác minh quyền lợi:** chưa xác minh, đang chờ, có phản hồi còn hiệu lực, phản hồi không dùng được cho bối cảnh mới.
2. **Dự toán trách nhiệm:** giá dự kiến, người bệnh dự kiến chịu, bên chi trả dự kiến chịu, thời điểm và giả định.
3. **Tiền thực tế:** đã thu ở A, đã hoàn cho người nộp, đang chuyển sang B, B đã ghi nhận, còn phải thu hoặc còn phải đối chiếu.

Nếu chính sách giả lập yêu cầu có phản hồi quyền lợi trước đặt lịch, thiếu phản hồi là điều kiện chặn. Nếu cho phép đặt với dự toán tự trả hoặc chờ xác minh, đó phải là phương án được người có quyền chấp thuận rõ, không âm thầm đổi trách nhiệm thanh toán. Không tự chọn một trong hai chính sách cho mọi tổ chức.

Đối với tiền đã thu, xác định đơn vị đang giữ tiền và căn cứ xử lý. Nếu được phép chuyển nội bộ, cần chứng từ hai đầu đối ứng và mã tham chiếu chung. Nếu không được phép, lập hoàn tại A và thu tại B theo phương án đã duyệt; không bù trừ sổ sách bằng việc sửa số đã thu. Nếu có dịch vụ đã thực hiện hoặc đã ghi nhận doanh thu, phải tách phần đó sang quy trình điều chỉnh có thẩm quyền, không hoàn toàn bộ chỉ vì lịch tương lai đổi cơ sở.

## 9. Sản phẩm mẫu: đổi từ CS-A sang CS-B

### 9.1 Dữ kiện giả lập

Các giờ dưới đây đều theo `Asia/Ho_Chi_Minh` (UTC+07:00). Hai cơ sở chỉ là nhãn mô phỏng, không đại diện nơi cung cấp dịch vụ thật.

| Dữ kiện | Nguồn CS-A | Đích CS-B |
|---|---|---|
| Người bệnh | Mã A-P-104, đã xác minh liên kết với P-104 | Mã B-P-730 liên kết với cùng P-104, có dấu vết xác minh |
| Lịch | APT-A-501, phiên bản 7, đã xác nhận | Chưa có lịch; người bệnh yêu cầu tạo lịch thay thế |
| Ngày, giờ | 15/04/2027, 09:00–09:30 | 15/04/2027, 10:00–10:30 |
| Dịch vụ danh mục | A-SV-020 | B-SV-077, ánh xạ quản trị MAP-12 còn hiệu lực |
| Nguồn lực | Phòng A-03 và vai trò tiếp nhận A-R2 | Phòng B-02 và vai trò tiếp nhận B-R4, đủ cả khoảng 10:00–10:30 |
| Tiếp nhận hành chính | Đã đủ ở A | B hoạt động 08:00–12:00; hạn xác nhận lịch buổi sáng là 16:00 ngày trước |
| Hồ sơ cho B | Tham chiếu các bản gốc tại A | B yêu cầu bộ tài liệu hành chính DOC-1 v2, DOC-2 v1; đều đã có quyền chia sẻ đúng phạm vi |
| Lượt/chỉ định/kết quả | Chưa có lượt bắt đầu; không có yêu cầu dịch vụ đang thực hiện; không có kết quả cần chuyển trong ca này | Không tự tạo lượt, chỉ định hoặc kết quả chỉ vì đặt lịch |
| Giá dự kiến | 1.000.000 đồng | 1.200.000 đồng |
| Người bệnh dự kiến chịu | 400.000 đồng | 600.000 đồng |
| Bên chi trả dự kiến chịu | 600.000 đồng | 600.000 đồng theo phản hồi EL-B-31 đúng B và ngày dịch vụ |
| Tiền người bệnh đã nộp | Tạm thu 300.000 đồng, RC-A-88; chưa ghi nhận dịch vụ thực hiện | Chưa có tiền nhận |

Chính sách giả lập của ca cho phép chuyển tạm thu giữa A và B bằng chứng từ đối ứng, không có phí thay đổi và chưa có khoản đã thực hiện cần giữ lại. Các điều kiện này là dữ kiện bài tập, không phải quy tắc áp dụng cho một cơ sở thật.

Người bệnh có lịch độc lập APT-X-90 từ 10:15–10:45 cùng ngày. Vì vậy, lần kiểm tra đầu tiên phải phát hiện trùng với khoảng đích 10:00–10:30. Không được bỏ kiểm tra vì đây là yêu cầu “chuyển lịch”. Để nhánh thành công tiếp tục, giả sử người bệnh xử lý lịch độc lập qua quy trình riêng và hệ thống nhận được bằng chứng lịch đó đã hủy; yêu cầu đổi cơ sở sau đó kiểm tra lại, không tự hủy APT-X-90 thay người bệnh.

### 9.2 Các mốc xử lý của nhánh thành công

Ngày thực hiện yêu cầu là 14/04/2027, vẫn trước hạn xác nhận hành chính của B.

1. **15:00:** Tạo CHG-81 cho APT-A-501 v7, khóa chống lặp KEY-81. A vẫn giữ chỗ 09:00–09:30. Đích cấp HOLD-B-61 hết hạn 15:10.
2. **Trước 15:04:** Xác minh MAP-12, đủ nguồn lực B, bộ hồ sơ đúng phiên bản, phạm vi quyền và EL-B-31 còn dùng được. Kiểm tra trùng lịch lại sau khi APT-X-90 đã hủy. Nếu một điều kiện còn thiếu, dừng trước cam kết.
3. **15:04:** Người có quyền chấp thuận cơ sở B, giờ mới, dự toán người bệnh chịu 600.000 đồng và phương án chuyển khoản tạm thu 300.000 đồng. Chênh lệch trách nhiệm dự kiến so với A là tăng 200.000 đồng, không phải tăng 500.000 đồng.
4. **15:04:05:** B chuyển giữ chỗ thành lịch cam kết APT-B-902, trả COM-B-902. Chỗ đích không tiếp tục tự hết hạn lúc 15:10. CHG-81 đang chờ nhả nguồn, chưa được báo hoàn tất.
5. **15:04:08:** A xác nhận APT-A-501 đã hủy do đổi cơ sở, nhả phòng/vai trò nguồn và ghi liên kết tới APT-B-902. CHG-81 kết thúc phần bàn giao lịch.
6. **15:04:10:** Hệ thống ngừng nhắc hẹn nguồn và phát hành xác nhận lịch đích theo phiên bản cuối. Nếu thông báo lỗi, tạo tác vụ gửi lại; không vì lỗi thông báo mà tự hủy lịch đã bàn giao.
7. **15:04:20:** Chứng từ TR-81 xác nhận A giảm khoản tạm thu đang giữ 300.000 đồng và B ghi nhận 300.000 đồng cho P-104. Trạng thái tài chính chuyển sang đã đối chiếu.

Bảng kiểm tiền sau bước cuối:

| Khoản | Giá trị | Diễn giải |
|---|---:|---|
| Tổng giá dịch vụ đích dự kiến | 1.200.000 đồng | Giá danh mục B theo phiên bản đã chấp thuận |
| Bên chi trả dự kiến chịu | 600.000 đồng | Chưa phải tiền đã thu hoặc đã quyết toán |
| Người bệnh dự kiến chịu | 600.000 đồng | 1.200.000 − 600.000 |
| Tạm thu đã chuyển và B xác nhận | 300.000 đồng | Không phải một lần người bệnh nộp thêm |
| Người bệnh dự kiến còn cần nộp tại B | 300.000 đồng | 600.000 − 300.000 |
| Tiền A còn giữ cho giao dịch này | 0 đồng | Chỉ đúng sau chứng từ chuyển hoàn tất |

Trong ca này, tổng tiền thực thu từ người bệnh vẫn là 300.000 đồng. Chuyển giữa hai sổ không làm tổng đó thành 600.000 đồng. Khoản 600.000 đồng dự kiến bên chi trả chịu không được cộng vào báo cáo tiền đã nhận.

Nếu TR-81 còn chờ, màn hình phải thể hiện “lịch đã đổi; chuyển tạm thu đang chờ đối chiếu”. Số 300.000 đồng tại A là khoản đang chuyển/chưa được B ghi nhận, không phải số đã bù trừ tại B. Bộ phận thu không được bỏ qua việc xử lý khoản đang chuyển rồi thu lại như chưa tồn tại. Phương án hoàn tại A và thu tại B, nếu cần, phải được duyệt và theo dõi để tránh vừa chuyển vừa hoàn cùng một khoản.

### 9.3 Nhánh ngoại lệ cần chứng minh

- Nếu HOLD-B-61 hết hạn trước cam kết: không có APT-B-902 cam kết, nguồn A vẫn giữ nguyên; cần giữ chỗ mới và kiểm tra lại trước khi xin chốt.
- Nếu EL-B-31 hết hạn hoặc không còn đúng dữ kiện đầu vào: không lấy phản hồi của A thay thế; kiểm tra lại hoặc áp dụng phương án chờ/tự trả đã được chấp thuận trong chính sách giả lập.
- Nếu B đã cam kết nhưng A trả về “phiên bản nguồn đã thay đổi”: CHG-81 vào chờ đối chiếu. Phải xác định nguồn đang bị sửa, đã hủy hay đã tiếp nhận trước khi quyết định giữ đích hoặc bù; không thông báo “đổi thành công”.
- Nếu phản hồi nhả nguồn thất lạc nhưng A thực tế đã nhả: truy vấn lại theo CHG-81 để hoàn tất, không tạo thêm lịch nguồn.
- Nếu chỉ định hoặc kết quả phát sinh tại A trong lúc chờ: chặn việc tiếp tục theo bộ điều kiện cũ, xác minh trạng thái và trách nhiệm xử lý qua quy trình được phân quyền; không sao chép hoặc sửa bản gốc một cách ngầm định.

### 9.4 Sản phẩm đầu ra và các quyết định thiết kế

Bộ đặc tả hoàn chỉnh cho ca gồm dữ kiện tại mục 9.1, chuỗi mốc tại mục 9.2, nhánh ngoại lệ tại mục 9.3, bản ghi kết thúc dưới đây và 12 tiêu chí nghiệm thu ở mục 10. Các nhãn trạng thái sau là nhãn nghiệp vụ minh họa, không phải mã FHIR bắt buộc.

| Thành phần đầu ra | Giá trị cuối nhánh thành công | Bằng chứng và bên xác nhận |
|---|---|---|
| Giao dịch | CHG-81, cùng KEY-81; bàn giao lịch hoàn tất | Điều phối đối chiếu COM-B-902 và xác nhận nhả của A |
| Lịch nguồn | APT-A-501 đã hủy vì đổi cơ sở, liên kết APT-B-902; nguồn lực đã nhả | Hệ thống A giữ lịch sử từ v7 và phiên bản thay đổi thực tế |
| Lịch đích | APT-B-902 cam kết ngày 15/04/2027, 10:00–10:30, B-SV-077 | B xác nhận COM-B-902; không còn cơ chế tự hết hạn của HOLD-B-61 |
| Hồ sơ và quyền | P-104 liên kết A-P-104/B-P-730; DOC-1 v2, DOC-2 v1 đúng phạm vi được phép | Người xác minh và vai trò tiếp nhận B; điều phối chỉ thấy trạng thái đủ/thiếu |
| Dự toán được chấp thuận | Tổng 1.200.000; người bệnh 600.000; bên chi trả 600.000 đồng dự kiến | Bộ điều kiện đã được người có quyền chấp thuận, gắn EL-B-31 |
| Tiền thực tế | TR-81 đã đối chiếu: A còn giữ 0; B nhận tạm thu 300.000 đồng; dự kiến người bệnh còn nộp 300.000 đồng | Tài chính đối chiếu RC-A-88 và chứng từ hai đầu; không ghi bên chi trả đã trả tiền |
| Thông báo | Ngừng nhắc nguồn; xác nhận đúng lịch đích, lỗi gửi có tác vụ gửi lại | Kênh thông báo lưu trạng thái độc lập, không tự đảo giao dịch lịch |

Bốn điểm phân tích quyết định cách triển khai:

1. **Giữ nguồn đến cam kết đích:** tránh làm mất lịch chỉ vì chỗ tạm hết hạn. Khoảng có hai chỗ phải gắn đúng CHG-81, không miễn kiểm tra lịch độc lập như APT-X-90.
2. **Phiên bản và khóa chống lặp:** phiên bản nguồn chặn ghi đè thay đổi cạnh tranh; KEY-81 chặn tạo lịch đích lần hai khi gửi lại. Hai cơ chế bảo vệ hai rủi ro khác nhau, không thay thế nhau.
3. **Tách bàn giao lịch khỏi tiền:** COM-B-902 và xác nhận nhả nguồn chứng minh phần lịch; TR-81 mới chứng minh tiền B đã nhận. Cách tách này cho phép báo đúng “lịch đã đổi; tiền đang đối chiếu” thay vì thu lại hoặc báo hoàn tất toàn bộ sai sự thật.
4. **Tham chiếu có quyền, không sao chép toàn bộ:** liên kết đúng tài liệu và phiên bản giúp B nhận đúng phần cần cho tiếp nhận, giữ nguồn phát hành và không cấp quyền kết quả cho người chỉ được đổi lịch.

## 10. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xuất phát từ thiết kế giả lập của bài, không phải quy định bắt buộc cho mọi hệ thống.

| Mã | Bối cảnh và thao tác (Given–When) | Kết quả cần quan sát (Then) |
|---|---|---|
| AC-01 | Yêu cầu đổi cơ sở khi chưa có mã dịch vụ B được ánh xạ và duyệt | Không cam kết đích; nguồn không đổi; lý do thiếu ánh xạ được ghi rõ |
| AC-02 | Phòng B còn trống nhưng vai trò B-R4 hết sức chứa | Không xác nhận chỉ dựa trên phòng trống |
| AC-03 | Lịch APT-X-90 vẫn còn hiệu lực | Phát hiện giao nhau 10:15–10:30; không tự hủy lịch độc lập |
| AC-04 | Người dùng bấm xác nhận sau hạn giữ chỗ | Từ chối dùng giữ chỗ hết hạn; không nhả nguồn |
| AC-05 | Phiên bản nguồn đã đổi từ v7 sang v8 | Dừng ghi đè; đọc và xử lý trạng thái mới có lưu vết |
| AC-06 | Đích cam kết thành công, nguồn chưa trả xác nhận nhả | Hiển thị đang xử lý/chờ đối chiếu; không phát hai xác nhận lịch sử dụng cuối cùng |
| AC-07 | Gửi lại CHG-81 với cùng khóa sau lỗi mạng | Trả về cùng giao dịch và cùng lịch đích, không tạo lịch thứ hai |
| AC-08 | Người đại diện được đổi lịch nhưng không có quyền nhận kết quả | Có thể thực hiện phần được ủy quyền; không mở toàn bộ kết quả |
| AC-09 | TR-81 chưa hoàn tất | Không ghi B đã nhận tiền; trạng thái tài chính tách khỏi bàn giao lịch |
| AC-10 | Gửi lại lệnh chuyển TR-81 sau khi đã thành công | Không chuyển thêm 300.000 đồng và không phát sinh thu mới |
| AC-11 | Dự toán người bệnh tăng từ 400.000 lên 600.000 đồng | Yêu cầu chấp thuận bộ dự toán mới trước cam kết theo chính sách ca |
| AC-12 | Bàn giao lịch thành công | Nguồn đã hủy có lý do và liên kết; đích cam kết đúng; lịch sử không bị xóa; nhắc hẹn theo đích |

Bằng chứng nghiệm thu không chỉ là thông báo trên giao diện. Cần đối chiếu trạng thái lịch hai đầu, nguồn lực, tham chiếu hồ sơ và quyền, phiên bản chấp thuận, nhật ký chuyển trạng thái, chứng từ và tác vụ còn chờ. Một thông báo “thành công” trong khi nguồn vẫn giữ chỗ mà không có trạng thái chuyển tiếp được quản lý là dấu hiệu chưa đạt.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân hoặc hệ quả | Cách sửa trong đặc tả |
|---|---|---|
| Chỉ sửa `facility_id` | Danh mục, nguồn lực, quyền và giá vẫn theo A | Tạo ma trận dữ kiện phải xác minh lại, gắn phiên bản |
| Hủy nguồn ngay khi giữ chỗ B | Mất lịch nếu B từ chối hoặc giữ chỗ hết hạn | Tách giữ chỗ khỏi cam kết; nhả nguồn sau cam kết đích |
| Coi cùng tổ chức là cùng quyền truy cập | Mở quá phạm vi hồ sơ tại B | Kiểm tra vai trò, mục đích, tài liệu và thời hạn tại đích |
| Kết quả quyền lợi của A dùng nguyên ở B | Dự toán không đúng cơ sở hoặc ngày | Xác minh lại trong bối cảnh mới; ghi rõ phần chưa chắc chắn |
| Cho phép thu bù trước khi đối chiếu tạm thu | Có thể thu hai lần hoặc vừa hoàn vừa chuyển | Theo dõi một nguồn tiền với trạng thái và chứng từ đối ứng |
| Xem hết thời gian chờ là thất bại chắc chắn | Tạo lịch/thu tiền lần hai | Đối chiếu theo mã giao dịch trước khi thử hành động mới |
| Khôi phục nguồn chỉ bằng đổi trạng thái | Xung đột với người đã nhận chỗ được nhả | Yêu cầu đặt lại có kiểm tra tài nguyên và chấp thuận nguồn |
| Sao chép chỉ định, kết quả theo lịch | Mất nguồn gốc hoặc sai trách nhiệm cơ sở | Tham chiếu đúng đối tượng, quyền và phiên bản; quy trình riêng khi cần |
| Chỉ có trạng thái chung “hoàn tất” | Che giấu tiền đang chuyển hoặc thông báo chưa gửi | Theo dõi riêng bàn giao lịch, tài chính, hồ sơ và thông báo |

## Bài thực hành

Dùng dữ kiện nền CHG-81 ở mục 9, không tra cứu cơ sở hoặc quyền lợi bảo hiểm thực tế. **Năm bài độc lập**, mỗi bài chỉ áp dụng thay đổi được nêu trong chính đề đó; không cộng dồn các nhánh. Sản phẩm cần có trạng thái và bằng chứng, không chỉ mô tả một luồng thành công.

1. **Bảng trạng thái cơ bản.** Đầu vào là bốn mốc: chưa có giữ chỗ B; HOLD-B-61 còn hạn; đã có COM-B-902 nhưng chưa nhận xác nhận nhả A; đã nhận xác nhận nhả A. Lập bảng bốn hàng, gồm bảo đảm lịch tại A/B, nguồn lực còn giữ và thông báo được phép hiển thị. Chưa xét tiền ở bài này.
2. **Ma trận quyền.** Giả sử điều phối chỉ được xem dữ liệu nhận diện tối thiểu, lịch và trạng thái đủ/thiếu tài liệu; tài chính chỉ được xem dự toán/chứng từ cần đối chiếu; người đại diện chỉ được duyệt đổi cơ sở/giờ, không được nhận kết quả hoặc duyệt tăng phần tiền phải chịu. Viết ba kiểm thử, mỗi vai trò có một hành động cho phép và một hành động từ chối. Nêu cách xử lý bước chấp thuận khi dự toán tăng 200.000 đồng trong ca.
3. **Tạm thu chưa đối chiếu.** Lịch đã bàn giao, TR-81 còn chờ và B chưa ghi nhận tiền. Nhân viên đề nghị hoàn 300.000 đồng tại A đồng thời giảm số người bệnh cần nộp tại B 300.000 đồng. Lập bảng chỉ ra sai sót, trạng thái tiền hiện tại và bằng chứng cần có. Tính riêng kết quả khi chuyển thành công và khi hủy được giao dịch chuyển rồi hoàn tại A thành công nhưng chưa thu mới tại B.
4. **Phiên bản tài liệu thay đổi.** Trước cam kết, DOC-2 v2 thay thế v1; chưa có dữ kiện cho biết quyền hiện tại có bao phủ v2 hoặc điều kiện tiếp nhận có thay đổi. Lập danh sách kiểm tra phải chạy lại, phiên bản cần tham chiếu và điều kiện cần cập nhật/xin lại chấp thuận. Không suy luận nội dung hoặc quyền chỉ từ số phiên bản.
5. **Mất phản hồi sau nhả nguồn.** B đã trả COM-B-902; A thực tế đã nhả APT-A-501 nhưng điều phối chưa nhận phản hồi. Một yêu cầu gửi lại vẫn dùng KEY-81, còn kết quả TR-81 chưa biết. Viết chuỗi kiểm tra và nhánh khi vẫn không tra cứu được trạng thái. Đầu ra phải ngăn tạo thêm lịch, chuyển tiền lần hai và bù hủy đích theo suy đoán.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án 5 bài thực hành</summary>

**Bài 1.** Bảng tối thiểu:

| Mốc | Nguồn A | Đích B | Thông báo đúng |
|---|---|---|---|
| Chưa giữ chỗ | APT-A-501 vẫn xác nhận; nguồn lực A giữ nguyên | Chưa có bảo đảm | Đang chuẩn bị thay đổi; lịch nguồn chưa đổi |
| HOLD-B-61 còn hạn | A vẫn xác nhận | Chỉ giữ chỗ tạm đến hạn; chưa cam kết | Chờ xác minh/chấp thuận, không báo đổi thành công |
| Có COM-B-902, chưa có xác nhận nhả A | Chưa được coi là đã nhả | APT-B-902 đã cam kết, không tự hết hạn theo HOLD-B-61 | Đang bàn giao/chờ đối chiếu; không phát hai lịch sử dụng cuối cùng |
| Có xác nhận nhả A | A đã hủy có liên kết và nhả nguồn lực | B cam kết, được dùng làm lịch cuối | Bàn giao lịch hoàn tất; trạng thái tài chính vẫn phải báo riêng |

Phải dựa vào bằng chứng mỗi đầu vì phản hồi chậm không đủ để kết luận bên kia đã thất bại. Hai chỗ trong giai đoạn chuyển tiếp không phải hai lịch người bệnh được sử dụng đồng thời.

**Bài 2.** Ba kiểm thử tối thiểu:

| Vai trò | Cho phép | Từ chối và lý do |
|---|---|---|
| Điều phối | Xem lịch và DOC-2 có đủ/thiếu | Đọc toàn bộ nội dung kết quả: ngoài phạm vi được cấp |
| Tài chính | Xem RC-A-88, TR-81 và dự toán 1.200.000 đồng | Mở toàn bộ hồ sơ/kết quả để “kiểm tra thu tiền”: quyền tài chính không kéo theo quyền này |
| Đại diện | Duyệt cơ sở/giờ theo phạm vi đại diện | Nhận kết quả hoặc duyệt người bệnh chịu 600.000 thay 400.000 đồng: không được cấp quyền đó |

Dự toán tăng 200.000 đồng phải được người có quyền chấp thuận chi phí xác nhận theo chính sách giả lập trước cam kết; chấp thuận đổi giờ của đại diện không đủ. Nếu chưa có người đó, yêu cầu chờ, không hủy nguồn và không tự nâng quyền đại diện.

**Bài 3.** Kết quả đối chiếu:

| Nhánh độc lập | A còn giữ | B ghi nhận tạm thu | Người bệnh dự kiến còn nộp tại B |
|---|---:|---:|---:|
| TR-81 đang chờ, B chưa nhận | Theo sổ A, khoản 300.000 đang chờ chuyển; chưa coi là hoàn | 0 | 600.000 chưa được bù tại B; không vì số này mà tự thu lại khi tiền đang chuyển |
| TR-81 thành công cả hai đầu | 0 | 300.000 | 300.000 |
| Chuyển đã hủy có xác nhận, A hoàn đủ cho người nộp, B chưa thu mới | 0 | 0 | 600.000 |

Đề nghị vừa hoàn vừa ghi có B bằng cùng 300.000 đồng là ghi nhận một nguồn tiền hai lần. Trước hoàn phải xác định TR-81 chưa/không thể hoàn tất nữa theo cơ chế đối chiếu, hủy hoặc đảo có thẩm quyền và có chứng từ; trước ghi có B phải có bằng chứng B nhận. Nếu chưa biết A đã ghi giảm khoản giữ hay chưa, đọc sổ A thay vì tự gắn số dư khả dụng. Trong nhánh chuyển thành công, tổng thực thu người bệnh vẫn 300.000 đồng; nhánh hoàn thành công nhưng chưa thu mới, tiền thu ròng người bệnh là 0. Phần bên chi trả 600.000 đồng vẫn chỉ dự kiến ở cả ba nhánh.

**Bài 4.** Đánh dấu kết quả xác minh phụ thuộc DOC-2 v1 là cần kiểm tra lại; xác nhận v2 thật sự là bản hiện hành phù hợp danh mục tiếp nhận B, nguồn phát hành và liên kết thay thế. Kiểm tra quyền cho loại tài liệu, phiên bản/phạm vi, mục đích và người nhận; không tự mở v2 nếu quyền chưa rõ. Giữ tham chiếu v1 trong lịch sử, chỉ đưa v2 vào tập tiếp nhận sau khi đã hợp lệ. Nếu thay đổi làm bộ điều kiện người có quyền đã duyệt không còn đúng, cập nhật phiên bản bộ điều kiện và xin chấp thuận lại; nếu chỉ thay phiên bản mà điều kiện không đổi và quyền đã bao phủ, ghi bằng chứng đánh giá, không tự khẳng định cần duyệt lại mọi thứ. Chưa xác định được thì chờ làm rõ trước cam kết, giữ nguồn theo quy trình.

**Bài 5.** Nhận gửi lại KEY-81 bằng cách tìm CHG-81 hiện có, không tạo yêu cầu mới. Xác nhận COM-B-902 theo CHG-81; truy vấn nguồn theo mã giao dịch và APT-A-501 để lấy trạng thái hủy, lý do, liên kết và xác nhận nhả nguồn lực. Khi chứng minh A đã nhả, ghi nhận bàn giao hoàn tất, cập nhật nhắc hẹn đích; không đặt lại nguồn hoặc hủy đích. Đối chiếu TR-81 độc lập ở hai sổ, tìm chứng từ cũ trước khi thử lại cùng khóa của hành động tiền; KEY-81 không thay khóa TR-81. Nếu chưa tra cứu được, giữ trạng thái chờ đối chiếu, giao người xử lý và hạn nội bộ; không báo thành công, không suy ra thất bại và không chạy bù mù. Chỉ chọn bù sau khi biết trạng thái thực và phương án được người có thẩm quyền chấp thuận, vì hủy lịch đích khi A đã nhả có thể làm người bệnh mất cả hai chỗ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng tên dịch vụ hoặc cùng tổ chức chưa đủ để dùng lịch đích?
2. Lịch đích đã xác nhận có tự tạo hoặc chuyển một lượt khám, chỉ định và kết quả từ A không? Vì sao?
3. HOLD-B-61 có hạn 15:10, nhưng COM-B-902 được cấp lúc 15:04:05. Đến 15:10 có được tự hủy APT-B-902 bằng bộ đếm giữ chỗ không?
4. Khi A từ chối nhả sau cam kết B, điều kiện nào cần biết trước khi chọn hủy B làm thao tác bù?
5. Vì sao trạng thái “bàn giao lịch hoàn tất” vẫn có thể đi cùng “tài chính đang chờ đối chiếu”?
6. Quyền chia sẻ bị thu hồi sau khi đã bàn giao có làm mất lịch sử quyền và chứng từ đã phát sinh không?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Còn phải xác minh ánh xạ được duyệt, hiệu lực danh mục, nguồn lực, giờ, hồ sơ, quyền và dự toán tại B. Tên hiển thị hoặc quan hệ cùng tổ chức không chứng minh các điều kiện đó.
2. Không. Lịch là đối tượng đặt hẹn; lượt, chỉ định và kết quả có nguồn phát hành, vòng đời và quyền riêng. Đổi lịch không cho phép viết lại lịch sử hay sao chép hiệu lực của các đối tượng đó.
3. Không. COM-B-902 chứng minh giữ chỗ đã chuyển thành cam kết; muốn hủy phải dùng hành động hủy có quyền và lưu vết riêng. Bộ đếm của chỗ tạm không được phá cam kết đã có.
4. Phải xác định A còn cam kết sử dụng được, nguồn lực nguồn còn được giữ, trạng thái thực hai đầu và thẩm quyền/phương án bù. Nếu A thực ra đã nhả hoặc lượt đã bắt đầu, không thể mặc định hủy B sẽ khôi phục được lịch A.
5. Hai trạng thái dùng bằng chứng khác nhau: lịch cần cam kết B và xác nhận nhả A; tiền cần chứng từ và xác nhận hai sổ. TR-81 chậm không làm mất cam kết lịch, nhưng cũng không cho phép ghi B đã nhận tiền.
6. Không. Cần áp dụng hạn chế truy cập tiếp theo và xử lý phụ thuộc theo quy trình tổ chức, đồng thời giữ bằng chứng lịch sử dưới quyền kiểm soát phù hợp. Xóa chứng từ hoặc lịch sử không chứng minh được quyền đã được sử dụng thế nào.

</details>

## Checklist trước khi xuất bản

- [ ] Có mã/phiên bản lịch nguồn và liên kết đúng người bệnh tại hai cơ sở; nghi trùng chuyển sang quy trình xác minh, không tự gộp.
- [ ] Dịch vụ B dùng ánh xạ đã duyệt, đúng hiệu lực; không suy từ tên gần giống hoặc đề xuất thay thế chuyên môn.
- [ ] Kiểm tra đủ tập nguồn lực, khoảng hẹn, múi giờ và hạn xác nhận hành chính tại B.
- [ ] Kiểm thử APT-X-90 còn hiệu lực phải chặn vì giao nhau 10:15–10:30; ngoại lệ chỉ dành cho cặp nguồn/đích của đúng giao dịch.
- [ ] Không nhả A trước COM-B-902; cam kết B không tự hết hạn theo HOLD-B-61.
- [ ] Dữ liệu, quyền hoặc dự toán thay đổi trước cam kết buộc chạy lại kiểm tra phụ thuộc và chấp thuận khi cần.
- [ ] Phản hồi chưa rõ có tra cứu trạng thái, người nhận và hạn đối chiếu; không bù hoặc tạo lại lịch theo suy đoán.
- [ ] Gửi lại KEY-81 không tạo lịch thứ hai; gửi lại TR-81 không chuyển/hoàn hoặc thu thêm một lần.
- [ ] Quyền điều phối, tiếp nhận, tài chính và đại diện được kiểm thử cả cho phép lẫn từ chối; tài liệu/kết quả giữ nguồn phát hành và phiên bản.
- [ ] Đối chiếu được giá B 1.200.000 = người bệnh 600.000 + bên chi trả dự kiến 600.000 đồng, không coi dự kiến là tiền nhận.
- [ ] Sau TR-81 thành công, A giữ 0, B nhận 300.000, người bệnh dự kiến còn nộp 300.000; nhánh hoàn không đồng thời ghi có B từ cùng khoản.
- [ ] Lịch sử nguồn không bị xóa, nhắc hẹn theo đích sau bàn giao; lỗi thông báo có tác vụ riêng, không tự hủy lịch.

## Tài liệu tham khảo

- [HL7 FHIR R4 Appointment](https://hl7.org/fhir/R4/appointment.html): tham khảo sự phân biệt giữa đặt hẹn và lượt diễn ra, giữa sẵn chỗ và khả năng đặt hẹn được chấp nhận. Không suy ra cơ chế bàn giao nguyên tử giữa hai cơ sở từ tài nguyên này.
- [HL7 FHIR R4 HealthcareService](https://hl7.org/fhir/R4/healthcareservice.html): tham khảo cách biểu diễn dịch vụ do tổ chức cung cấp tại địa điểm và liên hệ với lịch khả dụng. Không thay thế bảng ánh xạ danh mục nội bộ đã phê duyệt.
- [HL7 FHIR R4 Location](https://hl7.org/fhir/R4/location.html): tham khảo địa điểm và phân biệt với tổ chức quản lý. Một thay đổi địa điểm không tự đồng nghĩa thay đổi toàn bộ tổ chức hoặc trách nhiệm tài chính.
- [HL7 FHIR R4 CoverageEligibilityResponse](https://hl7.org/fhir/R4/coverageeligibilityresponse.html): tham khảo dữ liệu phản hồi quyền lợi và điều kiện liên quan, không dùng như cam kết thanh toán cho dữ kiện giả lập.

Các mã CHG-81, trạng thái chuyển giao, thời hạn giữ chỗ, giá và chính sách chuyển tạm thu trong bài là thiết kế minh họa. Khi áp dụng vào sản phẩm, BA cần xác nhận chúng với chủ quy trình của từng tổ chức; không coi ví dụ hoặc mô hình trao đổi dữ liệu là quy định pháp luật hay quy tắc bảo hiểm thật.
