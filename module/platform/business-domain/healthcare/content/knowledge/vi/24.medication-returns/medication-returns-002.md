# Điều kiện nhận trả do đơn vị chuyên môn và chính sách cơ sở xác nhận

> **Trọng tâm nghiệp vụ:** hồ sơ hoàn trả đầy đủ về hành chính không đồng nghĩa với được phép nhận trả. Hệ thống chỉ ghi nhận quyết định của đơn vị có thẩm quyền cho đúng phạm vi hồ sơ, đúng phiên bản và đúng chính sách được xác nhận. Bài học không xác lập hoặc diễn giải các tiêu chí chuyên môn về thuốc.

## Mục tiêu học tập

- Mô hình hóa riêng kết quả kiểm tra hành chính, quyết định có thẩm quyền và trạng thái tài chính.
- Đặc tả dữ liệu để một quyết định không bị áp nhầm sang hồ sơ, dòng giao dịch hoặc phiên bản khác.
- Xác định quyền của người tiếp nhận, đầu mối xác nhận, người xử lý tài chính và người kiểm tra dấu vết.
- Viết các kịch bản kiểm chứng thiếu hồ sơ, thiếu xác nhận, thay đổi hồ sơ, thông điệp lặp và điều chỉnh công nợ.
- Tính toán số dư nghĩa vụ, thu ròng và công nợ từng bên từ một phê duyệt tài chính giả lập đã được cung cấp, không tự suy ra chính sách.

## 1. Bài toán cần phân tích

Trong quy trình hoàn trả thuốc của một cơ sở y tế giả lập, nhân viên tiếp nhận có thể tìm được giao dịch cấp phát, chứng từ thu và người yêu cầu. Những thông tin đó đủ để **lập và chuyển hồ sơ**, nhưng chưa phải kết luận cho phép nhận trả. Nếu ứng dụng dùng một nút “Đủ điều kiện” cho cả hai nghĩa, người vận hành dễ hiểu rằng việc kiểm tra giấy tờ đã thay thế quyết định chuyên môn hoặc chính sách.

Bài này tập trung vào ba ranh giới:

1. **Đầy đủ hành chính:** dữ liệu tham chiếu có tồn tại, nhất quán và thuộc phạm vi được xử lý hay chưa?
2. **Xác nhận có thẩm quyền:** đã nhận được quyết định áp dụng cho chính hồ sơ đó từ đầu mối được cơ sở chỉ định hay chưa?
3. **Hệ quả tài chính:** quyết định và phê duyệt tài chính riêng cho phép ghi nhận điều chỉnh gì, cho bên nào?

Không suy ra ranh giới sau từ ranh giới trước. Một hồ sơ có thể đầy đủ nhưng đang chờ quyết định; quyết định đã được ghi nhận nhưng hồ sơ tài chính vẫn đang chờ xử lý.

Toàn bộ mã và số tiền trong bài là dữ liệu học tập. `ITEM-SIM-A` chỉ là nhãn giả lập của một dòng giao dịch, không đại diện cho thuốc thật. Bài chỉ mô tả hồ sơ và luồng phê duyệt nghiệp vụ, không hướng dẫn chuyên môn hoặc xử lý hiện vật.

## 2. Phân biệt các đối tượng trước khi thiết kế điều kiện chuyển bước

| Đối tượng | Vai trò trong hồ sơ hoàn trả | Không được đồng nhất với |
|---|---|---|
| Hồ sơ người bệnh | Định danh chủ thể của giao dịch và liên kết cần thiết | Người gửi yêu cầu hoặc tài khoản nhận hoàn tiền |
| Lịch hẹn | Thông tin đặt chỗ, nếu giao dịch nguồn có liên quan | Lượt khám đã phát sinh |
| Lượt khám | Bối cảnh vận hành của giao dịch nguồn | Toàn bộ hồ sơ người bệnh |
| Chỉ định/yêu cầu nguồn | Tham chiếu căn cứ của giao dịch cấp phát | Hồ sơ hoàn trả hoặc quyết định nhận trả |
| Dòng giao dịch cấp phát | Dòng nguồn cần đối chiếu; có mã và phiên bản | Dòng thu tiền hoặc dòng đề nghị hoàn trả |
| Hồ sơ hoàn trả | Yêu cầu xử lý hành chính cho một phạm vi đã định danh | Kết luận được phép nhận trả |
| Quyết định xác nhận | Đầu vào do đơn vị có thẩm quyền phát hành cho một phiên bản hồ sơ | Phiếu thu hoặc phê duyệt hoàn tiền |
| Chứng từ điều chỉnh | Ghi nhận ảnh hưởng tài chính đã được phê duyệt | Bằng chứng đã chi hoàn tiền |
| Giao dịch hoàn tiền | Sự kiện tiền đã được xử lý và đối soát | Việc giảm công nợ chưa thu |

Không bắt người tiếp nhận sao chép toàn bộ thông tin từ lịch hẹn, lượt khám hoặc kết quả vào hồ sơ hoàn trả. Chỉ lưu liên kết cần thiết cho giao dịch đang xử lý. Một thay đổi kết quả ở nơi khác không tự động tạo, cho phép hoặc từ chối hồ sơ hoàn trả.

Ví dụ, hồ sơ người bệnh `PAT-SIM-041` có thể có hai lịch hẹn và nhiều lượt khám. Hồ sơ `RET-SIM-015` phải chỉ rõ dòng nguồn `DSP-SIM-021/L1@v3`, không được tìm tất cả giao dịch của người bệnh rồi tự chọn dòng gần nhất. Nếu có lịch hẹn trùng, việc xử lý trùng lịch không phải xác nhận cho hồ sơ hoàn trả này.

## 3. Hai nhóm đầu vào không thay thế cho nhau

### 3.1. Kiểm tra sự đầy đủ hành chính

Các kiểm tra dưới đây chỉ xác định **hồ sơ điện tử có thể chuyển cho đầu mối xác nhận hay chưa**, không xác định thuốc có được nhận trả hay không.

| Nhóm kiểm tra hành chính | Dữ liệu cần đối chiếu | Kết quả khi chưa đáp ứng |
|---|---|---|
| Định danh | Mã hồ sơ, mã người bệnh và liên kết giao dịch nguồn | Ghi rõ trường thiếu hoặc liên kết không khớp |
| Tư cách thao tác | Tài khoản, vai trò, đơn vị và phạm vi được giao | Không cho thao tác vượt phạm vi; ghi sự kiện bị chặn |
| Phạm vi yêu cầu | Mã dòng nguồn, mã dòng đề nghị và phiên bản dữ liệu | Yêu cầu làm rõ phạm vi, không tự thay bằng dòng khác |
| Tham chiếu chứng từ | Mã chứng từ thu hoặc trạng thái chưa có chứng từ được khai báo rõ | Chờ xác minh dữ liệu; không tự kết luận chưa thu hay đã thu |
| Tránh trùng hồ sơ | Khóa yêu cầu bên gửi, hồ sơ đang mở có cùng phạm vi | Trả hồ sơ đã có hoặc chuyển đối chiếu thủ công |
| Nơi nhận xử lý | Đầu mối chuyên môn và đầu mối chính sách được cấu hình | Vào hàng chờ điều phối nếu chưa xác định được nơi nhận |

Kết quả nên là `INCOMPLETE`, `COMPLETE` hoặc `NEEDS_RECONCILIATION`, kèm mã thiếu sót hành chính. Không dùng nhãn `ELIGIBLE` cho kết quả này vì dễ bị hiểu thành đã được phép nhận trả.

Nhân viên chỉ sửa các trường mình được giao. Thay đổi trường thuộc phạm vi xét duyệt phải tạo phiên bản hồ sơ mới, thay vì sửa âm thầm hồ sơ mà đầu mối khác đang xem.

### 3.2. Quyết định chuyên môn và chính sách là đầu vào có thẩm quyền

Phần mềm nghiệp vụ không tự tính kết luận từ các chi tiết về thuốc. Đơn vị được cơ sở phân công cung cấp kết luận dưới dạng một bản ghi quyết định hoặc tài liệu có tham chiếu kiểm chứng được. Nội dung tiêu chí chuyên môn không được thiết kế lại trong bài này.

Có thể có nhiều đầu mối tham gia, nhưng BA cần xác định **ai phát hành kết luận cuối cùng** và kết luận đó tham chiếu những xác nhận nào. Không mặc định rằng hai ý kiến riêng lẻ giống nhau đã tạo thành phê duyệt cuối cùng. Quy trình tổng hợp phải do chủ quy trình xác nhận.

Một mô hình đầu vào phù hợp gồm:

| Trường | Ý nghĩa nghiệp vụ |
|---|---|
| `decisionId`, `decisionVersion` | Định danh duy nhất và phiên bản quyết định |
| `returnRequestId`, `requestVersion` | Hồ sơ và phiên bản được xem xét |
| `scopeRef` | Tập dòng yêu cầu cụ thể mà quyết định bao phủ |
| `professionalConfirmationRef` | Tham chiếu xác nhận của đơn vị chuyên môn |
| `policyConfirmationRef`, `policyVersionRef` | Tham chiếu xác nhận chính sách và phiên bản chính sách được đơn vị có thẩm quyền chỉ rõ |
| `finalOutcome` | `AUTHORIZED`, `NOT_AUTHORIZED` hoặc `NEEDS_REVIEW` do đầu mối có thẩm quyền cung cấp |
| `issuerRef`, `issuerRole`, `organizationRef` | Ai/đơn vị nào chịu trách nhiệm phát hành |
| `issuedAt`, `recordedAt` | Thời điểm phát hành và thời điểm hệ thống ghi nhận, có thể khác nhau |
| `sourceRef`, `sourceVersion` | Tham chiếu chứng cứ phát hành, có kiểm soát truy cập |
| `supersedesDecisionRef` | Quyết định trước bị thay thế, nếu có |
| `decisionLifecycle` | Đang được công nhận, đã bị thay thế hoặc cần xác minh lại theo thông báo có thẩm quyền |

Các mã trên là hợp đồng dữ liệu giả lập, không phải bộ mã chuẩn chung cho mọi cơ sở. Nội dung lý do chi tiết nằm trong nguồn do đơn vị phát hành quản lý; màn hình tiếp nhận chỉ hiển thị phần tóm tắt được phép công bố. BA không tự bổ sung một bộ tiêu chí chuyên môn hoặc tự diễn giải mã lý do thành hướng dẫn.

Nếu hệ thống nhận được hai quyết định mâu thuẫn mà không có quan hệ thay thế rõ ràng, trạng thái đúng là **cần xác minh**, không chọn bản đến sau cùng chỉ vì nó được nhận sau.

## 4. Vòng đời hồ sơ và các điểm chờ

Tách ít nhất ba trục trạng thái:

- `administrativeStatus`: tiến độ hoàn thiện và đối chiếu hồ sơ.
- `authorizationStatus`: tình trạng ghi nhận quyết định có thẩm quyền.
- `financialStatus`: tiến độ điều chỉnh, hoàn tiền và đối soát.

Ví dụ một hồ sơ có thể đồng thời là `COMPLETE / AUTHORIZED / PENDING_FINANCE`. Hiển thị “Đã xử lý xong” ở thời điểm này là sai, vì công việc tài chính chưa hoàn tất.

```mermaid
flowchart TD
    A[Nháp hồ sơ điện tử] --> B[Kiểm tra hành chính]
    B -->|Thiếu dữ liệu| C[Chờ bổ sung hồ sơ]
    C --> B
    B -->|Đủ để chuyển xử lý| D[Chờ xác nhận có thẩm quyền]
    D --> E{Đầu vào quyết định cho đúng phiên bản}
    E -->|Chưa có hoặc cần xác minh| D
    E -->|NOT_AUTHORIZED| F[Ghi nhận không được phê duyệt]
    E -->|AUTHORIZED| G[Ghi nhận được phê duyệt]
    G --> H[Hồ sơ tài chính theo thẩm quyền riêng]
    H --> I[Đối soát và đóng công việc]
    D -->|Đổi phạm vi hồ sơ| J[Tạo phiên bản mới]
    J --> B
```

Sơ đồ chỉ thể hiện hồ sơ, xác nhận và tài chính. Nhãn “Ghi nhận được phê duyệt” không phải chỉ dẫn thực hiện công việc chuyên môn ngoài hệ thống.

### Quy tắc chuyển bước có thể đặc tả

1. Khi hành chính chưa đầy đủ, hệ thống cho bổ sung hồ sơ trong quyền hạn nhưng không tự phát hành kết luận.
2. Khi hồ sơ đủ, hệ thống tạo việc chờ xác nhận với chủ sở hữu rõ ràng. Hết thời gian xử lý nội bộ chỉ tạo cảnh báo điều phối, không tự chuyển thành phê duyệt hoặc từ chối.
3. Khi nhận quyết định, hệ thống xác thực nguồn phát hành, thẩm quyền, liên kết phiên bản và phạm vi trước khi ghi nhận. Đây là kiểm tra tính áp dụng của bản ghi, không phải đánh giá chuyên môn.
4. Khi kết luận là `NEEDS_REVIEW`, giữ trạng thái chờ; không ép người dùng chọn một trong hai kết luận cuối cùng.
5. Khi đã ghi nhận `AUTHORIZED`, việc tạo chứng từ tài chính vẫn cần đầu vào và quyền tài chính riêng. Không phát sinh hoàn tiền chỉ bằng cách đổi nhãn hồ sơ.
6. Khi có thông báo thay thế quyết định, lưu bản mới cùng quan hệ với bản cũ; mở việc xem xét ảnh hưởng. Không xóa lịch sử hoặc tự đảo một giao dịch tài chính đã hoàn tất.

Hồ sơ bị rút trước khi có quyết định phải phân biệt với hồ sơ không được phê duyệt. Nếu một giao dịch tài chính đã phát sinh, thao tác rút hồ sơ không được xóa giao dịch đó; phải đi qua luồng điều chỉnh riêng có người chịu trách nhiệm.

## 5. Phiên bản hồ sơ, quyết định và chính sách

### 5.1. Gắn quyết định với ảnh chụp dữ liệu đã xem xét

Giả sử `RET-SIM-015@v1` tham chiếu `DSP-SIM-021/L1@v3`. Đầu mối xác nhận phát hành `DEC-SIM-015@v1` cho đúng phạm vi này. Nếu người tiếp nhận đổi dòng nguồn hoặc phạm vi yêu cầu, cần tạo `RET-SIM-015@v2`.

Không tự sao chép kết luận của `v1` sang `v2`. Hệ thống lưu rằng quyết định cũ vẫn là lịch sử của `v1`, còn `v2` đang chờ đầu mối có thẩm quyền xác nhận tính áp dụng hoặc phát hành quyết định mới. Kết luận mới có thể giống kết luận cũ, nhưng điều đó phải được ghi nhận bằng tham chiếu rõ ràng.

Để triển khai, nhóm có thể dùng số phiên bản và mã băm của tập trường thuộc phạm vi xét duyệt. Danh sách trường đó cần được chủ quy trình xác nhận. Mã băm chỉ giúp phát hiện thay đổi dữ liệu, không chứng minh thẩm quyền và không thay thế xác thực nguồn.

### 5.2. Không đồng nhất chính sách mới nhất với chính sách áp dụng

Nếu danh mục chính sách đang hiển thị `POL-SIM@v8`, nhưng quyết định tham chiếu `POL-SIM@v7`, phần mềm không tự đổi tham chiếu thành `v8`. Chủ chính sách phải xác nhận phiên bản nào áp dụng cho hồ sơ đang xét.

Khi chưa xác định được, mở việc xác minh chính sách và thể hiện rõ điểm chờ. Khi có kết quả, ghi nguồn xác nhận, người chịu trách nhiệm và hồ sơ được bao phủ. Không lập trình một quy tắc áp dụng chính sách dựa trên suy đoán về ngày tạo hồ sơ.

### 5.3. Liên kết hồ sơ người bệnh bị điều chỉnh

Nếu sau đó có một quyết định gộp hồ sơ người bệnh trùng đã được con người phê duyệt, hệ thống có thể lưu liên kết từ định danh cũ sang định danh hợp nhất theo quyết định đó. Không sửa ngược mọi mã trong chứng từ và quyết định đã phát hành.

Hồ sơ hoàn trả giữ định danh nguồn, liên kết hợp nhất và dấu vết người phê duyệt thay đổi. Nếu việc đổi liên kết làm thay đổi phạm vi đã được xem xét, tạo phiên bản hồ sơ mới và chuyển xác nhận lại tính áp dụng. Việc gộp hồ sơ không tự cho phép nhận trả hoặc tự thay đổi người được nhận hoàn tiền.

## 6. Phân quyền và dữ liệu được hiển thị

| Vai trò giả lập | Được thực hiện | Không được suy rộng quyền |
|---|---|---|
| Nhân viên tiếp nhận | Lập hồ sơ, kiểm tra hành chính, bổ sung trong phạm vi được giao, xem tiến độ | Không phát hành hoặc sửa kết luận của đơn vị khác |
| Đơn vị chuyên môn được phân công | Phát hành xác nhận thuộc trách nhiệm qua kênh được kiểm soát | Không mặc định có quyền hoàn tiền |
| Chủ chính sách/đầu mối được ủy quyền | Xác nhận tham chiếu chính sách và phạm vi áp dụng | Không sửa chứng từ nguồn để làm hồ sơ “khớp” |
| Đầu mối phát hành kết luận cuối cùng | Phát hành bản ghi quyết định theo quy trình cơ sở đã duyệt | Không thay thế phê duyệt tài chính riêng |
| Nhân viên tài chính | Đối chiếu chứng từ và lập điều chỉnh trong phạm vi được giao | Không chuyển `NOT_AUTHORIZED` thành `AUTHORIZED` |
| Người duyệt tài chính | Phê duyệt điều chỉnh, phân bổ trách nhiệm và hoàn tiền theo vai trò | Không sửa nội dung quyết định chuyên môn |
| Người kiểm tra dấu vết | Xem lịch sử và báo cáo trong phạm vi nhiệm vụ | Không mặc định được tải toàn bộ tài liệu nguồn |
| Quản trị kỹ thuật | Quản trị hệ thống theo phân công | Không có quyền nghiệp vụ chỉ vì có quyền cấu hình |

Quyền phải kiểm tra ở phía dịch vụ xử lý, không chỉ bằng việc ẩn nút trên màn hình. Nếu một tài khoản kiêm nhiệm nhiều vai trò, cơ sở vẫn cần xác định thao tác nào đòi hỏi người duyệt độc lập; không mặc định việc kiêm nhiệm cho phép tự duyệt toàn bộ hồ sơ.

Màn hình tài chính có thể cần mã quyết định, phạm vi được xác nhận và trạng thái áp dụng, nhưng không nhất thiết cần nội dung chuyên môn chi tiết. Nhân viên tiếp nhận cần biết hồ sơ đang chờ ai, không cần quyền xem mọi tài liệu liên quan của người bệnh. Tài liệu tham chiếu phải được kiểm tra quyền ở nơi lưu, không chỉ ở màn hình dẫn tới nó.

## 7. Sản phẩm mẫu: ghi nhận quyết định và tách phần tiền từng bên

### 7.1. Dữ kiện đầu vào

Cơ sở giả lập tiếp nhận `RET-SIM-015@v1` của `PAT-SIM-041`, liên kết lượt khám `ENC-SIM-008`, dòng nguồn `DSP-SIM-021/L1@v3` và nhãn `ITEM-SIM-A`. Hồ sơ đã đầy đủ về hành chính nhưng chưa có quyết định lúc nộp.

Các số dưới đây được đơn vị tài chính cung cấp sẵn cho bài tập, không phải cách tính quyền lợi hoặc chính sách thực tế:

| Khoản mục trước điều chỉnh | Người bệnh chịu | Bên chi trả giả lập chịu | Tổng |
|---|---:|---:|---:|
| Nghĩa vụ thanh toán đã ghi nhận | 200.000 | 400.000 | 600.000 |
| Đã thu | 200.000 | 100.000 | 300.000 |
| Chưa thu | 0 | 300.000 | 300.000 |

Sau đó, đầu mối được phân công cung cấp gói xác nhận gồm:

- `DEC-SIM-015@v1`, kết luận `AUTHORIZED`, cho chính `RET-SIM-015@v1` và phạm vi dòng đã nêu.
- Tham chiếu xác nhận chuyên môn `PRO-SIM-015@v1`.
- Tham chiếu xác nhận chính sách `PC-SIM-015@v1`, trỏ đến `POL-SIM@v7` được chủ chính sách xác nhận áp dụng cho hồ sơ.
- Người phát hành, đơn vị phát hành và nguồn quyết định có thể kiểm chứng trong phạm vi quyền.

Không có dữ kiện nào về tiêu chí chuyên môn trong tình huống; người học không phải suy luận vì sao kết luận là `AUTHORIZED`.

Độc lập với gói xác nhận trên, một phê duyệt tài chính `FIN-SIM-015@v1` cho phép giảm nghĩa vụ tổng cộng **180.000 đồng**, gồm **60.000 đồng** phần người bệnh và **120.000 đồng** phần bên chi trả giả lập. Phê duyệt này chỉ định hoàn **60.000 đồng** cho người bệnh đã được xác minh tư cách nhận tiền; phần **120.000 đồng** của bên chi trả được giảm vào công nợ chưa thu. Đây đều là đầu vào đã được cấp có thẩm quyền trong tình huống cung cấp.

### 7.2. Luồng xử lý hồ sơ

1. Tiếp nhận hồ sơ, gán mã và kiểm tra tham chiếu nguồn. Ghi `administrativeStatus=COMPLETE`.
2. Tạo việc xác nhận, gán đầu mối. Ghi `authorizationStatus=PENDING`, không tạo chứng từ giảm tiền.
3. Nhận `DEC-SIM-015@v1`; kiểm chứng người phát hành, phạm vi, phiên bản và các tham chiếu. Ghi nhận `AUTHORIZED` cùng dấu vết nguồn.
4. Nhân viên tài chính đối chiếu dữ liệu thu và nhận `FIN-SIM-015@v1`. Lập chứng từ điều chỉnh, liên kết cả quyết định nghiệp vụ lẫn phê duyệt tài chính.
5. Giảm nghĩa vụ đúng từng bên; tạo công việc hoàn 60.000 đồng theo phê duyệt. Không tạo hoàn 180.000 đồng cho người bệnh.
6. Chỉ khi có kết quả giao dịch tiền được đối soát mới ghi “Đã hoàn 60.000 đồng”. Nếu chưa có, hiển thị “Chờ hoàn/đối soát”, không dùng “Hoàn tất”.

### 7.3. Đối chiếu sau khi mọi giao dịch tiền trong tình huống đã thành công

| Khoản mục sau điều chỉnh và hoàn tiền | Người bệnh | Bên chi trả giả lập | Tổng |
|---|---:|---:|---:|
| Nghĩa vụ còn lại | 140.000 | 280.000 | 420.000 |
| Tiền thu ròng | 140.000 | 100.000 | 240.000 |
| Công nợ chưa thu | 0 | 180.000 | 180.000 |

Các phép đối chiếu hành chính/tài chính:

- Giảm nghĩa vụ: `60.000 + 120.000 = 180.000`.
- Nghĩa vụ mới: `600.000 - 180.000 = 420.000`.
- Tiền thu ròng: `300.000 - 60.000 = 240.000`.
- Công nợ còn lại: `300.000 - 120.000 = 180.000`.
- Cân bằng sau cùng: `240.000 + 180.000 = 420.000`.

Phê duyệt giảm nghĩa vụ không đồng nghĩa toàn bộ khoản giảm phải chi bằng tiền. Trách nhiệm từng bên và số đã thu phải được giữ tách biệt. Nếu phê duyệt phân bổ bị thiếu, hồ sơ tài chính phải chờ bổ sung, không tự chia tỷ lệ theo tổng tiền.

### 7.4. Các nhánh khác của cùng hồ sơ

| Sự kiện | Kết quả nghiệp vụ cần thấy |
|---|---|
| Hồ sơ đầy đủ nhưng chưa có `DEC-SIM-015@v1` | Chờ xác nhận; không tự phê duyệt hoặc giảm tiền |
| Đầu mối gửi `NEEDS_REVIEW` | Ghi đầu mối và việc cần xử lý; không coi là từ chối cuối cùng |
| Nhận `NOT_AUTHORIZED` đúng phạm vi | Ghi nhận kết luận và phần giải thích được phép hiển thị; không phát sinh điều chỉnh theo nhánh được phê duyệt |
| Quyết định đến cho `v1` sau khi đã có `v2` | Lưu quan hệ lịch sử, không áp tự động cho `v2`; chuyển xác minh tính áp dụng |
| Quyết định hợp lệ nhưng chưa có phê duyệt phân bổ tài chính | Đã ghi nhận quyết định, tài chính vẫn chờ |
| Đã lập chứng từ nhưng giao dịch hoàn tiền chưa rõ kết quả | Không tạo giao dịch chi lần hai; tra cứu/đối soát giao dịch cũ trước |
| Quyết định thay thế xuất hiện sau khi đã hoàn tiền | Lưu quyết định mới và mở việc xem xét ảnh hưởng; không xóa quyết định hoặc khoản hoàn trước |

### 7.5. Bộ đầu ra hồ sơ điện tử và lý do thiết kế

Sau khi luồng thành công ở mục 7.2–7.3 đã đối soát xong, bộ đầu ra cần nối được các bản ghi sau. Các mã bổ sung bên dưới chỉ là định danh giả lập cho sản phẩm mẫu; không phải giao dịch thực tế hoặc mẫu biểu bắt buộc.

| Bản ghi đầu ra | Phạm vi và thông tin phải truy ngược được |
|---|---|
| Hồ sơ `RET-SIM-015@v1` | `PAT-SIM-041`, `ENC-SIM-008`, dòng `DSP-SIM-021/L1@v3`; trạng thái hành chính `COMPLETE` |
| Quyết định `DEC-SIM-015@v1` | `AUTHORIZED` do đầu mối phát hành cung cấp; gắn đúng hồ sơ, phiên bản và dòng nguồn; lưu người/đơn vị phát hành |
| Nguồn xác nhận | `PRO-SIM-015@v1`, `PC-SIM-015@v1`, `POL-SIM@v7`; liên kết nguồn và phiên bản kiểm chứng được theo quyền |
| Phê duyệt `FIN-SIM-015@v1` | Giảm nghĩa vụ 180.000 đồng; phân bổ người bệnh 60.000, bên chi trả 120.000; tách cách xử lý từng phần như đầu vào |
| Chứng từ giả lập `ADJ-SIM-015@v1` | Liên kết quyết định và phê duyệt tài chính; dòng giảm nghĩa vụ người bệnh 60.000, bên chi trả 120.000 |
| Giao dịch giả lập `REF-SIM-015-01` | Chỉ hoàn 60.000 đồng cho chủ thể đã được xác minh theo phê duyệt; lưu khóa chống lặp riêng và tham chiếu đối soát thành công `REC-SIM-015-01` |
| Kết quả đối chiếu | Người bệnh: nghĩa vụ/thu ròng/công nợ = 140.000/140.000/0; bên chi trả = 280.000/100.000/180.000; công việc tài chính chỉ đóng sau khi liên kết đủ kết quả |
| Dấu vết | Từng lần lập, chuyển, ghi nhận, điều chỉnh và đối soát có tác nhân, thời điểm, phiên bản trước/sau và tham chiếu tương quan; không sao chép nội dung chuyên môn vào nhật ký |

Ba lựa chọn thiết kế giải thích vì sao bộ đầu ra này không thể rút gọn thành một ô “Đã duyệt”:

1. **Khóa hồ sơ–phiên bản–dòng:** quyết định cho `RET-SIM-015@v1` không bị áp sang `v2` hoặc mọi giao dịch của `PAT-SIM-041`. Bản ghi nguồn được giữ nguyên để giải thích lịch sử ngay cả khi hồ sơ người bệnh được hợp nhất sau đó.
2. **Tách thẩm quyền quyết định và thẩm quyền tài chính:** `DEC-SIM-015@v1` chỉ cung cấp kết luận được phát hành; `FIN-SIM-015@v1` mới là đầu vào cho phân bổ tiền trong tình huống. Thiếu phê duyệt thứ hai thì công việc tài chính vẫn chờ, không tự nội suy mức giảm.
3. **Tách giảm nghĩa vụ, chi hoàn và giảm công nợ:** phần 120.000 đồng chưa thu của bên chi trả không trở thành tiền hoàn cho người bệnh. Khóa giao dịch tiền riêng và bằng chứng đối soát ngăn việc thử lại thông điệp quyết định tạo khoản chi mới.

Nếu nguồn quyết định chưa truy cập được hoặc nội dung cùng khóa bị mâu thuẫn, bộ đầu ra dừng ở bản ghi tiếp nhận và việc xác minh có người phụ trách; không tạo các bản ghi tài chính của nhánh thành công. Nếu đã có giao dịch tiền nhưng chưa rõ kết quả, giữ liên kết giao dịch cũ để đối soát, không tạo mã giao dịch mới nhằm bỏ qua điểm chờ.

## 8. Chống lặp và xử lý thay đổi đồng thời

Một thông điệp có thể đến nhiều lần vì bên gửi thử lại. Với cùng `decisionId + decisionVersion`, nếu nội dung giống nhau, hệ thống trả kết quả đã ghi nhận, không tạo thêm phê duyệt hoặc chứng từ. Nếu cùng khóa nhưng nội dung khác nhau, đưa vào đối chiếu; không ghi đè bản cũ.

Khóa chống lặp của việc nhận quyết định và khóa chống lặp của giao dịch hoàn tiền là hai khóa khác nhau. Một quyết định có thể dẫn tới nhiều công việc tài chính được duyệt riêng, nên không dùng mã quyết định đơn lẻ thay cho định danh duy nhất của mọi giao dịch tiền.

Khi hai người cùng sửa một hồ sơ, việc lưu phải kiểm tra phiên bản hiện tại. Người đang thao tác trên `v1` không được vô tình thay thế `v2`. Thao tác ghi nhận quyết định cần kiểm tra lại phiên bản hồ sơ trong cùng bước xác lập trạng thái, thay vì chỉ kiểm tra lúc mở màn hình.

Nếu nguồn phát hành không truy cập được, trạng thái phải phản ánh “Chưa xác minh được nguồn”, không tự coi như không được phê duyệt. Nếu đầu mối chưa nhận việc, hàng chờ cần hiển thị người điều phối thay vì để hồ sơ mất chủ sở hữu.

## 9. Dấu vết để giải thích được mỗi lần chuyển trạng thái

Với mỗi sự kiện quan trọng, cần liên kết được:

- Mã hồ sơ và phiên bản trước/sau.
- Hành động, kết quả hành động và người/ứng dụng thực hiện.
- Vai trò, đơn vị và phạm vi quyền được kiểm tra.
- Thời điểm sự kiện ở nguồn và thời điểm hệ thống ghi nhận.
- Quyết định, tài liệu nguồn và phiên bản chính sách đã được xác nhận áp dụng.
- Mã tương quan xuyên các hệ thống và khóa chống lặp khi có trao đổi thông điệp.
- Chứng từ điều chỉnh, giao dịch tiền, kết quả đối soát hoặc công nợ bị tác động.

Không ghi toàn bộ nội dung nhạy cảm vào nhật ký chỉ để tiện tìm kiếm. Có thể lưu tham chiếu và bản tóm tắt tối thiểu theo phân quyền; nguồn chi tiết có kiểm soát truy cập riêng. Các thay đổi phải để lại dấu vết bổ sung, không cho người vận hành tùy ý sửa nhật ký.

Cần phân biệt hai câu hỏi:

1. **Bản quyết định này được hình thành từ đâu, ai phát hành và thay thế bản nào?** Đây là truy xuất nguồn gốc và phiên bản.
2. **Ai đã xem, nhập, từ chối thao tác hoặc sử dụng quyết định đó trong hệ thống?** Đây là nhật ký sự kiện và truy cập.

FHIR R4 có thể dùng làm tài liệu tham khảo khi thiết kế tích hợp: [Task](https://hl7.org/fhir/R4/task.html) mô tả công việc và tiến độ thực hiện; [Provenance](https://hl7.org/fhir/R4/provenance.html) mô tả nguồn gốc, tác nhân và hoạt động tạo hoặc sửa một tài nguyên; [AuditEvent](https://hl7.org/fhir/R4/auditevent.html) hỗ trợ ghi sự kiện phục vụ kiểm tra an ninh và truy cập. Việc tách ba loại bản ghi trong bài là một lựa chọn thiết kế nghiệp vụ, không phải khẳng định FHIR quy định quy trình nhận trả hoặc bộ mã trạng thái trên.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa ở mức phân tích nghiệp vụ |
|---|---|---|
| Một ô “Đủ điều kiện” đại diện mọi kiểm tra | Nhầm hoàn thiện hành chính với phê duyệt | Tách trạng thái hồ sơ, quyết định và tài chính |
| Nhân viên tiếp nhận tự chọn kết luận thay đơn vị phát hành | Mất ranh giới trách nhiệm | Ghi nhận nguồn có thẩm quyền; không cho sửa kết luận của bên khác |
| Dùng chính sách đang mới nhất để thay lịch sử | Không giải thích được quyết định đã ghi nhận | Lưu phiên bản được chủ chính sách xác nhận cho hồ sơ |
| Chỉ lưu người bệnh, không lưu dòng giao dịch | Áp kết luận nhầm phạm vi | Tham chiếu dòng nguồn và phiên bản cụ thể |
| Quyết định chỉ áp cho một phần nhưng cả hồ sơ thành “đã duyệt” | Các dòng chưa được xác nhận bị xử lý theo | Lưu phạm vi từng dòng và hiển thị rõ phần còn chờ |
| Coi không có phản hồi là không được phê duyệt | Kết luận không có người chịu trách nhiệm | Giữ trạng thái chờ, cảnh báo điều phối |
| Bản ghi đến sau luôn thắng | Bản cũ gửi chậm có thể ghi đè kết luận mới | Dùng định danh phiên bản và quan hệ thay thế |
| Hoàn tổng khoản giảm cho người bệnh | Sai phần trách nhiệm của bên chi trả | Tách nghĩa vụ, tiền đã thu, công nợ và phân bổ được duyệt |
| Sửa quyết định cũ để “khớp” hồ sơ mới | Mất khả năng giải thích lịch sử | Tạo bản mới và giữ quan hệ nguồn gốc |
| Ẩn nút nhưng dịch vụ vẫn chấp nhận lệnh | Người không có quyền vẫn đổi trạng thái | Kiểm soát quyền tại nơi thực thi, ghi cả thao tác bị chặn |

## 10. Kịch bản kiểm chứng đặc tả

Đây là các kiểm chứng cho hành vi của hồ sơ điện tử, không phải kiểm chứng tiêu chí nhận trả chuyên môn.

### Kịch bản A: đủ hồ sơ không tự trở thành phê duyệt

**Cho trước:** `RET-SIM-015@v1` đã đủ tham chiếu hành chính; chưa có quyết định.

**Khi:** nhân viên tiếp nhận chuyển hồ sơ.

**Thì:** hệ thống tạo việc chờ xác nhận đúng đầu mối, giữ `authorizationStatus=PENDING` và chưa tạo chứng từ điều chỉnh hoặc giao dịch hoàn tiền.

### Kịch bản B: quyết định đúng mã hồ sơ nhưng sai phiên bản

**Cho trước:** `v2` đang là phiên bản cần xử lý; quyết định mới nhận chỉ tham chiếu `v1`.

**Khi:** hệ thống ghi nhận thông điệp.

**Thì:** quyết định được lưu gắn với `v1`, `v2` chưa được chuyển sang `AUTHORIZED`; có việc xác minh tính áp dụng và dấu vết lý do chưa áp dụng.

### Kịch bản C: cùng quyết định được gửi hai lần

**Cho trước:** `DEC-SIM-015@v1` đã được ghi nhận.

**Khi:** nhận lại cùng định danh, phiên bản và nội dung.

**Thì:** trả kết quả đã có; không tạo thêm quyết định, chứng từ hoặc giao dịch tiền. Nhật ký trao đổi có thể ghi lần nhận lặp nhưng không nhân đôi tác động nghiệp vụ.

### Kịch bản D: phân biệt hoàn tiền với giảm công nợ

**Cho trước:** dữ kiện và hai phê duyệt của mục 7.

**Khi:** xử lý tài chính và đối soát hoàn tất thành công.

**Thì:** nghĩa vụ còn 420.000 đồng, tiền thu ròng 240.000 đồng, công nợ 180.000 đồng; chỉ 60.000 đồng là khoản chi hoàn. Mỗi số đều truy ngược được tới chứng từ, bên chịu tiền và phê duyệt nguồn.

### Kịch bản E: người có quyền tiếp nhận gọi trực tiếp thao tác phê duyệt

**Cho trước:** tài khoản chỉ có vai trò tiếp nhận.

**Khi:** gửi yêu cầu đổi kết luận qua dịch vụ xử lý.

**Thì:** lệnh bị từ chối ở phía dịch vụ, trạng thái không đổi, có sự kiện kiểm tra quyền; không cần dựa vào việc nút đã bị ẩn trên màn hình.

## 11. Những quyết định BA cần chốt với cơ sở

Trước khi bàn giao đặc tả, cần có câu trả lời và chủ sở hữu cho các điểm sau:

- Đầu mối nào phát hành kết luận cuối cùng, đầu mối nào chỉ cung cấp xác nhận thành phần?
- Phiên bản hồ sơ và phạm vi dòng được cố định ở bước nào; ai được thay đổi và cách chuyển xác nhận lại ra sao?
- Ai xác nhận chính sách áp dụng; hệ thống nhận được tín hiệu thay thế hoặc cần xem xét lại quyết định bằng cách nào?
- Trạng thái chờ do thiếu dữ liệu, thiếu đầu mối và thiếu quyết định được thể hiện khác nhau ra sao?
- Dữ liệu nào từng vai trò được xem, tài liệu nào chỉ được dẫn chiếu, ai được kiểm tra dấu vết?
- Ai duyệt ảnh hưởng tài chính; nguồn nào xác nhận phần từng bên, phần đã thu và phần công nợ?
- Điều kiện hoàn tất **công việc hồ sơ** gồm những kết quả đối soát nào; các công việc chưa xong được giao cho ai?

Không để một yêu cầu chưa được cơ sở xác nhận biến thành quy tắc ngầm trong màn hình hoặc mã nguồn. Giá trị cốt lõi của thiết kế là làm rõ **ai quyết định, quyết định cho dữ liệu nào, hệ thống đang chờ gì và tiền của từng bên thay đổi bởi phê duyệt nào**.

## Bài thực hành

Bốn bài độc lập dưới đây chỉ kiểm tra hồ sơ điện tử và tiền theo đầu vào đã duyệt. Không gộp số tiền hoặc mã quyết định giữa các bài; không tự bổ sung tiêu chí chuyên môn cho bất kỳ nhãn hàng giả lập nào.

### Bài 1. Hồ sơ đủ nhưng chưa có kết luận

**Đầu vào:** `RET-SIM-B01@v1` tham chiếu `DSP-SIM-B01/L1@v2`; kiểm tra hành chính đã xác nhận đầy đủ. Đầu mối xác nhận cuối cùng là `ORG-SIM-B01` đã được cấu hình, nhưng chưa có quyết định; chưa có phê duyệt tài chính hay giao dịch tiền.

**Yêu cầu đầu ra:** lập một dòng gồm ba trục trạng thái, việc tiếp theo và chủ sở hữu. Nêu hai tác động tài chính không được tự phát sinh khi nhân viên bấm “Chuyển hồ sơ”.

### Bài 2. Quyết định đến cho phiên bản cũ

**Đầu vào:** hồ sơ đang xử lý `RET-SIM-B02@v2` có dòng nguồn `DSP-SIM-B02/L2@v4` và đã đủ hành chính. Quyết định `DEC-SIM-B02@v1` vừa nhận có nguồn và người phát hành đã xác minh, kết luận `AUTHORIZED` nhưng chỉ cho `RET-SIM-B02@v1`, dòng `DSP-SIM-B02/L1@v4`; quyết định dẫn `POL-SIM-B02@v3`. Danh mục chính sách hiện hiển thị `v4`; chưa có xác nhận tính áp dụng cho hồ sơ `v2` và chưa có phê duyệt tài chính.

**Yêu cầu đầu ra:** viết bảng ba dòng: lưu lịch sử, trạng thái phiên bản hiện tại, việc cần xác minh kèm người chịu trách nhiệm. Giải thích vì sao không đổi tham chiếu chính sách trong quyết định thành `v4` và không sao chép kết luận sang hồ sơ `v2`.

### Bài 3. Lặp thông điệp, xung đột nội dung và vượt quyền

**Đầu vào:** `RET-SIM-B03@v1` đã ghi nhận `DEC-SIM-B03@v1` với kết luận `NEEDS_REVIEW`. Xét riêng ba sự kiện trên cùng trạng thái ban đầu: (a) nhận lại đúng khóa quyết định và nội dung cũ; (b) nhận cùng khóa nhưng nội dung đổi thành `AUTHORIZED`, không có quyết định thay thế; (c) tài khoản chỉ có quyền tiếp nhận gọi dịch vụ sửa kết luận thành `AUTHORIZED`.

**Yêu cầu đầu ra:** lập bảng ba sự kiện, phản hồi nghiệp vụ, trạng thái được giữ và dấu vết cần lưu. Phân biệt bản ghi nhận thông điệp với tác động nghiệp vụ mới; không tự chọn kết luận nào là đúng về chuyên môn.

### Bài 4. Phân bổ tiền và điểm chờ đối soát

**Đầu vào:** `RET-SIM-B04@v1` đầy đủ hành chính, đã có quyết định `AUTHORIZED` được xác nhận đúng phạm vi và phiên bản; các xác nhận chuyên môn, chính sách chỉ là tham chiếu đã được đầu mối kiểm chứng. Nghĩa vụ ban đầu 900.000 đồng: người bệnh 300.000, bên chi trả 600.000. Đã thu lần lượt 300.000 và 200.000 đồng; công nợ bên chi trả là 400.000 đồng.

Phê duyệt tài chính độc lập `FIN-SIM-B04@v1` cho giảm nghĩa vụ 300.000 đồng, gồm người bệnh 90.000 và bên chi trả 210.000. Phê duyệt chỉ định hoàn 90.000 đồng cho người bệnh đã xác minh tư cách nhận, giảm 210.000 đồng vào công nợ chưa thu của bên chi trả. Lệnh hoàn có mã `REF-SIM-B04-01` đã gửi nhưng chưa rõ kết quả. Sau đó nguồn đối soát xác nhận chính giao dịch này thành công, không có giao dịch tiền khác.

**Yêu cầu đầu ra:** (a) ghi việc phải chờ và thao tác tránh làm khi chưa rõ kết quả hoàn; (b) lập bảng nghĩa vụ/thu ròng/công nợ từng bên và tổng sau đối soát; (c) viết hai đẳng thức đối chiếu, nêu chuỗi tham chiếu giúp giải thích khoản chi 90.000 đồng. Không dùng kết luận `AUTHORIZED` để tự tính mức giảm.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Có thể ghi `COMPLETE / PENDING / NOT_STARTED`, với `NOT_STARTED` là nhãn giả lập thể hiện tài chính chưa khởi tạo, không phải mã bắt buộc. Việc tiếp theo là xác nhận cho đúng phiên bản, giao `ORG-SIM-B01`; nếu chưa có cá nhân nhận việc thì đầu mối điều phối theo dõi. Không tự giảm nghĩa vụ và không tạo lệnh hoàn tiền. Sự đầy đủ hành chính chỉ cho phép chuyển hồ sơ, không tạo kết luận hoặc phê duyệt tiền.

**Bài 2.**

| Dòng đầu ra | Cách ghi nhận và giải thích |
|---|---|
| Lịch sử | Lưu `DEC-SIM-B02@v1` cho hồ sơ `v1`, dòng `L1@v4`, chính sách `v3` cùng nguồn phát hành; không sửa nội dung quyết định đã nhận |
| Phiên bản hiện tại | Hồ sơ `v2` vẫn đủ hành chính nhưng chờ xác nhận áp dụng cho dòng `L2@v4`; không có tác động tài chính vì chưa có đầu vào đúng phạm vi và phê duyệt tài chính |
| Việc xác minh | Đầu mối phát hành xác nhận quyết định áp dụng cho phiên bản/phạm vi mới hoặc phát hành bản mới; chủ chính sách xác nhận tham chiếu chính sách tương ứng, có người điều phối theo dõi |

Phiên bản mới nhất trong danh mục không chứng minh nó áp dụng cho hồ sơ. Đổi từ `v3` sang `v4` trong lịch sử sẽ làm sai nguồn quyết định; sao chép kết luận từ `v1` sang `v2` sẽ bỏ qua thay đổi phạm vi đã được xem xét.

**Bài 3.**

| Sự kiện | Phản hồi và trạng thái | Dấu vết |
|---|---|---|
| (a) Cùng khóa, cùng nội dung | Trả kết quả đã ghi nhận `NEEDS_REVIEW`; không tạo quyết định hoặc tác động tài chính lần hai | Ghi lần nhận lặp và liên kết bản đã có, không nhân đôi sự kiện phê duyệt |
| (b) Cùng khóa, nội dung khác | Lưu dấu thông điệp xung đột, mở việc đối chiếu với đầu mối; giữ bản đã ghi nhận và trạng thái chờ, không ghi đè thành `AUTHORIZED` | Khóa quyết định, tham chiếu hai bản thông điệp được bảo vệ quyền, thời điểm và người nhận việc xác minh |
| (c) Tài khoản vượt quyền | Dịch vụ từ chối lệnh; giữ nguyên kết luận đã ghi nhận và công việc chờ | Tác nhân, vai trò, thao tác bị chặn, hồ sơ/phiên bản và kết quả kiểm tra quyền |

Ba tình huống được xét riêng; không dùng nội dung của (b) làm trạng thái đầu vào cho (c). Lần nhận thông điệp là một sự kiện trao đổi; nó không mặc nhiên tạo một quyết định mới có thẩm quyền.

**Bài 4.** (a) Giữ việc hoàn tiền ở trạng thái chưa rõ kết quả/chờ đối soát, có người phụ trách; tra cứu `REF-SIM-B04-01` và khóa chống lặp đã dùng, không phát lệnh chi mới hoặc tuyên bố đã hoàn tiền. Chỉ cập nhật thành công sau khi kết quả đối soát đến cho đúng giao dịch.

(b) Sau đối soát thành công, đơn vị đồng:

| Khoản mục | Người bệnh | Bên chi trả giả lập | Tổng |
|---|---:|---:|---:|
| Nghĩa vụ còn lại | 210.000 | 390.000 | 600.000 |
| Thu ròng | 210.000 | 200.000 | 410.000 |
| Công nợ | 0 | 190.000 | 190.000 |

(c) `900.000 - (90.000 + 210.000) = 600.000`; `(500.000 - 90.000) + (400.000 - 210.000) = 410.000 + 190.000 = 600.000`. Liên kết hồ sơ/phiên bản/phạm vi → quyết định được phát hành → `FIN-SIM-B04@v1` → chứng từ điều chỉnh theo từng bên → `REF-SIM-B04-01` → tham chiếu đối soát. Chỉ 90.000 đồng là khoản chi; 210.000 đồng giảm công nợ chưa thu, nên không thể hoàn tổng 300.000 đồng cho người bệnh.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhãn “Đủ điều kiện” dễ gây sai lệch nếu dùng cho cả kiểm tra giấy tờ và kết luận có thẩm quyền?
2. Khi mã băm hồ sơ không thay đổi, có thể dùng nó thay cho xác thực người phát hành quyết định không? Vì sao?
3. Hết thời gian xử lý nội bộ mà chưa có phản hồi có thể coi là `NOT_AUTHORIZED` không?
4. Hồ sơ người bệnh được gộp theo phê duyệt của con người có tự thay đổi người nhận hoàn tiền không?
5. Khác biệt giữa truy xuất nguồn gốc quyết định và nhật ký ai đã xem quyết định là gì?
6. Nếu có quyết định thay thế sau khi đã hoàn tiền thành công, vì sao không xóa bản cũ và giao dịch cũ để giữ màn hình gọn?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. **Hai mức kết luận khác nhau.** Đủ dữ liệu chỉ cho phép chuyển hồ sơ điện tử; kết luận có thẩm quyền phải có nguồn, phạm vi và phiên bản riêng. Dùng một nhãn sẽ che điểm chờ và khiến nhân viên hiểu nhầm trách nhiệm.
2. **Không.** Mã băm giúp phát hiện thay đổi tập dữ liệu được chọn; không chứng minh ai phát hành, họ có thẩm quyền gì hay nguồn đó đáng tin cậy. Vẫn phải kiểm chứng nguồn và quyền phát hành.
3. **Không.** Không phản hồi chỉ tạo điểm chờ và cảnh báo điều phối; `NOT_AUTHORIZED` phải là kết luận do đầu mối chịu trách nhiệm phát hành. Tự chuyển sẽ tạo quyết định không có nguồn.
4. **Không.** Hợp nhất định danh nguồn cần lưu liên kết và dấu vết, không thay thế xác minh tư cách nhận tiền. Nếu thay đổi ảnh hưởng phạm vi đã xét thì cần phiên bản/xác nhận lại, không sửa ngược chứng từ.
5. **Nguồn gốc giải thích ai/cái gì tạo hoặc sửa bản ghi; nhật ký ghi sự kiện sử dụng/truy cập.** Một bản quyết định có thể có nhiều lần đọc bởi những người khác nhau nhưng không vì thế trở thành nhiều phiên bản quyết định. Hai loại dấu vết phải liên kết được, không thay thế nhau.
6. **Vì sẽ mất căn cứ của hành động đã diễn ra.** Lưu bản thay thế cùng quan hệ phiên bản, mở việc xem xét ảnh hưởng và xử lý tài chính qua luồng được phê duyệt riêng. Không tự đảo khoản tiền hoặc viết lại lịch sử từ kết luận mới.

</details>

## Checklist trước khi xuất bản

- [ ] Nhãn hành chính, kết luận có thẩm quyền và tài chính tách riêng; hồ sơ đủ giấy tờ chưa bị hiển thị như đã phê duyệt.
- [ ] Mọi quyết định trong ví dụ gắn với mã hồ sơ, phiên bản và phạm vi dòng cụ thể, không chỉ với mã người bệnh.
- [ ] Chủ quy trình cung cấp đầu mối phát hành cuối cùng; xác nhận chuyên môn và chính sách chỉ được dẫn chiếu, không bị chuyển thành tiêu chí tự xét trong bài.
- [ ] Chính sách được lưu theo phiên bản mà đầu mối xác nhận cho hồ sơ, không tự ghi đè bằng bản mới nhất trong danh mục.
- [ ] Đã kiểm chứng nhánh thiếu nguồn, chờ xác minh, phiên bản cũ và hai bản ghi mâu thuẫn; không có nhánh mặc định tự phê duyệt/từ chối.
- [ ] Thông điệp cùng khóa/cùng nội dung không nhân đôi tác động; cùng khóa/khác nội dung có việc đối chiếu và giữ nguyên lịch sử.
- [ ] Quyền được kiểm tra tại nơi thực thi; vai trò tiếp nhận không sửa được kết luận dù gọi dịch vụ trực tiếp; tài liệu nguồn vẫn kiểm soát quyền riêng.
- [ ] Phê duyệt tài chính tách khỏi quyết định nghiệp vụ; nghĩa vụ, tiền đã thu, khoản chi và công nợ của từng bên đối chiếu khớp số liệu giả lập.
- [ ] Giao dịch tiền chưa rõ kết quả có chủ sở hữu đối soát và khóa chống lặp riêng, không bị đánh dấu hoàn tất hoặc phát sinh lệnh chi mới để thử lại.
- [ ] Lưu nguồn gốc, sự kiện truy cập, quan hệ thay thế và tham chiếu đối soát theo quyền; mọi tình huống chỉ là hồ sơ giả lập, không chứa hướng dẫn chuyên môn hoặc xử lý hiện vật.

## Tài liệu tham khảo

Các nguồn sau hỗ trợ mô hình hóa công việc, nguồn gốc bản ghi và kiểm tra truy cập. Chúng **không** xác lập điều kiện nhận trả thuốc, chính sách cơ sở hay quyền lợi tài chính; bộ trạng thái và số tiền trong bài là thiết kế giả lập, không phải quy định của FHIR.

1. [HL7 FHIR R4 – Task, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/task.html): tra cứu mô hình công việc, tiến độ, chủ sở hữu và liên kết đầu vào/đầu ra, phục vụ phân biệt việc chờ xác nhận với kết luận được cung cấp.
2. [HL7 FHIR R4 – Provenance, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html): tra cứu tác nhân, hoạt động, tài nguyên/phiên bản mục tiêu và nguồn hình thành bản ghi, phục vụ lưu quan hệ quyết định–hồ sơ–phiên bản.
3. [HL7 FHIR R4 – AuditEvent, Scope and Usage; Background and Context](https://hl7.org/fhir/R4/auditevent.html): tra cứu bản ghi sự kiện kiểm tra an ninh và truy cập, phục vụ phân biệt lịch sử sử dụng quyết định với nguồn gốc tạo quyết định.
