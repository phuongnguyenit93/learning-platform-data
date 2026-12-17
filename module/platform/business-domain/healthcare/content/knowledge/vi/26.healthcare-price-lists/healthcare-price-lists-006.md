# Phụ thu được phép áp dụng và người có quyền phê duyệt

> **Trọng tâm bài học:** Đặc tả một khoản phụ thu hành chính giả lập bằng điều kiện áp dụng, đơn vị tính, phiên bản và quyết định đúng quyền, thay vì một ô nhập tiền tự do. **Nguyên tắc cốt lõi:** Tách người đề nghị khỏi người duyệt, gắn quyết định với đúng phiên bản yêu cầu và chỉ ghi một dòng hiệu lực cho một đối tượng tính; mọi điều chỉnh phải giữ liên kết đến dòng gốc.

> **Phạm vi bài học:** Phân tích điều kiện phát sinh, dữ liệu, phân quyền và dấu vết của phụ thu hành chính trong một hệ thống vận hành cơ sở y tế giả lập. Mọi mã, mức tiền, hạn mức, vai trò và quyết định dưới đây đều là giả định học tập. “Được phép” chỉ có nghĩa là thỏa bộ quy tắc giả lập đã được phê duyệt trong tình huống, không khẳng định quyền thu theo pháp luật, hợp đồng hay bảo hiểm. Bài không phải hướng dẫn lập hóa đơn, thu tiền thực tế, chẩn đoán hoặc điều trị.

## Mục tiêu học tập

- Phân biệt quy tắc phụ thu, yêu cầu áp dụng, quyết định phê duyệt và dòng chi phí phát sinh.
- Mô tả bộ điều kiện hợp lệ, đối tượng tính một lần, phiên bản và bằng chứng cần có.
- Lập ma trận quyền có phạm vi, hạn mức, thời hạn và tách người đề nghị khỏi người duyệt.
- Kiểm chứng ca trùng lịch, gộp hồ sơ, hủy dịch vụ đã thanh toán giả lập và điều chỉnh kết quả mà không sinh khoản trùng hoặc mất dấu vết.
- Đối chiếu phần người bệnh và bên chi trả giả lập chịu trước, sau một điều chỉnh.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một danh mục giá có thể mô tả giá dịch vụ nhưng vẫn chưa trả lời được các câu hỏi: khoản bổ sung nào được ghi nhận, trong hoàn cảnh nào, gắn với đối tượng nào, ai được đề nghị, ai được chấp thuận và phiên bản chính sách nào làm căn cứ. Nếu chỉ thêm ô “phụ thu” cho nhân viên nhập số, hệ thống sẽ không giải thích được vì sao hai lượt có cùng dịch vụ lại khác tổng tiền.

Trong phạm vi **BUSINESS_DOMAIN_HEALTHCARE**, các điểm bàn giao từ đặt lịch, tiếp nhận, quản lý lượt khám, chỉ định dịch vụ đến trả kết quả, cấp phát thuốc và đối chiếu chi phí có thể sử dụng các dữ liệu giá khác nhau. Bài này chỉ xét một khoản hành chính giả lập. Không dùng bệnh, kết quả chuyên môn, loại thuốc hay lựa chọn điều trị làm căn cứ đặt khoản phụ thu.

## 2. Phụ thu khác gì với các đối tượng xung quanh?

### 2.1. Tách khoản bổ sung khỏi giá gốc và quyết định giảm tiền

Trong mô hình của bài, **phụ thu hành chính** là khoản bổ sung có mã riêng, được dẫn xuất từ một quy tắc đã có hiệu lực. Khoản này không được ẩn bằng cách tăng đơn giá gốc của dịch vụ.

| Đối tượng | Câu hỏi mà đối tượng trả lời | Không được dùng thay thế |
|---|---|---|
| Dòng giá dịch vụ | Dịch vụ nào có mức giá nào tại phiên bản đang xét? | Lý do áp phụ thu |
| Quy tắc phụ thu | Khi nào khoản bổ sung đủ điều kiện, tính theo đơn vị nào? | Quyết định đồng ý cho một yêu cầu cụ thể |
| Yêu cầu áp dụng | Ai đề nghị khoản nào cho đối tượng nào, bằng chứng ở đâu? | Dòng chi phí đã được chấp nhận |
| Quyết định phê duyệt | Ai đồng ý hoặc từ chối phiên bản yêu cầu nào, trong phạm vi quyền nào? | Quyền tự tạo mã phụ thu mới |
| Dòng phụ thu giả lập | Khoản hợp lệ nào đã được ghi nhận vào bản đối chiếu? | Chứng minh tiền đã thực nhận |
| Miễn, giảm hoặc điều chỉnh | Vì sao số tiền đang đối chiếu thay đổi? | Sửa đè lịch sử của dòng ban đầu |

Một khoản giảm cũng cần căn cứ và quyền riêng. Người có quyền chấp thuận phụ thu không mặc nhiên có quyền sửa giá gốc, miễn khoản đã ghi nhận hoặc phê duyệt hoàn tiền.

### 2.2. Gắn đúng đối tượng nghiệp vụ y tế

- **Hồ sơ người bệnh:** đầu mối định danh; một người có thể từng có hai hồ sơ trùng cần được xem xét gộp. Bản thân việc có hồ sơ không phải sự kiện tính phụ thu.
- **Lịch hẹn:** kế hoạch đến cơ sở. Hai bản ghi lịch hẹn có thể cùng trỏ đến một nhu cầu; không suy ra hai lần thực hiện yêu cầu hành chính.
- **Lượt khám:** lần tiếp nhận và xử lý vận hành. Đây là ngữ cảnh, không luôn là đơn vị tính của mọi khoản.
- **Chỉ định dịch vụ:** yêu cầu thực hiện dịch vụ được gắn với lượt. Bài không phân tích sự phù hợp chuyên môn của chỉ định.
- **Kết quả:** đầu ra có định danh và phiên bản. Điều chỉnh kết quả có lưu vết không tự sinh khoản phụ thu.
- **Yêu cầu hành chính bổ sung:** đối tượng riêng trong tình huống, có mã, trạng thái, người đề nghị và đầu ra hành chính. Đây mới là đơn vị tính của khoản ví dụ.

Nếu một yêu cầu hành chính liên quan ba chỉ định, quy tắc “một lần cho một yêu cầu” vẫn chỉ cho một khoản phụ thu. Không nhân ba chỉ vì có ba dòng dịch vụ.

## 3. Bộ quy tắc giả lập và ranh giới được áp dụng

Cơ sở giả lập **An Hòa Mô Phỏng**, chi nhánh `CN-A`, sử dụng chính sách `PC-HC-03`. Không coi tên cơ sở hoặc chính sách này là thông tin về một đơn vị có thật.

### 3.1. Quy tắc dùng xuyên suốt bài

| Thuộc tính | Giá trị giả lập |
|---|---|
| Mã phụ thu | `PT-HC-01` |
| Tên hiển thị | Xử lý một bộ tài liệu hành chính bổ sung theo yêu cầu |
| Phiên bản quy tắc | `R3` thuộc chính sách `PC-HC-03` |
| Đơn vị tính | Một yêu cầu hành chính bổ sung hợp lệ, không tính theo số chỉ định hoặc phiên bản kết quả |
| Mức tiền mô phỏng | Cố định 20.000 đồng/yêu cầu; không dùng phần trăm hoặc làm tròn trong ca này |
| Cơ sở tính | Yêu cầu phát sinh ngoài bộ tài liệu hành chính tiêu chuẩn đã định nghĩa trong tình huống |
| Đối tượng chịu tiền | Người bệnh chịu toàn bộ 20.000 đồng theo giả định của đề; không phân bổ khoản này cho bên bảo hiểm giả lập |
| Mốc chọn phiên bản | Thời điểm ghi nhận yêu cầu hành chính `requested_at`, theo múi giờ `Asia/Ho_Chi_Minh` |
| Hiệu lực giả lập của R3 | Từ 01/01/2026 đến trước 01/01/2027; phải có phiên bản quy tắc hợp lệ tại mốc chọn |
| Điều kiện ghi nhận dòng chi phí | Yêu cầu còn hiệu lực, đủ bằng chứng, đã được duyệt đúng quyền và chưa có dòng hiệu lực cùng đơn vị tính |
| Điều kiện điều chỉnh giảm toàn bộ | Yêu cầu bị hủy trước khi hoàn thành đầu ra hành chính, có quyết định điều chỉnh riêng theo chính sách giả lập |

Bộ tài liệu tiêu chuẩn trong đề là bộ được cấp trong luồng hành chính thông thường và không mang `PT-HC-01`. Chỉ yêu cầu bổ sung tách biệt, có bằng chứng đề nghị và xác nhận thông tin khoản tiền giả lập, mới được xem xét. Việc người bệnh xác nhận đã nhận thông tin không thay thế quyết định phê duyệt nội bộ và không chứng minh quyền thu ngoài tình huống.

### 3.2. Điều kiện kết hợp, không phải danh sách chọn một

Một yêu cầu chỉ có thể đi tiếp khi **đồng thời** đáp ứng:

1. Mã phụ thu thuộc danh mục cho phép của `CN-A`, đúng phiên bản hiệu lực tại mốc chọn.
2. Có định danh yêu cầu hành chính, liên kết lượt và hồ sơ, không phải ghi chú tự do trên lịch hẹn.
3. Có bằng chứng yêu cầu bổ sung, tách được khỏi tài liệu tiêu chuẩn và khỏi công việc sửa lỗi của cơ sở.
4. Số lượng bằng một, mức tiền đúng 20.000 đồng, loại tiền thống nhất.
5. Chưa có dòng phụ thu hiệu lực cùng khóa nghiệp vụ; yêu cầu gửi lại không được tạo dòng thứ hai.
6. Người đề nghị và người duyệt khác nhau; quyền duyệt còn hiệu lực tại lúc quyết định.
7. Quyết định duyệt khớp chính xác phiên bản yêu cầu sẽ ghi nhận, bao gồm khoản tiền và bên chịu tiền.
8. Không còn tình trạng chờ xác minh định danh, tranh chấp đối tượng hoặc yêu cầu hủy đang mở.

Thiếu dữ liệu trả về trạng thái **chờ bổ sung** hoặc **chờ xác minh**, không ngầm hiểu là đủ điều kiện. Mã ngoài danh mục bị từ chối trong mô hình; không chuyển thành “phụ thu khác” để vượt kiểm soát.

### 3.3. Những lý do không tạo quyền áp dụng trong tình huống

Các trường hợp sau không đủ điều kiện cho `PT-HC-01`: hai lịch hẹn trùng, nhập sai thông tin hành chính, gộp hồ sơ trùng, sửa lỗi tài liệu của cơ sở, điều chỉnh kết quả, hoặc một nhân viên muốn tăng khoản thu nhưng không chỉ ra yêu cầu bổ sung hợp lệ. Đây là ranh giới của chính sách học tập, không phải kết luận về mọi cơ sở thực tế.

## 4. Ai có quyền làm gì?

### 4.1. Phân biệt phê duyệt danh mục với phê duyệt từng yêu cầu

Quy trình giả lập tách hai cấp:

- **Cấp chính sách:** người soạn đề xuất mã, điều kiện, mức tiền và đơn vị tính; người rà soát độc lập chấp thuận phiên bản trước khi người có quyền công bố cho sử dụng.
- **Cấp yêu cầu:** nhân viên đề nghị áp dụng một quy tắc có sẵn cho một trường hợp cụ thể; người có thẩm quyền xem dữ kiện và ra quyết định.

Chấp thuận một trường hợp không sửa được quy tắc R3. Muốn thay mức 20.000 đồng phải có phiên bản chính sách mới trong bài toán thiết kế, không sửa trực tiếp giá trị của trường hợp đã duyệt.

### 4.2. Ma trận vai trò giả lập

| Vai trò | Được làm trong phạm vi được giao | Không được làm |
|---|---|---|
| Nhân viên tiếp nhận | Lập yêu cầu, chọn mã có sẵn, bổ sung bằng chứng và xem trạng thái ở chi nhánh mình | Tự duyệt yêu cầu do mình lập; tự nhập mức ngoài danh mục |
| Quản lý vận hành `CN-A` | Duyệt yêu cầu hợp lệ tối đa 20.000 đồng/yêu cầu thuộc chi nhánh, nếu không là người đề nghị | Sửa mức tiền của R3; duyệt ngoài chi nhánh; duyệt khi quyền đã hết hạn |
| Quản lý tài chính giả lập | Rà soát chính sách; xử lý yêu cầu trong phạm vi được cấp; phê duyệt đề xuất điều chỉnh thuộc hạn mức riêng | Biến một mã bị cấm thành hợp lệ bằng ghi chú; bỏ qua tách biệt người đề nghị và người duyệt |
| Người công bố danh mục | Công bố phiên bản đã có phê duyệt chính sách phù hợp | Tự soạn rồi tự phê duyệt toàn bộ phiên bản của mình |
| Nhân viên đối chiếu | Xem dòng đã được chấp nhận và các quyết định điều chỉnh phục vụ đối chiếu mô phỏng | Dùng quyền xem để phê duyệt hoặc sửa lịch sử |
| Kiểm soát viên | Xem căn cứ, lịch sử quyết định và chuỗi điều chỉnh được cấp quyền | Tạo hay duyệt khoản tiền chỉ vì có quyền kiểm tra |

Ma trận này không gán quyền theo chức danh ngoài đời. Trong thiết kế, một tài khoản có chức danh “quản lý” vẫn phải có bản ghi phân quyền cụ thể. Không cho phép chính tài khoản đề nghị chuyển sang vai trò khác để tự duyệt.

### 4.3. Quyền phải có phạm vi và thời hạn

Một bản ghi quyền duyệt cần thể hiện: tài khoản, vai trò, chi nhánh, nhóm phụ thu, hành động, hạn mức mỗi yêu cầu, khoảng hiệu lực và người phê duyệt việc cấp quyền. Nếu có ủy quyền, lưu người ủy quyền, người nhận, thời hạn và phạm vi không vượt quyền gốc.

Trong ca của bài, quản lý vận hành được duyệt `PT-HC-01` tối đa 20.000 đồng. Yêu cầu 25.000 đồng không hợp lệ vì sai R3; chuyển lên cấp cao hơn cũng không làm số tiền đó hợp lệ. Với một mã giả lập khác đã có mức hợp lệ cao hơn, hệ thống mới xem tiếp tuyến duyệt được cấu hình cho mã đó. Bài không định nghĩa hoặc cho phép tự tạo mã khác.

Quyền duyệt **điều chỉnh giảm** là hành động riêng. Giả định người quản lý tài chính được cấp quyền duyệt điều chỉnh của yêu cầu trong ca mẫu; nhân viên đối chiếu lập đề xuất, không tự duyệt đề xuất đó. Đây là luồng kiểm soát mô phỏng, không phải thẩm quyền hoàn tiền thực tế.

Nếu quyền bị thu hồi trước lúc quyết định, chặn quyết định mới. Nếu quyền có hiệu lực khi một quyết định cũ được tạo, việc thu hồi về sau không tự xóa sự kiện lịch sử ấy. Trường hợp có nghi vấn cần luồng rà soát riêng và dấu vết riêng.

## 5. Trạng thái và điểm kiểm soát trong hành trình

```mermaid
flowchart TD
    A["Nhân viên lập yêu cầu hành chính"] --> B{"Đủ dữ kiện và đúng R3?"}
    B -- Không --> C["Chờ bổ sung hoặc từ chối có lý do"]
    B -- Có --> D{"Định danh rõ và chưa có khoản trùng?"}
    D -- Không --> E["Chờ xác minh hoặc trả lại dòng đã tồn tại"]
    D -- Có --> F["Chờ người có quyền duyệt"]
    F --> G{"Quyền, phạm vi, phiên bản khớp?"}
    G -- Không --> H["Không chấp nhận quyết định mới"]
    G -- Có --> I{"Đồng ý?"}
    I -- Không --> J["Từ chối và giữ lý do"]
    I -- Có --> K["Đã duyệt phiên bản yêu cầu"]
    K --> L{"Kiểm tra lại trước ghi nhận"}
    L -- Có thay đổi hoặc đã hủy --> M["Chặn ghi nhận và yêu cầu xem xét lại"]
    L -- Hợp lệ --> N["Ghi một dòng phụ thu giả lập"]
    N --> O{"Có yêu cầu điều chỉnh?"}
    O -- Có --> P["Luồng điều chỉnh riêng và liên kết dòng gốc"]
```

Mỗi lần chuyển trạng thái cần nêu được người hoặc tiến trình thực hiện, thời điểm, dữ kiện đầu vào và mã lý do. “Đã duyệt” không đồng nghĩa “đã ghi nhận chi phí”, “đã thu tiền” hay “đã hoàn thành đầu ra hành chính”. Những trạng thái này thuộc các đối tượng khác nhau.

Một yêu cầu bị sửa sau khi đã duyệt phải có phiên bản mới. Nếu sửa chi nhánh, mã phụ thu, đối tượng tính, số lượng, mức tiền, bên chịu hoặc bằng chứng trọng yếu, quyết định cũ không đủ để ghi nhận phiên bản mới. Hệ thống lưu quyết định cũ và chỉ ra rằng cần duyệt lại.

Tại bước ghi nhận, việc kiểm tra điều kiện và tạo dòng phải cho kết quả nghiệp vụ một lần. Hai thao tác đồng thời không được cùng tạo hai dòng hiệu lực. Yêu cầu được gửi lại với cùng mã thao tác trả về kết quả trước đó; một thao tác khác vẫn phải kiểm tra khóa duy nhất theo đối tượng tính. Không chỉ dựa vào khóa gửi lại để phát hiện hai lịch hẹn khác mã nhưng cùng nhu cầu.

## 6. Dữ liệu tối thiểu để giải thích được quyết định

| Nhóm dữ liệu | Trường gợi ý | Mục đích kiểm chứng |
|---|---|---|
| Căn cứ chính sách | `surcharge_code`, `rule_version`, `policy_id`, `effective_from`, `effective_to`, `version_basis` | Vì sao dùng đúng phiên bản tại mốc nghiệp vụ |
| Đối tượng | `patient_record_id`, `encounter_id`, `admin_request_id`, danh sách chỉ định liên quan | Khoản gắn với nhu cầu nào, không trộn lịch hẹn với lượt |
| Số tiền | `quantity`, `unit`, `fixed_amount`, `currency`, `payer_allocation` | Đúng đơn vị tính và tổng phần từng bên chịu |
| Đề nghị | `request_version`, `requested_by`, `requested_at`, `reason_code`, `evidence_ref` | Ai đề nghị và căn cứ có đủ không |
| Phê duyệt | `decision_id`, `decision`, `reviewed_request_version`, `approved_by`, `decided_at`, `authority_snapshot_ref` | Quyết định khớp phiên bản, người và quyền tại thời điểm quyết định |
| Chống trùng | `business_key`, `operation_id`, `original_line_id` | Một yêu cầu không sinh nhiều dòng hiệu lực |
| Điều chỉnh | `adjustment_id`, `original_line_id`, `adjustment_reason`, `adjustment_decision_id` | Tái dựng số trước và sau, không sửa đè |
| Ghi vết | Sự kiện, tác nhân, thời điểm, đối tượng/phiên bản, kết quả, mã lý do, mã tương quan | Truy vết cả thao tác thành công lẫn bị chặn |

`authority_snapshot_ref` trỏ đến bằng chứng về quyền đã được dùng khi ra quyết định; không chỉ hiển thị vai trò hiện tại của tài khoản. `evidence_ref` trỏ đến tài liệu được bảo vệ theo quyền, không chép nội dung hồ sơ hoặc kết quả vào phần mô tả phụ thu.

Khóa nghiệp vụ có thể được mô tả ở mức phân tích là: chi nhánh + yêu cầu hành chính chuẩn hóa + mã phụ thu + loại dòng hiệu lực. Phiên bản quy tắc được lưu như căn cứ, nhưng thay R3 bằng R4 không được biến cùng một yêu cầu thành cơ hội tạo thêm khoản. Những trường hợp điều chỉnh phải đi theo liên kết dòng gốc, không xóa khóa chống trùng để tạo lại.

## 7. Sản phẩm mẫu: một yêu cầu, hai lịch hẹn và một lần hủy

### 7.1. Dữ kiện ban đầu

Mọi số tiền dưới đây là đồng giả lập. Không diễn giải tỷ lệ này thành quyền lợi bảo hiểm thực tế.

- Người bệnh giả lập `NB-026` có hai bản ghi hồ sơ nghi trùng `HS-026A`, `HS-026B` và hai lịch hẹn `LH-101`, `LH-102` cho cùng nhu cầu.
- Nhân viên có quyền xác minh hoàn tất xem xét, người có thẩm quyền riêng chấp thuận gộp về `HS-026A`; giữ ánh xạ và lịch sử của `HS-026B`. Quyền duyệt phụ thu không được dùng để duyệt gộp hồ sơ.
- Lượt `LK-201` được xác nhận là ngữ cảnh duy nhất của ca này. Hai lịch hẹn vẫn có lịch sử xử lý trùng, không tạo hai lượt chi phí cho cùng sự kiện.
- Hai chỉ định dịch vụ hành chính được ký hiệu `CD-A`, `CD-B`. Đây chỉ là mã đối tượng của luồng vận hành, không mô tả nội dung chẩn đoán hay điều trị.
- `CD-A` có giá mô phỏng 900.000 đồng: người bệnh 300.000 đồng, bên bảo hiểm giả lập dự kiến 600.000 đồng.
- `CD-B` có giá mô phỏng 300.000 đồng: người bệnh 100.000 đồng, bên bảo hiểm giả lập dự kiến 200.000 đồng.
- Có một yêu cầu hành chính bổ sung `HC-501`, gắn với `LK-201`; đủ bằng chứng độc lập với việc sửa trùng và đã xác minh không phải công việc khắc phục lỗi. Thời điểm đề nghị 10/06/2026 thuộc hiệu lực R3.
- Nhân viên `NV-11` lập yêu cầu; quản lý vận hành `QL-02` khác tài khoản và có quyền đúng phạm vi tại lúc duyệt. Khoản 20.000 đồng được duyệt cho phiên bản 1 của `HC-501`.

Trong thời gian chờ xác minh hai hồ sơ trùng, yêu cầu phụ thu bị giữ ở trạng thái chờ, chưa được ghi nhận. Sau khi có quyết định gộp phù hợp và liên kết về đúng lượt, hồ sơ yêu cầu được kiểm tra lại rồi mới chuyển duyệt. Không tự động gộp chỉ dựa trên trùng tên.

### 7.2. Dòng tiền giả lập trước hủy

Hệ thống ghi đúng một dòng `PT-HC-01` cho `HC-501`. Một thông điệp gửi lại từ `LH-102` trỏ cùng yêu cầu không tạo thêm 20.000 đồng.

| Thành phần | Tổng nghĩa vụ mô phỏng | Người bệnh chịu | Bảo hiểm giả lập dự kiến chịu |
|---|---:|---:|---:|
| `CD-A` | 900.000 | 300.000 | 600.000 |
| `CD-B` | 300.000 | 100.000 | 200.000 |
| `PT-HC-01` cho `HC-501` | 20.000 | 20.000 | 0 |
| **Tổng** | **1.220.000** | **420.000** | **800.000** |

Giả định sổ mô phỏng đã ghi nhận người bệnh nộp 420.000 đồng. Bên bảo hiểm chưa chuyển tiền; 800.000 đồng vẫn chỉ là phần dự kiến theo dữ kiện đề bài, không phải tiền thực nhận hoặc khoản đã được bên bảo hiểm xác nhận.

### 7.3. Nhánh hủy và đối chiếu sau hủy

Sau đó `CD-B` bị hủy theo một quyết định nghiệp vụ riêng. Đồng thời, **toàn bộ `HC-501` bị hủy trước khi đầu ra hành chính bổ sung hoàn thành**; không còn yêu cầu bổ sung tiếp tục sử dụng khoản này cho `CD-A`. Chính sách giả lập cho phép đề xuất điều chỉnh giảm hết 20.000 đồng trong điều kiện đó.

Nhân viên đối chiếu lập đề xuất điều chỉnh, người quản lý tài chính có quyền riêng phê duyệt. Sổ mô phỏng lưu các dòng âm liên kết đến dòng gốc, không xóa dấu vết khoản đã được duyệt trước đó.

| Biến động | Tổng | Người bệnh | Bảo hiểm giả lập dự kiến |
|---|---:|---:|---:|
| Trước hủy | 1.220.000 | 420.000 | 800.000 |
| Điều chỉnh `CD-B` | -300.000 | -100.000 | -200.000 |
| Điều chỉnh `PT-HC-01` | -20.000 | -20.000 | 0 |
| **Sau điều chỉnh** | **900.000** | **300.000** | **600.000** |

Chênh lệch phần người bệnh là 420.000 − 300.000 = **120.000 đồng**. Đó là số tiền đề xuất hoàn trong ca học tập, chưa phải sự kiện đã hoàn. Chỉ khi có sự kiện hoàn thành hoàn tiền giả lập mới ghi số đã hoàn 120.000 đồng và tiền giữ ròng 300.000 đồng. Việc giảm phần bảo hiểm dự kiến 200.000 đồng không sinh hoàn tiền cho bên bảo hiểm vì đề xác định bên này chưa nộp tiền.

Nếu chỉ hủy `CD-B` nhưng `HC-501` vẫn còn hiệu lực hoặc đầu ra đã hoàn thành, không được dùng kết quả 120.000 đồng của nhánh trên. Hệ thống cần kiểm tra điều kiện riêng của phụ thu và chuyển rà soát nếu đề chưa cho quy tắc cho tình huống đó.

### 7.4. Nhánh điều chỉnh kết quả

Một kết quả của `CD-A` có phiên bản `KQ-A/v1`, sau đó được sửa thành `KQ-A/v2` theo luồng được cấp quyền riêng. Giữ quan hệ thay thế và lý do chỉnh sửa; người xem chỉ thấy nội dung trong phạm vi quyền của mình. Sự kiện này không tái mở `HC-501`, không tạo phụ thu mới và không thay phần chịu tiền của hai bên.

Trạng thái đã duyệt phụ thu không cấp quyền đọc nội dung kết quả. Màn hình tài chính chỉ cần tham chiếu định danh và sự kiện liên quan, không cần chứa dữ liệu chuyên môn.

### 7.5. Điểm nghiệm thu của ca

- Có hai lịch hẹn nhưng chỉ một nhu cầu đã xác minh, một `HC-501` và một dòng phụ thu gốc.
- Quyết định duyệt chỉ ra phiên bản yêu cầu, tài khoản duyệt và quyền hợp lệ tại lúc quyết định.
- Truy được ánh xạ hồ sơ sau gộp mà không mất bản ghi liên quan trước gộp.
- Trước hủy: 1.220.000 = 420.000 + 800.000; sau hủy: 900.000 = 300.000 + 600.000.
- Đề xuất hoàn 120.000 đồng được phân biệt với số đã hoàn; không gán phần dự kiến bảo hiểm thành tiền đã nhận.
- Việc sửa kết quả không tạo thêm phụ thu; nội dung chuyên môn không lộ qua nhật ký tài chính.

### 7.6. Vì sao chọn thiết kế này?

1. **Khóa theo yêu cầu hành chính chuẩn hóa:** Hai lịch hẹn không phải hai đối tượng tính. Khóa `CN-A + HC-501 + PT-HC-01 + dòng gốc` giữ một dòng phụ thu gốc ngay cả khi thông điệp gửi lại mang mã thao tác khác; phiên bản quy tắc được giữ làm căn cứ, không dùng để lách chống trùng.
2. **Duyệt một phiên bản, không duyệt chung cả hồ sơ:** Quyết định của `QL-02` chỉ bao phủ phiên bản 1, mức 20.000 đồng và người bệnh chịu tiền. Cách này ngăn việc sửa bằng chứng hoặc phần chịu tiền sau duyệt mà vẫn dùng quyết định cũ; bản sửa phải được xem xét lại.
3. **Tách nghĩa vụ khỏi chuyển tiền:** Hai bảng đối chiếu mô tả phần từng bên chịu, còn sự kiện nhận và hoàn tiền là bản ghi riêng. Nhờ vậy giảm 200.000 đồng bảo hiểm dự kiến không bị biến thành hoàn tiền cho bên chưa nộp.
4. **Giữ lịch sử và giới hạn dữ liệu:** Quyết định gộp hồ sơ, dòng âm và quan hệ `KQ-A/v2` thay `KQ-A/v1` đều có liên kết riêng. Người đối chiếu thấy đủ định danh và căn cứ tài chính mà không nhận quyền xem nội dung kết quả.

### 7.7. Bộ tiêu chí chấp nhận đầu-cuối

Bộ dưới đây cùng bảng quy tắc, ma trận quyền và bảng đối chiếu là đầu ra đặc tả của ca. Mọi “ghi nhận”, “nhận tiền” và “hoàn tiền” trong các tiêu chí đều là sự kiện mô phỏng.

| Mã | Given: điều kiện có sẵn | When: sự kiện kiểm chứng | Then: đầu ra phải quan sát được |
|---|---|---|---|
| AC-01 | `HS-026A/B` còn chờ xác minh, yêu cầu `HC-501` chưa xác định đúng liên kết lượt | Nhân viên đề nghị ghi phụ thu | Giữ chờ xác minh, không tạo dòng; lưu mã lý do và tác nhân, không tự gộp hồ sơ |
| AC-02 | Có quyết định gộp đúng thẩm quyền, liên kết `LK-201`, bằng chứng đủ, `HC-501/v1` đúng R3 và `QL-02` có quyền | `QL-02` duyệt rồi hệ thống kiểm tra lại trước ghi nhận | Tạo đúng một dòng 20.000 đồng người bệnh chịu, lưu quyết định đúng phiên bản; tổng 1.220.000 = 420.000 + 800.000 |
| AC-03 | Dòng gốc của `HC-501` đã tồn tại | Thông điệp từ `LH-102` gửi lại cùng mã thao tác hoặc dùng mã thao tác mới nhưng cùng đối tượng tính | Cùng mã trả kết quả trước; mã mới tra dòng gốc theo khóa nghiệp vụ. Không tạo thêm dòng hay tăng tổng |
| AC-04 | Một yêu cầu đang chờ ghi nhận chỉ có quyết định cho v1 | Bằng chứng trọng yếu bị sửa thành v2 | Giữ quyết định v1 làm lịch sử, chặn ghi v2 và yêu cầu duyệt lại; không coi trạng thái đã duyệt là bao phủ bản sửa |
| AC-05 | `CD-B` và toàn bộ `HC-501` bị hủy trước khi đầu ra bổ sung hoàn thành, điều chỉnh được duyệt đúng quyền riêng | Ghi các điều chỉnh liên kết dòng gốc | Tổng còn 900.000 = 300.000 + 600.000; đề xuất hoàn 120.000 đồng, số đã hoàn vẫn 0 nếu chưa có sự kiện hoàn; không xóa dòng cũ |
| AC-06 | Sau AC-05 đã có đề xuất 120.000 đồng nhưng chưa có sự kiện hoàn | Sổ mô phỏng nhận sự kiện hoàn thành hoàn tiền hợp lệ cho đúng đề xuất | Ghi đã hoàn 120.000 đồng, tiền giữ ròng 300.000 đồng; lưu liên kết sự kiện, không hoàn phần bảo hiểm chưa nhận |
| AC-07 | `KQ-A/v1` có bản thay thế v2 được xử lý đúng quyền riêng | Nhân viên tài chính mở đối chiếu sau sửa kết quả | Không phát sinh phụ thu mới hoặc đổi phần chịu tiền; chỉ thấy định danh/quan hệ phiên bản được cấp quyền, không thấy nội dung kết quả |

Nhánh AC-05 chỉ đúng khi **cả `CD-B` và toàn bộ `HC-501`** bị hủy theo dữ kiện ở mục 7.3. Hủy riêng một chỉ định không đủ để áp kết quả tài chính của nhánh này.

## Lỗi thường gặp và cách sửa

| Tình huống hoặc lỗi | Hậu quả vận hành | Cách làm rõ yêu cầu trong mô hình |
|---|---|---|
| Nhập phụ thu vào ô ghi chú với số tùy ý | Không biết căn cứ hay người chịu | Chọn mã và phiên bản; số tiền dẫn xuất từ R3, có quyết định khớp |
| Nhân số lượng theo số chỉ định | Một yêu cầu bị tính nhiều lần | Khóa rõ đơn vị một yêu cầu hành chính, không phải một dòng dịch vụ |
| Hai nhân viên ghi nhận cùng lúc | Hai khoản hợp lệ bề ngoài | Yêu cầu một dòng hiệu lực theo khóa nghiệp vụ và xử lý tranh chấp đồng thời |
| Cùng tài khoản đổi vai trò để duyệt | Tự phê duyệt bị che khuất | So sánh định danh tài khoản đề nghị và duyệt, không chỉ tên vai trò |
| Người duyệt chỉ có quyền ở `CN-B` | Khoản tại `CN-A` được duyệt sai phạm vi | Kiểm tra chi nhánh, mã, hạn mức, hành động và thời hạn |
| Sửa người chịu tiền sau phê duyệt | Quyết định không còn đúng dữ kiện | Tạo phiên bản yêu cầu mới, duyệt lại và giữ quyết định cũ |
| Cập nhật danh mục rồi tính lại khoản cũ | Mất giải thích giá tại thời điểm phát sinh | Giữ bản chụp căn cứ R3; thay đổi lịch sử bằng luồng điều chỉnh riêng |
| Gộp hồ sơ rồi cộng toàn bộ dòng cũ | Khoản trùng được hợp thức hóa | Rà soát sự kiện và đối tượng tính; giữ nguyên nguồn, liên kết điều chỉnh có duyệt |
| Hủy một dịch vụ và tự xóa mọi phụ thu | Có thể xóa khoản không liên quan | Xét liên kết, trạng thái đầu ra, điều kiện hủy của từng yêu cầu |
| Lưu nội dung kết quả trong lý do tài chính | Lộ thông tin không cần thiết | Dùng mã lý do và tham chiếu được bảo vệ; giới hạn trường hiển thị |

Nếu có mất kết nối khi gửi quyết định duyệt, màn hình cần tra cứu kết quả theo mã thao tác và phiên bản, không đề nghị người dùng bấm lại như thể chưa có quyết định. Nếu điều kiện nguồn thay đổi giữa lúc duyệt và lúc ghi nhận, chặn ghi nhận và nêu điều kiện đã thay đổi thay vì dùng trạng thái “đã duyệt” như bảo đảm vĩnh viễn.

## Bài thực hành

Các bài dưới đây độc lập, dùng R3 và các giả định đã công bố; không cộng số liệu giữa các bài hoặc vào ca mẫu. Thứ tự đi từ kiểm tra đơn vị tính đến thiết kế kiểm soát phiên bản và ghi nhận đồng thời.

### Bài 1: trùng đối tượng tính

`HC-602` có hai chỉ định liên quan. Nhân viên đề nghị 40.000 đồng vì cho rằng 20.000 đồng nhân hai. Quản lý tài chính đồng ý bằng ghi chú. Hãy giải thích vì sao ghi chú không làm yêu cầu hợp lệ và mô tả kết quả xử lý mong đợi, gồm mức đúng theo R3, trạng thái xử lý và cách lưu bản sửa.

### Bài 2: đúng mức nhưng sai quyền

Yêu cầu `HC-601` ở `CN-A`, áp đúng R3, đủ bằng chứng và giá 20.000 đồng. Người duyệt `QL-07` chỉ có quyền tại `CN-B`. Người này chưa từng lập yêu cầu. Hãy xác định yêu cầu có được ghi nhận không, phải lưu lý do gì và dữ liệu nào cần kiểm tra khi chuyển đến người khác. Đầu ra là kết luận chặn/cho qua cùng danh sách kiểm tra quyền người thay thế.

### Bài 3: phân biệt số điều chỉnh với tiền hoàn

Một ca độc lập có dịch vụ giả lập 500.000 đồng, người bệnh chịu 200.000 đồng và bên bảo hiểm dự kiến chịu 300.000 đồng. Có thêm một `PT-HC-01` 20.000 đồng do người bệnh chịu. Người bệnh đã nộp 220.000 đồng; bảo hiểm chưa nộp. Dịch vụ tiếp tục thực hiện, nhưng toàn bộ yêu cầu hành chính bổ sung bị hủy trước khi hoàn thành và việc giảm phụ thu đã được duyệt đúng quyền. Tính tổng sau giảm, phần từng bên chịu, số đề xuất hoàn và số đã hoàn khi chưa có sự kiện hoàn tiền. Không cộng số của bài này vào ca xuyên suốt.

### Bài 4: đặc tả ghi nhận khi yêu cầu đổi phiên bản

Yêu cầu `HC-604` ở `CN-A`, lập ngày 20/09/2026 theo R3, người bệnh chịu 20.000 đồng, liên kết một lượt đã xác minh. Quyết định hợp lệ `QD-604` chỉ duyệt v1. Trước khi có dòng chi phí, bằng chứng trọng yếu được sửa thành v2; số tiền không đổi. Hai thông điệp `OP-41`, `OP-42` khác mã thao tác cùng xin ghi v2. Sau khi cả hai được xử lý, một người khác người lập, có quyền phù hợp, duyệt v2; hai thông điệp mới `OP-43`, `OP-44` đến đồng thời cho v2. Các điều kiện còn lại vẫn hợp lệ. Kết quả `KQ-604/v1` cũng có bản thay thế v2 theo quyền riêng, không phải yêu cầu hành chính mới.

Hãy lập: (a) bảng kết quả cho hai đợt thông điệp và số dòng hiệu lực; (b) khóa nghiệp vụ chống trùng; (c) bốn tiêu chí Given–When–Then bao phủ bản duyệt cũ, đồng thời, gửi lại và quyền xem kết quả; (d) danh sách dữ liệu ghi vết tối thiểu. Không thiết kế thêm một khoản thu hoặc tự diễn giải nội dung kết quả.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** Đơn vị tính của R3 là một yêu cầu hành chính, không phải một chỉ định. Số đúng theo dữ kiện là 20.000 đồng; yêu cầu 40.000 đồng không đúng quy tắc. Ghi chú của quản lý không đổi được R3. Trả yêu cầu để sửa có phiên bản và duyệt đúng dữ kiện; không ghi hai dòng 20.000 đồng cho cùng `HC-602` để lách kiểm tra.

**Bài 2:** Chưa được ghi nhận bằng quyết định của `QL-07`. Ghi kết quả chặn do quyền ngoài chi nhánh, đối tượng và phiên bản được xem xét; không cần đọc dữ liệu chuyên môn. Người duyệt thay thế phải khác người đề nghị, có quyền tại `CN-A`, đúng mã, hành động, hạn mức và hiệu lực tại thời điểm quyết định. Việc chuyển xử lý giữ lịch sử lần bị chặn.

**Bài 3:** Trước giảm tổng là 520.000 đồng, người bệnh 220.000 đồng, bảo hiểm dự kiến 300.000 đồng. Sau giảm phụ thu tổng còn 500.000 đồng, người bệnh 200.000 đồng, bảo hiểm dự kiến 300.000 đồng. Số đề xuất hoàn là 20.000 đồng; số đã hoàn vẫn bằng 0 khi chưa có sự kiện hoàn tiền. Chưa được ghi tiền giữ ròng là 200.000 đồng trong khi sổ mô phỏng vẫn giữ 220.000 đồng và còn nghĩa vụ xử lý chênh lệch 20.000 đồng.

**Bài 4:**

| Đợt | Kết quả mong đợi | Số dòng phụ thu gốc hiệu lực sau đợt |
|---|---|---:|
| `OP-41`, `OP-42` cho v2 khi chỉ có quyết định v1 | Cả hai bị chặn do không khớp phiên bản được duyệt, yêu cầu chờ duyệt lại | 0 |
| `OP-43`, `OP-44` sau duyệt v2 hợp lệ | Một thao tác tạo dòng 20.000 đồng; thao tác còn lại trả tham chiếu cùng dòng, không phụ thuộc thao tác nào thắng | 1 |

Khóa nghiệp vụ là `CN-A + HC-604 + PT-HC-01 + dòng gốc`, không gồm mã thao tác, phiên bản yêu cầu hay phiên bản quy tắc như một cách tạo thêm khoản. Hai mã thao tác khác nhau vẫn bị ràng buộc bởi một đối tượng tính.

1. **Given** v2 chưa được duyệt; **When** dùng `QD-604` để ghi v2; **Then** chặn vì `reviewed_request_version = v1`, lưu lý do và không tạo dòng. Số tiền không đổi không làm bằng chứng mới tự được duyệt.
2. **Given** v2 đã được duyệt và chưa có dòng; **When** `OP-43/44` đến đồng thời; **Then** chỉ một dòng hiệu lực 20.000 đồng, cả hai kết quả trỏ được cùng định danh dòng. Điều kiện duy nhất phải được bảo toàn trong lúc ghi nhận.
3. **Given** một thao tác trong đợt hai đã hoàn tất; **When** gửi lại đúng mã thao tác và cùng nội dung; **Then** trả kết quả đã lưu, không ghi thêm. Cơ chế này giải quyết gửi lại nhưng không thay thế khóa nghiệp vụ cho hai mã khác nhau.
4. **Given** nhân viên chỉ có quyền đối chiếu; **When** xem sự kiện `KQ-604/v2` thay v1; **Then** không mở nội dung kết quả, không tạo phụ thu, vẫn giữ liên kết phiên bản trong phạm vi quyền. Thẩm quyền kết quả độc lập với thẩm quyền tài chính.

Dấu vết tối thiểu gồm yêu cầu và phiên bản, mã/chính sách R3, quyết định duyệt tương ứng, tham chiếu bằng chứng, người lập/người duyệt, phạm vi quyền tại quyết định, mã thao tác, khóa nghiệp vụ, dòng kết quả nếu có, tác nhân, thời điểm và lý do thành công/bị chặn. Giữ cả `QD-604` của v1 và quyết định mới của v2 để giải thích vì sao kết quả hai đợt khác nhau, không chép nội dung kết quả vào nhật ký.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có quyết định duyệt chưa chứng minh đã ghi dòng chi phí hoặc đã nhận tiền?
2. Trong R3, chuyển yêu cầu 25.000 đồng lên quản lý có hạn mức cao hơn có đủ để ghi nhận không? Vì sao?
3. Nếu quyền bị thu hồi sau một quyết định hợp lệ, có xóa quyết định cũ không? Điều gì khác nếu thu hồi trước lúc quyết định?
4. Một yêu cầu có `requested_at` đúng 00:00 ngày 01/01/2027 theo `Asia/Ho_Chi_Minh` có được mặc định dùng R3 không, khi đề chưa có quy tắc tiếp theo?
5. Vì sao không dùng phiên bản quy tắc hoặc mã lịch hẹn làm thành phần cho phép tạo dòng phụ thu gốc thứ hai của cùng yêu cầu?
6. Người có quyền duyệt phụ thu có mặc nhiên được xem nội dung kết quả hoặc duyệt gộp hồ sơ không?
7. Nếu chỉ `CD-B` bị hủy nhưng chưa xác nhận trạng thái của `HC-501`, vì sao không được mặc định đề xuất hoàn 120.000 đồng như ca mẫu?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Quyết định xác nhận một phiên bản yêu cầu, còn ghi dòng phải kiểm tra lại điều kiện tại thời điểm ghi. Tiền nhận cần sự kiện riêng; trạng thái duyệt không đại diện cho hai sự kiện còn lại.
2. Không. Mức 25.000 đồng đã sai quy tắc cố định 20.000 đồng của R3, trong khi hạn mức chỉ kiểm tra ai được quyết định một yêu cầu vốn hợp lệ. Chức danh hoặc hạn mức cao hơn không sửa được căn cứ chính sách.
3. Không xóa quyết định lịch sử chỉ vì quyền về sau bị thu hồi; phải lưu căn cứ quyền tại lúc quyết định và xử lý nghi vấn bằng rà soát riêng. Nếu thu hồi trước lúc quyết định thì chặn quyết định mới vì quyền không còn hiệu lực.
4. Không. Khoảng R3 loại trừ mốc 01/01/2027, nên thời điểm đó không thuộc R3. Giữ chờ xác định chính sách hợp lệ, không tự kéo dài R3 hoặc tự đặt mức của phiên bản chưa có.
5. Đơn vị tính là yêu cầu hành chính chuẩn hóa, còn phiên bản lưu căn cứ và lịch hẹn lưu kế hoạch. Nếu cho chúng tạo khóa tính tiền độc lập thì đổi phiên bản hay tạo lịch hẹn trùng sẽ sinh khoản thứ hai cho cùng nhu cầu.
6. Không. Đây là các hành động khác nhau, cần quyền và phạm vi dữ liệu riêng. Nhân viên tài chính chỉ cần tham chiếu đủ cho đối chiếu; quyết định phụ thu không phải quyết định gộp và không cấp quyền đọc nội dung kết quả.
7. Tổng 120.000 đồng gồm giảm 100.000 đồng phần người bệnh của `CD-B` và 20.000 đồng của yêu cầu bổ sung bị hủy toàn bộ trước hoàn thành. Thiếu điều kiện sau thì không suy ra giảm phụ thu; cần xác minh trạng thái và quyết định điều chỉnh tương ứng, đồng thời phân biệt đề xuất hoàn với đã hoàn.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ mã, phiên bản, đơn vị một yêu cầu và điều kiện bao gồm/loại trừ của `PT-HC-01`; không để ô nhập mức tùy ý thay quy tắc.
- [ ] Kiểm tra mốc `requested_at`, múi giờ và khoảng hiệu lực bao gồm/loại trừ; có kết quả chờ khi không tìm thấy phiên bản hợp lệ.
- [ ] Tách người lập, người duyệt chính sách, người công bố, người duyệt yêu cầu và người duyệt điều chỉnh; chặn tự duyệt bằng đổi vai trò cùng tài khoản.
- [ ] Kiểm tra chi nhánh, mã, hành động, hạn mức và hiệu lực quyền của người quyết định; lưu căn cứ quyền ở thời điểm quyết định.
- [ ] Giữ chờ xác minh nếu định danh hoặc lịch hẹn trùng chưa rõ; chỉ dùng ánh xạ hồ sơ sau quyết định gộp đúng thẩm quyền riêng.
- [ ] Đối chiếu số tiền, bên chịu và bằng chứng với đúng phiên bản được duyệt; thay đổi trọng yếu sau duyệt phải chặn ghi và xem xét lại.
- [ ] Thử cả gửi lại cùng mã thao tác lẫn hai mã khác nhau đến đồng thời; chỉ có một dòng gốc hiệu lực cho một yêu cầu chuẩn hóa.
- [ ] Tái dựng được tổng trước/sau hủy, phần từng bên chịu, tiền dự kiến, tiền đã nhận, đề xuất hoàn và tiền đã hoàn; không hoàn phần bảo hiểm chưa nhận.
- [ ] Giữ dòng gốc, dòng điều chỉnh và quyết định liên kết; chỉ hủy một dịch vụ không tự xóa toàn bộ phụ thu liên quan.
- [ ] Kiểm tra quyền tài chính không mở nội dung kết quả hoặc quyền gộp hồ sơ; nhật ký chỉ chứa mã lý do và tham chiếu được bảo vệ cần thiết.
- [ ] Giữ đủ dấu vết thành công/bị chặn cùng tác nhân, thời điểm, đối tượng/phiên bản và lý do; truy lại được quyết định cũ mà không ghi đè.
- [ ] Xác nhận mọi mức tiền, tỷ lệ và quyền trong ví dụ đều là giả lập; không diễn giải thành quyền thu, cấu hình thanh toán hoặc quyền lợi bảo hiểm thực tế.

Khi chưa xác nhận được một tiêu chí, ghi rõ quyết định chính sách còn thiếu thay vì tự đặt một quyền hoặc tỷ lệ từ suy đoán. Đối với hệ thống thật, cần chủ thể có thẩm quyền xác nhận chính sách, căn cứ áp dụng và phạm vi quyền trước khi sử dụng; các giá trị học tập trong bài không phải cấu hình để đưa vào vận hành.

## Tài liệu tham khảo

Các quy tắc phụ thu, mức tiền, hạn mức và cách phân bổ trong bài là giả định riêng, không được suy ra từ các tài liệu dưới đây.

- [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html) mô tả bản ghi sự kiện phục vụ nhật ký an ninh. Dùng để tham khảo khi phân biệt sự kiện truy cập, thay đổi cấu hình và kết quả thao tác; không phải chuẩn xác định khoản nào được phép thu.
- [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html) mô tả nguồn gốc cùng các tác nhân, hoạt động liên quan đến một tài nguyên hoặc phiên bản. Dùng để tham khảo khi lưu quan hệ giữa bản yêu cầu, quyết định và phiên bản được duyệt; không thay thế quy tắc phân quyền của cơ sở.
- [NIST SP 800-53 Rev. 5: Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): tra AC-5 về tách biệt nhiệm vụ và AC-6 về quyền tối thiểu để rà soát người đề nghị, người duyệt và phạm vi truy cập. Đây là tham chiếu kiểm soát hệ thống, không phải căn cứ cho phép một khoản phụ thu hoặc hoàn tiền trong thực tế.

Ở mức phân tích, nhật ký “ai làm gì và kết quả ra sao” cần được phân biệt với căn cứ “phiên bản này được tạo ra từ đâu”. Bài dùng sự phân biệt đó để làm rõ dấu vết, không yêu cầu triển khai một giao diện liên thông hoặc khẳng định các đối tượng minh họa đã tuân thủ FHIR.
