# Thu trước dịch vụ và xác nhận đủ điều kiện chuyển sang thực hiện

> **Trọng tâm bài học:** Phân biệt phân bổ phí giả lập, xác nhận, biên nhận mô phỏng và trạng thái bàn giao của một yêu cầu tùy chọn sao thêm bản giấy phiếu xác nhận lịch hẹn hành chính. **Nguyên tắc cốt lõi:** Kết luận sẵn sàng phải gắn đúng yêu cầu, đúng bộ phiên bản, đúng người nhận và có bằng chứng; một mã xác nhận không tự tạo quyền nhận tài liệu hay chứng minh công việc đã hoàn tất.

> **Phạm vi học tập:** Bài thuộc nghiệp vụ thu tiền trong cơ sở y tế, nhưng toàn bộ luồng minh họa chỉ là **mô phỏng bàn giao hành chính cho yêu cầu tùy chọn sao giấy một phiếu xác nhận lịch hẹn không chứa nội dung lâm sàng**. “Đủ điều kiện” trong bài luôn có nghĩa là đủ dữ kiện để chuyển **công việc sao giấy tùy chọn** đến hàng đợi hành chính. Biên nhận, thông báo thanh toán và cờ sẵn sàng này **không bao giờ quyết định quyền tiếp cận khám, điều trị hay cấp cứu**. Luồng lâm sàng, luồng khẩn cấp và quyết định chuyên môn nằm ngoài phạm vi, không phụ thuộc vào kết quả mô phỏng này.
>
> Mọi mã, số tiền, quy tắc phân bổ và xác nhận dưới đây đều giả lập. Bài không thực hiện thu, chi, chuyển tiền, hoàn tiền; không cung cấp hướng dẫn ngân hàng, chẩn đoán, điều trị hay tư vấn pháp lý. Không áp dụng các giả định trong bài thành chính sách thu phí ngoài đời.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Tách yêu cầu sao giấy, trách nhiệm phí giả lập, xác nhận và nhiệm vụ bàn giao thành các đối tượng riêng.
2. Giải thích vì sao một biên nhận không tự chứng minh công việc hành chính đã được nhận hoặc hoàn tất.
3. Lập điều kiện sẵn sàng có giới hạn phạm vi, có phiên bản và có lý do khi chưa thể kết luận.
4. Theo dõi riêng phần người bệnh, đơn vị hỗ trợ giả lập và bảo hiểm chịu, không đồng nhất “bên chịu phí” với “bên đã có xác nhận”.
5. Mô tả phản ứng khi trùng thông điệp, hủy yêu cầu, đổi nội dung sao giấy hoặc xác nhận đến sau hủy mà không sửa mất lịch sử.

## 1. Vấn đề nghiệp vụ cần làm rõ

Trong một mô hình quản lý vận hành, có thể xuất hiện hai thông điệp khác nhau:

- Bộ phận theo dõi tài chính ghi nhận một xác nhận cho yêu cầu hành chính.
- Bộ phận sao giấy nhận việc chuẩn bị bản sao được yêu cầu.

Nếu hệ thống chỉ có một ô “đã thu tiền” và dùng ô này cho cả hai việc, người dùng khó biết xác nhận thuộc yêu cầu nào, phiên bản nào, ai chịu phần phí nào, và công việc sao giấy đã thật sự được bàn giao hay chưa. Sai lệch càng dễ xảy ra khi thông điệp đến lặp, đến muộn hoặc yêu cầu đã bị hủy.

Bài học này phân tích điểm nối đó bằng một yêu cầu rất hẹp: người bệnh tự chọn nhận thêm bản sao giấy của **phiếu xác nhận lịch hẹn hành chính**. Bản gốc và trạng thái lịch hẹn không bị thay đổi bởi việc có yêu cầu bản sao hay không. Yêu cầu sao giấy không phải điều kiện để đến khám, không phải chỉ định dịch vụ chuyên môn và không phải phương thức trả kết quả lâm sàng.

## 2. Xác định đúng đối tượng trước khi đặt điều kiện

### 2.1. Các đối tượng không được gộp

| Đối tượng | Vai trò trong bài | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh `P-SIM-028` | Tham chiếu định danh giả lập | Một hồ sơ không phải một lịch hẹn hay một khoản đã xác nhận |
| Lịch hẹn `A-SIM-045` | Nguồn của phiếu xác nhận lịch hẹn hành chính | Không tự sinh lịch hẹn mới khi yêu cầu thêm bản sao |
| Lượt khám | Không cần tạo để làm bài; chỉ là đối tượng khác trong hệ thống cơ sở y tế | Sao giấy hoặc có biên nhận không chứng minh người bệnh đã đến khám |
| Chỉ định chuyên môn | Ngoài phạm vi | Yêu cầu sao giấy không trở thành chỉ định và không cho phép thực hiện chuyên môn |
| Kết quả chuyên môn | Ngoài phạm vi, không có dữ liệu kết quả trong tình huống | Hoàn thành bản sao phiếu lịch hẹn không có nghĩa kết quả chuyên môn đã có hoặc được phép công bố |
| Yêu cầu sao giấy `COPY-SIM-002` | Công việc hành chính tùy chọn đang phân tích | Không tạo quyền truy cập mới vào hồ sơ người bệnh |
| Ảnh chụp điều kiện phí giả lập | Cố định nội dung, số lượng và phân bổ của yêu cầu tại một phiên bản | Không phải xác nhận đã có tiền thực tế |
| Xác nhận mờ đục `CONF-SIM-…` | Mã tham chiếu do nguồn mô phỏng cung cấp | Không phải lệnh thu, chuyển tiền hoặc bằng chứng độc lập về quyền nhận dữ liệu |
| Nhiệm vụ sao giấy `TASK-COPY-SIM-002` | Theo dõi bàn giao, nhận việc và hoàn tất bản sao | Trạng thái sẵn sàng không đồng nghĩa đã hoàn tất |

“Xác nhận mờ đục” nghĩa là bài chỉ dùng một mã tham chiếu và kết quả kiểm tra từ nguồn mô phỏng, không suy diễn nội dung bên trong mã, không xử lý tài khoản, thẻ, thông tin ngân hàng hoặc phương thức giao dịch. Một mã được hiển thị trên màn hình không tự trở thành xác nhận hợp lệ.

### 2.2. Hai câu hỏi phải có câu trả lời riêng

**Câu hỏi A: Yêu cầu hành chính đang nói đến việc gì?**

Cần biết người yêu cầu đã chọn nhận bản sao nào, số bản, phiên bản phiếu nguồn và người nhận được phép. Phạm vi tài liệu trong bài chỉ gồm mã lịch hẹn, thời gian hẹn và địa điểm hành chính giả lập; không đưa lý do khám, chỉ định hay kết quả vào bản sao.

**Câu hỏi B: Các dữ kiện hành chính của phiên bản này đã nhất quán để bàn giao chưa?**

Cần biết phân bổ phí giả lập đã được xác định, các mã xác nhận phù hợp với đúng ảnh chụp điều kiện và không có hủy hoặc thay đổi chưa xử lý. Câu trả lời cho B không thay thế câu trả lời cho A, không mở quyền xem dữ liệu và không có ý nghĩa cho việc tiếp cận chăm sóc.

## 3. Hợp đồng dữ liệu tối thiểu cho yêu cầu sao giấy

Các tên trường sau là mô hình minh họa nội bộ, không phải cấu trúc FHIR hay giao diện giao dịch tài chính có thể triển khai trực tiếp.

| Nhóm dữ liệu | Trường giả lập | Ý nghĩa cần thống nhất |
|---|---|---|
| Phạm vi | `requestType`, `requestId` | Loại cố định `OPTIONAL_NONCLINICAL_PAPER_COPY`; định danh duy nhất của yêu cầu |
| Liên kết | `patientRef`, `appointmentRef`, `sourceDocumentVersion` | Tham chiếu hồ sơ, lịch hẹn và phiên bản phiếu hành chính; không đính kèm toàn bộ hồ sơ |
| Ý định | `optionalRequestAccepted`, `copyQuantity` | Người yêu cầu đã chọn dịch vụ tùy chọn và số bản cụ thể |
| Quyền cung cấp | `disclosureCheckRef`, `recipientRef`, `disclosureState` | Kết quả kiểm tra quyền nhận bản sao theo quy tắc giả lập đã phê duyệt; độc lập với thông tin phí |
| Ảnh chụp điều kiện | `requestVersion`, `priceSnapshotVersion`, `allocationVersion` | Bộ phiên bản làm căn cứ cho xác nhận và bàn giao |
| Phân bổ | `responsibilityLines` | Mỗi dòng ghi bên chịu phí, số tiền giả lập, loại tiền và căn cứ phân bổ mô phỏng |
| Xác nhận | `confirmationRefs`, `fixtureValidationState` | Chỉ tham chiếu mã mờ đục và kết quả kiểm tra trên dữ liệu giả lập |
| Trạng thái | `requestState`, `administrativeReadiness`, `readinessReason` | Tình trạng yêu cầu, kết luận sẵn sàng và lý do chi tiết |
| Bàn giao | `handoffId`, `handoffVersion`, `taskState`, `receivingUnit` | Phân biệt đã phát thông điệp, đã nhận việc và đã hoàn tất |
| Lưu vết | `actorRef`, `eventId`, `recordedAt`, `supersedesRef` | Ai ghi nhận, sự kiện nào, thời điểm ghi và liên hệ với bản bị thay thế |

Không lưu dữ liệu không cần cho bản sao chỉ vì hệ thống nguồn có sẵn. Ví dụ, người thực hiện sao giấy không cần biết số dư của người bệnh, các khoản của lượt khám khác hay nội dung điều trị.

Một lịch hẹn có thể được tham chiếu bởi nhiều yêu cầu sao giấy độc lập. Không dùng riêng `appointmentRef` để chống trùng, vì người bệnh có thể tạo yêu cầu bản sao thứ hai một cách có chủ ý. Chống trùng cần dựa vào định danh yêu cầu và định danh sự kiện của chính yêu cầu đó.

## 4. Tình huống giả lập và trách nhiệm từng bên

### 4.1. Dữ kiện gốc

Cơ sở mô phỏng `CS-SIM-01` nhận yêu cầu tùy chọn `COPY-SIM-002`:

- Hồ sơ giả lập: `P-SIM-028`.
- Lịch hẹn tham chiếu: `A-SIM-045`.
- Phiếu nguồn: `APPT-SLIP-SIM-045`, phiên bản `DOC-v1`.
- Nội dung: thêm hai bản sao giấy phiếu xác nhận lịch hẹn hành chính, không chứa nội dung lâm sàng.
- Phiên bản yêu cầu: `REQ-v1`; ảnh chụp giá: `PRICE-v1`; phân bổ: `ALLOC-v1`.
- Giá mô phỏng: `15.000 VND/bản`; số lượng: `2 bản`.
- Tổng giá trị giả lập: `2 × 15.000 = 30.000 VND`.
- Quyền nhận bản sao: dữ liệu bài tập đã có kết quả `DISC-SIM-01 = VERIFIED` cho người nhận giả lập `RECIP-SIM-028` và đúng phiếu nguồn `DOC-v1`.
- Không có lượt khám hoặc chỉ định chuyên môn nào được tạo bởi yêu cầu này.

Trong tình huống học tập, đơn vị hỗ trợ hành chính giả lập đồng ý chịu một phần phí. Đây không phải chương trình bảo hiểm hay quy tắc ngoài đời.

| Bên chịu phần phí mô phỏng | Trách nhiệm đã xác định | Tham chiếu xác nhận từ nguồn mô phỏng | Kết quả kiểm tra ban đầu |
|---|---:|---|---|
| Người bệnh giả lập `P-SIM-028` | 20.000 VND | `CONF-SIM-A` | `MATCHED` với `REQ-v1/PRICE-v1/ALLOC-v1` |
| Đơn vị hỗ trợ `SUPPORT-SIM-01` | 10.000 VND | Chưa có | `MISSING` |
| Bảo hiểm | 0 VND | Không áp dụng | `NOT_APPLICABLE` theo dữ kiện bài |
| **Tổng** | **30.000 VND** | | |

Tại thời điểm ban đầu, có thể kết luận phân bổ cộng đủ 30.000 VND và có một dòng đã có xác nhận phù hợp trong mô phỏng. Chưa thể kết luận bộ xác nhận cho yêu cầu sao giấy đã hoàn chỉnh. Không ghi người bệnh phải chịu thay 10.000 VND của đơn vị hỗ trợ, không suy ra bảo hiểm chịu phần còn lại và không tạo thao tác yêu cầu thanh toán thật.

### 4.2. Ý nghĩa của “thu trước” trong giới hạn bài này

Cụm “thu trước dịch vụ” trong đề bài được mô hình hóa thành **thứ tự các sự kiện giả lập**: nguồn mô phỏng đưa ra các xác nhận phù hợp trước khi công việc sao giấy tùy chọn được phát sang hàng đợi hành chính. Bài chỉ phân tích dữ liệu và bàn giao, không mô tả cách thu tiền.

Khoản được phân bổ, xác nhận phù hợp, bản ghi biên nhận mô phỏng và nhiệm vụ sao giấy là bốn điều khác nhau:

1. **Phân bổ** trả lời phần giá trị giả lập nào thuộc bên nào.
2. **Xác nhận** là dữ kiện từ nguồn mô phỏng cần đối chiếu với đúng yêu cầu và phiên bản.
3. **Biên nhận mô phỏng**, nếu hiển thị, là bản biểu diễn có tham chiếu; không được tự dùng làm điều kiện duy nhất.
4. **Nhiệm vụ sao giấy** trả lời ai đã nhận công việc và đang ở bước nào.

Không suy ra doanh thu, nghĩa vụ pháp lý, thời điểm hạch toán hoặc tình trạng quyết toán thực tế từ các dữ kiện này.

## 5. Tách các trục trạng thái

### 5.1. Trạng thái yêu cầu tùy chọn

| Trạng thái | Ý nghĩa |
|---|---|
| `DRAFT` | Đang mô tả yêu cầu sao giấy, chưa chốt dữ kiện |
| `ACTIVE` | Yêu cầu tùy chọn đã được xác nhận trong bài tập |
| `CANCELLED` | Người yêu cầu đã hủy công việc sao giấy |
| `COMPLETED` | Đã hoàn tất công việc hành chính theo phạm vi được phép |

### 5.2. Kết quả kiểm tra bộ xác nhận giả lập

| Kết quả | Ý nghĩa |
|---|---|
| `NOT_EVALUATED` | Chưa có kết luận trên bộ phiên bản hiện tại |
| `INCOMPLETE` | Còn thiếu xác nhận phù hợp cho một dòng trách nhiệm |
| `MATCHED` | Các tham chiếu cần thiết đều được nguồn mô phỏng xác nhận phù hợp với ảnh chụp hiện hành |
| `EXCEPTION_REVIEW` | Có sai liên kết, phiên bản cũ, thông báo điều chỉnh hoặc mâu thuẫn dữ liệu cần người phụ trách xem xét |

`MATCHED` chỉ có ý nghĩa trong bộ dữ liệu giả lập này, không chứng minh tiền ngoài đời đã được quyết toán. Số tiền phân bổ bằng không không đòi hỏi tạo xác nhận khống; dòng bảo hiểm 0 VND được ghi rõ không áp dụng theo dữ kiện.

### 5.3. Trạng thái bàn giao sao giấy

| Trạng thái | Ý nghĩa |
|---|---|
| `NOT_READY` | Chưa đủ dữ kiện hành chính của công việc sao giấy tùy chọn |
| `READY_FOR_ADMIN_COPY` | Có thể tạo bàn giao hành chính cho đúng yêu cầu, đúng phiên bản |
| `DISPATCHED` | Đã ghi nhận phát bàn giao, chưa chứng minh đơn vị nhận đã tiếp nhận |
| `ACKNOWLEDGED` | Đơn vị sao giấy đã xác nhận nhận việc |
| `COPY_IN_PROGRESS` | Công việc hành chính đang được thực hiện |
| `COPY_COMPLETED` | Đã hoàn tất theo bằng chứng hoàn thành giả lập |
| `CANCELLED` | Bàn giao không còn hiệu lực cho công việc sao giấy này |

Đổi sang `READY_FOR_ADMIN_COPY` không được đổi trạng thái lịch hẹn, tạo lượt khám, cấp quyền lâm sàng, cập nhật chỉ định hoặc xác nhận đã trả kết quả. Trong giao diện, nên hiển thị đầy đủ nhãn “Sẵn sàng bàn giao sao giấy hành chính tùy chọn”, tránh nhãn trống ngữ cảnh như “Được phép thực hiện”.

## 6. Điều kiện sẵn sàng và lý do chưa sẵn sàng

### 6.1. Hợp đồng quyết định giới hạn phạm vi

Bảng dưới là yêu cầu nghiệp vụ của bài tập, không phải thuật toán thanh toán hoặc quy tắc tiếp nhận y tế.

| Điều cần kiểm tra | Dữ kiện cần có | Nếu không phù hợp trong bài tập |
|---|---|---|
| Đúng phạm vi | Loại yêu cầu là sao giấy hành chính tùy chọn, phiếu không có nội dung lâm sàng | Không áp dụng bộ quy tắc này; ghi nhận sai phạm vi để người phụ trách hành chính xử lý |
| Yêu cầu còn hiệu lực | `ACTIVE`, chưa hủy, số bản đã chốt | Công việc sao giấy chưa có kết luận sẵn sàng |
| Đúng tài liệu và người nhận | Tham chiếu phiếu, phiên bản và kết quả kiểm tra quyền nhận phù hợp | Chưa phát bàn giao sao giấy; trạng thái tài chính không tạo quyền cung cấp tài liệu |
| Phân bổ nhất quán | Tổng các dòng trách nhiệm bằng tổng giá trị giả lập, không có dòng chưa xác định | Ghi nhận mâu thuẫn dữ liệu phân bổ |
| Xác nhận phù hợp | Nguồn mô phỏng xác nhận từng tham chiếu cần thiết đúng bộ phiên bản hiện hành | Ghi rõ thiếu dòng nào hoặc sai phiên bản nào; không cộng hoặc đòi thu lại |
| Không có thay đổi chưa xử lý | Không có sự kiện hủy, thay số bản hoặc thay phiếu nguồn đang chờ phân loại | Tính lại trạng thái hành chính trên ảnh chụp mới |
| Không trùng bàn giao | Chưa có bàn giao đang hiệu lực cho cùng yêu cầu và cùng phiên bản | Trả lại tham chiếu bàn giao đã có, không phát thêm việc |

Có thể diễn đạt điều kiện bằng mệnh đề nghiệp vụ:

```text
Sẵn sàng bàn giao sao giấy hành chính tùy chọn khi:
  đúng phạm vi sao giấy phiếu hành chính
  VÀ yêu cầu còn hiệu lực
  VÀ quyền cung cấp đúng phiếu cho đúng người nhận đã được xác minh
  VÀ bộ phiên bản yêu cầu, giá giả lập, phân bổ và tài liệu nguồn còn khớp
  VÀ bộ tham chiếu xác nhận giả lập hiện hành được đánh giá MATCHED
  VÀ không có thay đổi chưa xử lý
  VÀ chưa tồn tại bàn giao hiệu lực tương đương.

Kết quả duy nhất: trạng thái và lý do của công việc sao giấy tùy chọn.
Không có đầu ra quyết định tiếp cận chăm sóc, cấp cứu hay thực hiện chuyên môn.
```

Nếu bộ phận tiếp nhận có tình huống lâm sàng hoặc khẩn cấp, không tra cứu cờ này để quyết định chăm sóc. Các tuyến đó vận hành ngoài bài tập, độc lập với biên nhận và xác nhận sao giấy.

### 6.2. Không dùng cờ tổng quát thiếu ngữ cảnh

Một cờ `paid = true` không mô tả được:

- Thuộc yêu cầu nào và phiên bản nào.
- Phần trách nhiệm của bên nào đã có xác nhận.
- Xác nhận còn phù hợp sau khi đổi số bản hay không.
- Người nhận có được phép nhận đúng tài liệu đó hay không.
- Công việc hành chính đã được tiếp nhận chưa.

Tối thiểu, kết quả sẵn sàng cần kèm `requestId`, bộ phiên bản, danh sách lý do, thời điểm đánh giá và tham chiếu các bằng chứng mô phỏng. Không để người dùng chép cờ từ lịch hẹn hoặc lượt khám sang yêu cầu sao giấy.

## 7. Sản phẩm mẫu: từ xác nhận đến hoàn tất bàn giao sao giấy

Đây là sản phẩm phân tích đầu-cuối cho dữ kiện tại mục 4: bảng diễn tiến, gói bàn giao và bản ghi kết thúc có thể đối chiếu với AC-01 đến AC-10 ở mục 10. Các mã bên dưới là dữ liệu kiểm thử trên giấy, không phải giao diện thực hiện thu tiền hay cung cấp dịch vụ chuyên môn.

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu sao giấy tùy chọn"] --> B["Xác minh phạm vi phiếu hành chính và quyền nhận"]
    B --> C["Chốt ảnh chụp yêu cầu và phân bổ giả lập"]
    C --> D["Nhận mã xác nhận từ nguồn mô phỏng"]
    D --> E["Đối chiếu tham chiếu và bộ phiên bản"]
    E --> F{"Dữ kiện hành chính đã khớp?"}
    F -- Chưa --> G["Ghi lý do cho công việc sao giấy"]
    G --> L{"Yêu cầu còn hiệu lực và đúng phạm vi?"}
    L -- Có --> D
    L -- Không --> M["Kết thúc đánh giá hoặc ghi ngoại lệ hành chính; giữ lịch sử"]
    F -- Có --> H["Sẵn sàng bàn giao sao giấy"]
    H --> I["Phát bàn giao duy nhất theo phiên bản"]
    I --> J["Đơn vị sao giấy xác nhận nhận việc"]
    J --> K["Hoàn tất công việc hành chính và lưu vết"]
```

Sơ đồ chỉ có công việc sao giấy hành chính. Không có nhánh trì hoãn chăm sóc và không có liên kết điều khiển sang tiếp nhận khám hoặc cấp cứu.

### 7.1. Dòng diễn tiến chuẩn của `COPY-SIM-002`

| Mốc giả lập | Sự kiện | Kết quả có thể xác nhận |
|---|---|---|
| T0 | Chốt `REQ-v1/PRICE-v1/ALLOC-v1/DOC-v1` | Tổng giá trị mô phỏng 30.000 VND; người bệnh 20.000 VND; hỗ trợ 10.000 VND; bảo hiểm 0 VND |
| T1 | Nhận `CONF-SIM-A`; nguồn mô phỏng báo `MATCHED` cho dòng người bệnh | Bộ xác nhận còn `INCOMPLETE`; thiếu dòng hỗ trợ, không chuyển trách nhiệm sang người bệnh |
| T2 | Nhận `CONF-SIM-B`; nguồn mô phỏng báo `MATCHED` cho dòng hỗ trợ của cùng bộ phiên bản | Bộ xác nhận trở thành `MATCHED`; vẫn cần các điều kiện quyền nhận, hiệu lực và chống trùng |
| T3 | Đánh giá các điều kiện hành chính còn lại đều phù hợp | Lưu kết luận `READY_FOR_ADMIN_COPY` với tham chiếu bằng chứng |
| T4 | Phát `HANDOFF-SIM-002-v1` đến `COPY-QUEUE-SIM-01` | `DISPATCHED`; chưa ghi là đơn vị sao giấy đã nhận việc |
| T5 | Đơn vị nhận xác nhận `ACK-SIM-002-v1` | `ACKNOWLEDGED`; nhiệm vụ thuộc người nhận việc được phân quyền |
| T6 | Nhận bằng chứng hoàn tất sao giấy `DONE-SIM-002-v1` | `COPY_COMPLETED`; lịch hẹn và dữ liệu chuyên môn không thay đổi |

Mỗi mốc là sự kiện giả lập về dữ liệu, không thực hiện giao dịch hay tạo biên lai thật. Tại T6, việc “hoàn tất” vẫn chỉ là sao giấy; không phải xác nhận khám xong hoặc đã nhận kết quả chuyên môn.

### 7.2. Nội dung bàn giao cần đủ nhưng không quá mức

Gói bàn giao hành chính gồm:

- `handoffId`, `requestId`, `requestVersion` và đơn vị nhận việc.
- Loại công việc sao giấy tùy chọn và số bản.
- Tham chiếu phiếu nguồn cùng phiên bản được phép sử dụng.
- Tham chiếu kết quả xác minh người nhận và phạm vi cung cấp.
- Tham chiếu kết luận sẵn sàng, thời điểm đánh giá và ảnh chụp điều kiện.
- Lý do nếu đây là bản thay thế một bàn giao đã bị thu hồi.

Không cần sao chép thông tin phương thức thanh toán, thông tin lâm sàng hoặc chi tiết khoản phí của yêu cầu khác vào gói bàn giao. Nhân viên sao giấy không được tự diễn giải xác nhận để mở rộng số bản hay nội dung.

### 7.3. Bộ đầu ra mẫu có thể nghiệm thu

Bảng này chốt các dữ kiện chưa nêu định danh cụ thể ở dòng diễn tiến: người đánh giá là `ADMIN-SIM-01`, người nhận việc sao giấy là `COPY-STAFF-SIM-01`; cả hai được phân quyền trong mô phỏng. Mốc T3, T4, T5, T6 là thứ tự sự kiện, không phải thời hạn phục vụ ngoài đời.

| Bản ghi đầu ra | Nội dung hoàn chỉnh của nhánh chuẩn |
|---|---|
| Kết luận `READY-SIM-002-v1` tại T3 | `requestId=COPY-SIM-002`; loại `OPTIONAL_NONCLINICAL_PAPER_COPY`; bộ `REQ-v1/PRICE-v1/ALLOC-v1/DOC-v1`; `fixtureValidationState=MATCHED`; `administrativeReadiness=READY_FOR_ADMIN_COPY`; người đánh giá `ADMIN-SIM-01` |
| Căn cứ của kết luận | Yêu cầu `ACTIVE`; hai bản; `CONF-SIM-A` khớp dòng người bệnh 20.000 VND; `CONF-SIM-B` khớp dòng hỗ trợ 10.000 VND; bảo hiểm 0 VND `NOT_APPLICABLE`; `DISC-SIM-01=VERIFIED` cho `RECIP-SIM-028` nhận `APPT-SLIP-SIM-045/DOC-v1`; không có thay đổi chưa xử lý; chưa có bàn giao hiệu lực |
| Gói `HANDOFF-SIM-002-v1` tại T4 | Yêu cầu `COPY-SIM-002/REQ-v1`; việc sao hai bản phiếu `APPT-SLIP-SIM-045/DOC-v1`; người nhận bản sao `RECIP-SIM-028`; quyền nhận `DISC-SIM-01`; căn cứ `READY-SIM-002-v1`; đơn vị `COPY-QUEUE-SIM-01`; trạng thái `DISPATCHED`; không có bản bị thay thế |
| Biên nhận việc tại T5 | `ACK-SIM-002-v1` tham chiếu đúng `HANDOFF-SIM-002-v1`; người nhận việc `COPY-STAFF-SIM-01`; trạng thái `ACKNOWLEDGED`; chưa có bằng chứng hoàn tất |
| Bằng chứng tại T6 | `DONE-SIM-002-v1` tham chiếu `HANDOFF-SIM-002-v1`, đúng phiếu `DOC-v1` và hai bản đã sao trong mô phỏng; người ghi nhận `COPY-STAFF-SIM-01`; `taskState=COPY_COMPLETED`; yêu cầu chuyển `COMPLETED` |
| Dấu vết kết thúc | Liên kết T3 → T4 → T5 → T6, giữ người ghi nhận và bộ phiên bản tại từng mốc; không đổi `A-SIM-045`, không tạo lượt khám, chỉ định hoặc kết quả; không cấp thêm quyền truy cập |

Chi tiết phân bổ và mã xác nhận nằm trong hồ sơ đánh giá có phân quyền. Hàng đợi sao giấy chỉ nhận gói tối thiểu của T4, không nhận toàn bộ bảng căn cứ tài chính hoặc nội dung hồ sơ người bệnh.

**Nhánh ngoại lệ của chính sản phẩm:** Nếu tại T2 chỉ có xác nhận cũ cho `ALLOC-v0` thay vì `ALLOC-v1`, chưa tạo `READY-SIM-002-v1` và chưa phát gói T4. Ghi `EXCEPTION_REVIEW` với lý do sai phiên bản của dòng hỗ trợ, giữ nguyên phân bổ v1 và tham chiếu cũ để giải thích. Chỉ đánh giá lại khi có dữ kiện mô phỏng phù hợp; không sửa mã xác nhận, không yêu cầu thanh toán thật và không tác động lịch hẹn hay chăm sóc. Các nhánh hủy và sửa phiếu độc lập được phân tích tiếp ở mục 8.

### 7.4. Vì sao chọn các điểm thiết kế này?

1. **Bộ phiên bản thay vì một cờ chung:** `REQ/PRICE/ALLOC/DOC` cho biết chính xác kết luận đang áp dụng cho nội dung nào. Vì vậy khi tăng số bản hoặc sửa phiếu, người kiểm tra nhận ra kết luận cũ không còn đủ căn cứ, thay vì nhìn một cờ xanh không có ngữ cảnh.
2. **Tách người nhận bản sao và người nhận việc:** `RECIP-SIM-028` là bên được nhận phiếu; `COPY-STAFF-SIM-01` là người làm công việc. Việc phân công nhân viên không cấp quyền nhận tài liệu cho một người bệnh khác.
3. **Tách kết luận, phát, nhận và hoàn tất:** Bốn bằng chứng khác nhau ngăn việc báo hoàn tất ngay khi gửi gói sang hàng đợi. Nếu chỉ có T4, người giám sát thấy đúng `DISPATCHED`, còn thiếu T5 và T6.
4. **Tách căn cứ đánh giá khỏi gói làm việc:** Người đánh giá cần kiểm tra từng dòng trách nhiệm; nhân viên sao giấy chỉ cần đúng phiếu, số bản và phạm vi cung cấp. Cách này giữ khả năng giải thích mà không làm lộ dữ liệu thừa.

## 8. Ngoại lệ làm thay đổi kết luận hành chính

### 8.1. Thông điệp xác nhận đến hai lần

Nguồn mô phỏng gửi `CONF-SIM-B` hai lần với cùng định danh sự kiện. Đây là một xác nhận được phát lại, không phải hai khoản và không phải hai yêu cầu sao giấy.

Kết quả mong muốn:

- Giữ một tham chiếu xác nhận hiệu lực trong tập dữ kiện của phiên bản.
- Có thể ghi nhận lần tiếp nhận lặp trong nhật ký kỹ thuật tối thiểu.
- Không đổi tổng giá trị 30.000 VND thành 40.000 VND.
- Không sinh `HANDOFF-SIM-002-v1` lần thứ hai nếu bàn giao đã tồn tại.
- Không tạo thêm lịch hẹn hoặc lượt khám.

### 8.2. Đổi từ hai bản sang ba bản trước khi bàn giao

Trong một nhánh độc lập, người yêu cầu chọn ba bản thay vì hai. Giả định bài tập phê duyệt ảnh chụp mới `REQ-v2/PRICE-v2/ALLOC-v2`, tổng giá trị mô phỏng là `3 × 15.000 = 45.000 VND`; phân bổ mới do bài tập xác định là người bệnh 35.000 VND, đơn vị hỗ trợ 10.000 VND, bảo hiểm 0 VND.

Các xác nhận gắn với bộ `v1` phải được đánh giá lại bởi nguồn mô phỏng cho bộ mới. Bài không tự tái sử dụng hay tự cộng thêm tiền, không đề xuất thu chênh lệch. Lưu lại bộ cũ và ghi lý do thay đổi. Kết luận sẵn sàng cũ không còn áp dụng cho yêu cầu ba bản. Nếu chỉ có xác nhận cho `v1`, kết quả `v2` là chưa đủ dữ kiện hành chính, không kết luận đã có đủ 45.000 VND.

### 8.3. Hủy yêu cầu sau khi đã có bộ xác nhận phù hợp

Trong nhánh độc lập khác, người yêu cầu hủy `COPY-SIM-002` trước khi sao giấy hoàn tất:

1. Ghi sự kiện hủy công việc tùy chọn với người ghi nhận, thời điểm và lý do.
2. Đánh dấu yêu cầu sao giấy không còn hiệu lực; bàn giao tương ứng không được nhận mới như một yêu cầu đang hoạt động.
3. Nếu đã phát bàn giao, ghi một thông báo thu hồi có tham chiếu đến bản cũ và kiểm tra phản hồi của đơn vị nhận để biết công việc hành chính đã bắt đầu hay chưa.
4. Giữ các mã xác nhận và biên nhận mô phỏng trong lịch sử; không xóa để làm như chưa từng có xác nhận.
5. Tạo **hồ sơ yêu cầu xem xét điều chỉnh giả lập** liên kết yêu cầu, xác nhận và phân bổ ban đầu. Bài tập không thực hiện hoàn tiền, không coi yêu cầu điều chỉnh là hoàn tiền thành công và không quyết định số tiền được hoàn ngoài đời.

Trạng thái “đã hủy sao giấy” và “điều chỉnh được ghi nhận” là hai thông tin riêng. Trong nhánh giả lập cơ bản, nếu đề bài sau đó cung cấp hai xác nhận điều chỉnh hoàn tất cho 20.000 VND và 10.000 VND, có thể đối chiếu tổng giá trị điều chỉnh mô phỏng là 30.000 VND. Khi chưa có các xác nhận đó, phải ghi “chưa có kết luận hoàn tất điều chỉnh”. Không tự biến tình huống hủy thành lệnh chi.

Không có bước nào được dùng để hủy lịch hẹn, từ chối tiếp nhận hoặc tác động đến chăm sóc. Việc hủy chỉ liên quan yêu cầu bản sao giấy tùy chọn.

### 8.4. Xác nhận đến sau khi yêu cầu đã hủy

`CONF-SIM-B` đến muộn sau sự kiện hủy. Có thể bổ sung dữ kiện lịch sử cho hồ sơ xem xét, nhưng không được làm yêu cầu tự sống lại, không phát lại nhiệm vụ sao giấy và không xóa sự kiện hủy. Nếu người bệnh muốn yêu cầu bản sao mới, đó là một ý định hành chính mới có định danh riêng theo dữ kiện được xác nhận, không phải tác dụng phụ của thông điệp đến muộn.

### 8.5. Đổi hồ sơ tham chiếu hoặc phát hiện trùng hồ sơ

Nếu có hai hồ sơ giả lập có vẻ cùng một người, nhân viên sao giấy không được gộp chỉ vì có cùng tên hoặc có biên nhận. Quy trình rà soát và phê duyệt gộp hồ sơ là công việc độc lập. Trong bài, chỉ ghi một vấn đề liên kết định danh để bộ phận có thẩm quyền xử lý; không tự sửa mã hồ sơ trong xác nhận cũ.

Nếu sau đó bài tập cung cấp quyết định gộp đã phê duyệt, cần lưu ánh xạ tham chiếu cũ sang tham chiếu chuẩn và lịch sử phê duyệt. Không “chuyển tiền”, chuyển quyền cung cấp tài liệu hoặc gộp hai yêu cầu sao giấy chỉ dựa vào việc gộp hồ sơ.

### 8.6. Phiếu nguồn bị sửa sau khi bàn giao

Nếu `APPT-SLIP-SIM-045` được sửa thông tin hành chính và có `DOC-v2`, nhiệm vụ phải thể hiện nó đang xử lý `DOC-v1` hay `DOC-v2`. Không sửa âm thầm bản đã bàn giao. Đánh dấu bản bị thay thế, ghi lý do, người phê duyệt hành chính và phản hồi của đơn vị nhận; chỉ tạo bản bàn giao thay thế khi phạm vi cung cấp và các điều kiện hiện hành đã được xác minh lại.

Đây là sửa phiếu lịch hẹn, **không phải điều chỉnh kết quả chuyên môn**. Nếu hệ thống có kết quả chuyên môn đã điều chỉnh, việc lưu chuỗi phiên bản kết quả và quyết định cung cấp kết quả thuộc quy trình riêng có thẩm quyền. Biên nhận hoặc nhiệm vụ sao giấy không cho phép sửa, ghi đè hay công bố kết quả đó.

## 9. Quyền truy cập và trách nhiệm vận hành

Ma trận dưới là phân quyền giả lập cho bài tập, cần được xác nhận riêng nếu xây dựng hệ thống thật.

| Vai trò | Được thực hiện trong mô phỏng | Không được thực hiện |
|---|---|---|
| Tiếp nhận hành chính | Tạo yêu cầu tùy chọn; xem số bản, phiếu nguồn được phép và trạng thái của chính yêu cầu | Tự xác nhận thay nguồn; thay phần bên chịu phí; dùng cờ sao giấy để quyết định tiếp cận chăm sóc |
| Người theo dõi xác nhận giả lập | Xem phân bổ và tham chiếu xác nhận; ghi kết quả kiểm tra theo nguồn bài tập; ghi vấn đề cần xem xét | Thực hiện giao dịch thật; sửa quyền nhận tài liệu; mở nội dung lâm sàng |
| Người phụ trách cung cấp phiếu | Xác minh đúng người nhận, đúng phiếu và phiên bản trong phạm vi bài tập | Dùng biên nhận thay quyền truy cập; mở rộng sang kết quả chuyên môn |
| Nhân viên sao giấy | Nhận nhiệm vụ hiệu lực; xem phiếu hành chính tối thiểu được phép; ghi tiến độ và hoàn tất | Tự thay số bản, sửa phân bổ, xem khoản của người khác hoặc tạo lịch hẹn mới |
| Người giám sát hành chính | Xem ngoại lệ và lịch sử; phê duyệt sửa sai hành chính theo phạm vi giả lập được giao | Dùng một quyền bỏ qua chung cho tài chính, quyền nhận dữ liệu và chăm sóc |
| Người kiểm tra | Đối chiếu dữ kiện, quyết định, phiên bản và dấu vết trong phạm vi được cấp | Sửa nhật ký gốc hoặc xóa lịch sử xác nhận |

Lưu vết cần trả lời được: ai kết luận sẵn sàng, dựa trên phiên bản nào, mã xác nhận nào, quyền nhận phiếu nào, đã bàn giao cho ai và sau đó có thay đổi gì. Không ghi thông tin tài khoản, số thẻ hoặc nội dung chăm sóc vào nhật ký để “thuận tiện kiểm tra”.

## 10. Các tiêu chí kiểm chứng nghiệp vụ

Các tiêu chí sau chỉ kiểm tra dữ liệu và phản hồi hành chính của tình huống mô phỏng, không kiểm tra hay vận hành phương tiện thanh toán.

| Mã | Dữ kiện đầu vào | Kết quả cần quan sát |
|---|---|---|
| AC-01 | `v1` có dòng người bệnh phù hợp, còn thiếu dòng hỗ trợ | Bộ xác nhận `INCOMPLETE`; nêu rõ thiếu tham chiếu của hỗ trợ; không chuyển phần thiếu sang người bệnh |
| AC-02 | Đủ tham chiếu phù hợp cho `v1`, quyền nhận đúng phiếu được xác minh, yêu cầu còn hiệu lực | Có đúng một kết luận `READY_FOR_ADMIN_COPY` gắn bộ phiên bản |
| AC-03 | Có bản biên nhận hiển thị nhưng tham chiếu không khớp `requestId` | Không coi bản biên nhận là dữ kiện đủ; ghi lý do sai liên kết |
| AC-04 | Bộ xác nhận phù hợp nhưng chưa có quyền nhận phiếu | Chưa phát bàn giao sao giấy; không phát sinh quyền truy cập từ trạng thái xác nhận |
| AC-05 | Nhận lặp cùng một sự kiện sau khi đã phát bàn giao | Không tăng giá trị giả lập, không tạo nhiệm vụ sao giấy trùng |
| AC-06 | Đổi sang ba bản với bộ `v2`, chỉ có xác nhận cho bộ `v1` | Kết luận cũ không áp dụng; cần dữ kiện phù hợp bộ mới; không tự tạo thao tác thu chênh lệch |
| AC-07 | Hủy yêu cầu rồi nhận một xác nhận đến muộn | Giữ hủy có hiệu lực; bổ sung lịch sử, không tự khôi phục bàn giao |
| AC-08 | Đã phát thông điệp nhưng chưa có phản hồi nhận việc | Chỉ hiển thị `DISPATCHED`, không hiển thị đã nhận hoặc hoàn tất |
| AC-09 | Thay `DOC-v1` bằng `DOC-v2` sau bàn giao | Có chuỗi thay thế và phản hồi; không sửa âm thầm dấu vết của bản cũ |
| AC-10 | Đánh giá bất kỳ trường hợp thiếu xác nhận, hủy hoặc sai quyền nhận phiếu | Lịch hẹn, luồng khám, cấp cứu, chỉ định và kết quả chuyên môn không bị điều khiển bởi kết quả sao giấy |

Một bằng chứng kiểm chứng tốt thể hiện dữ kiện trước sự kiện, sự kiện, quyết định sau sự kiện, bộ phiên bản và lý do. Ảnh chụp riêng cờ xanh không đủ chứng minh đúng người nhận, đúng phạm vi hoặc đúng phiên bản.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hậu quả trong vận hành hành chính | Cách sửa cụ thể |
|---|---|---|
| Dùng “đã thu” cho cả phân bổ, xác nhận và hoàn tất công việc | Không biết phần nào đang thiếu và ai đang giữ việc | Tách các đối tượng, trạng thái và bằng chứng: ví dụ `MATCHED` không thay cho `ACKNOWLEDGED` hoặc `COPY_COMPLETED` |
| Chỉ so tổng 30.000 VND mà bỏ các dòng trách nhiệm | Có thể quy nhầm 10.000 VND của đơn vị hỗ trợ sang người bệnh | Kiểm tra từng dòng và phiên bản phân bổ; tổng chỉ là một phép đối chiếu |
| Dùng mã lịch hẹn làm mã thu và mã sao giấy | Một sự kiện lặp có thể tạo thêm bản sao hoặc liên kết sai | Có định danh riêng cho yêu cầu, xác nhận và bàn giao; dùng `requestId` và `eventId` để nhận ra phát lại, không dùng riêng `appointmentRef` |
| Gắn một cờ “đủ điều kiện” vào toàn bộ hồ sơ người bệnh | Cờ bị sử dụng nhầm cho các luồng khác, kể cả chăm sóc | Đặt tên có phạm vi; chỉ gắn vào yêu cầu sao giấy và không cung cấp đầu ra điều khiển lâm sàng |
| Dùng xác nhận của bộ cũ cho yêu cầu đã đổi số bản | Bàn giao dựa vào ảnh chụp không còn phù hợp | Ràng buộc bộ phiên bản và đánh giá lại trên dữ kiện mới |
| Bàn giao thành công được hiểu là hoàn tất | Khó biết yêu cầu đang ở đâu | Phân biệt phát, nhận việc, đang làm và hoàn tất |
| Hủy bằng cách xóa xác nhận và biên nhận mô phỏng | Mất khả năng giải thích lịch sử và hồ sơ điều chỉnh | Ghi sự kiện hủy, tham chiếu bản cũ, giữ nguyên dấu vết |
| Cho nhân viên sao giấy xem toàn bộ hồ sơ để “kiểm tra đủ” | Lộ dữ liệu không cần cho công việc | Chỉ cung cấp phiếu hành chính và quyền tối thiểu |

## Bài thực hành

Các bài dưới là các nhánh độc lập, không cộng dồn số lượng hoặc giá trị giữa các nhánh.

### Bài 1. Tái dựng trạng thái sau từng sự kiện

Dùng nguyên bộ `REQ-v1/PRICE-v1/ALLOC-v1/DOC-v1` và tổng giá trị 30.000 VND của tình huống gốc. Lần lượt có các sự kiện: nhận `CONF-SIM-A`, nhận `CONF-SIM-B`, đánh giá quyền nhận còn hiệu lực, phát bàn giao, chưa có phản hồi nhận việc, sau đó nhận lại đúng sự kiện `CONF-SIM-B`.

Hãy lập bảng năm cột: sự kiện, kết quả bộ xác nhận, trạng thái bàn giao, bằng chứng phải giữ và thông tin không được suy ra. Giải thích tại sao không được ghi đã hoàn tất và không tăng tổng giá trị mô phỏng sau sự kiện lặp.

### Bài 2. Hủy sau khi có xác nhận

Bắt đầu từ nhánh đã có bộ xác nhận phù hợp 30.000 VND, đã phát `HANDOFF-SIM-002-v1` nhưng chưa nhận phản hồi nhận việc và chưa có bằng chứng hoàn tất sao giấy. Người yêu cầu hủy, sau đó nguồn mô phỏng phát lại một xác nhận cũ. Hãy mô tả:

- Đối tượng nào đổi trạng thái và đối tượng nào chỉ được bổ sung lịch sử.
- Hồ sơ xem xét điều chỉnh cần liên kết những tham chiếu nào.
- Những dữ kiện còn thiếu để được ghi “điều chỉnh hoàn tất” trong bài tập.
- Vì sao việc hủy này không làm thay đổi lịch hẹn hoặc quyền tiếp cận chăm sóc.

### Bài 3. Đổi phiên bản và quyền nhận phiếu

Một nhánh độc lập đổi từ hai bản sang ba bản, tổng giá trị mô phỏng 45.000 VND, người bệnh chịu 35.000 VND và hỗ trợ chịu 10.000 VND. Bộ xác nhận hiện có chỉ tham chiếu `v1`; phiếu nguồn đổi từ `DOC-v1` sang `DOC-v2`, trong khi kết quả xác minh quyền nhận chỉ nêu `DOC-v1`.

Hãy chỉ ra ít nhất ba dữ kiện cần được đánh giá lại trước khi bàn giao sao giấy. Không đề xuất thu tiền thật hoặc sửa cờ bằng tay. Mô tả chuỗi phiên bản và thông báo người phụ trách hành chính cần thấy.

### Bài 4. Thiết kế bộ nghiệm thu chống trùng đúng phạm vi

Trong nhánh mới độc lập, có hai ý định sao giấy hợp lệ `COPY-SIM-X` và `COPY-SIM-Y`, cùng tham chiếu lịch hẹn `A-SIM-045` và phiếu `DOC-v1`. Mỗi yêu cầu có hai bản và phân bổ riêng 30.000 VND như tình huống gốc; không cộng chúng thành một yêu cầu. Nguồn bài tập cho biết mỗi yêu cầu có bộ phiên bản hiện hành, quyền nhận hợp lệ, các mã xác nhận riêng đã khớp (`CONF-X-A/B` cho X, `CONF-Y-A/B` cho Y), không bị hủy và chưa có bàn giao. Chỉ X và Y là ý định mới; mọi phát lại phía dưới đều không phải ý định mới.

Nhận ba lần gửi theo thứ tự: sự kiện `EVT-X-01` yêu cầu phát bàn giao X; phát lại đúng `EVT-X-01`; sự kiện `EVT-Y-01` yêu cầu phát bàn giao Y. Chưa có phản hồi nhận việc hoặc bằng chứng sao giấy hoàn tất.

Hãy tạo bộ đầu ra gồm:

1. Bảng kết quả ba lần gửi và số bàn giao hiệu lực cuối cùng, kèm định danh chống trùng sử dụng.
2. Năm tiêu chí Given–When–Then kiểm chứng phát lần đầu, phát lại, ý định Y, quyền dữ liệu tối thiểu và bất biến về lịch hẹn/chăm sóc.
3. Phân công rõ vai trò nào kiểm tra căn cứ, vai trò nào chỉ xem gói sao giấy; không đưa nội dung hồ sơ, ngân hàng hay giao dịch thật vào đầu ra.

## Đáp án gợi ý

<details>
<summary>Đáp án bốn bài thực hành</summary>

### Bài 1. Bảng trạng thái và bằng chứng

| Sự kiện | Kết quả bộ xác nhận | Trạng thái bàn giao | Bằng chứng phải giữ | Thông tin không được suy ra |
|---|---|---|---|---|
| Nhận `CONF-SIM-A` phù hợp | `INCOMPLETE` vì còn thiếu dòng hỗ trợ | Chưa phát; `NOT_READY` | Mã A, dòng người bệnh 20.000 VND, bộ v1 và sự kiện nhận | Không quy 10.000 VND của hỗ trợ cho người bệnh |
| Nhận `CONF-SIM-B` phù hợp | `MATCHED` cho bộ v1 | Chưa phát; cần ghi kết luận đánh giá toàn bộ điều kiện | Mã B, dòng hỗ trợ 10.000 VND và liên kết v1 | Chưa biết đơn vị sao giấy đã nhận việc |
| Xác minh quyền nhận và các điều kiện còn lại | `MATCHED` | `READY_FOR_ADMIN_COPY` | `DISC-SIM-01`, hiệu lực yêu cầu, bộ v1, không có bàn giao cũ; người đánh giá và mốc đánh giá | Cờ này không cấp quyền khám hoặc công bố kết quả |
| Phát `HANDOFF-SIM-002-v1` | `MATCHED` | `DISPATCHED` | Gói gửi, căn cứ sẵn sàng và đơn vị nhận | Phát chưa chứng minh đã được nhận |
| Chưa có phản hồi nhận việc | `MATCHED` | Vẫn `DISPATCHED` | Ghi nhận chưa có ACK; không tạo ACK giả | Chưa được ghi `ACKNOWLEDGED` hay `COPY_COMPLETED` |
| Nhận lặp cùng sự kiện `CONF-SIM-B` | Vẫn `MATCHED` | Vẫn một bàn giao `DISPATCHED` | Liên hệ đến sự kiện B đã xử lý; có thể ghi lần nhận lặp | Không có khoản hay nhiệm vụ mới |

Bộ xác nhận chuyển từ thiếu sang phù hợp theo từng dòng, không theo số lần thông điệp xuất hiện. Tổng phân bổ vẫn là 30.000 VND, người bệnh 20.000 VND, hỗ trợ 10.000 VND, bảo hiểm 0 VND; chưa có ACK hoặc bằng chứng hoàn tất nên không kết luận công việc đã xong.

### Bài 2. Hủy và xem xét điều chỉnh là hai việc khác nhau

- Yêu cầu `COPY-SIM-002` chuyển `CANCELLED`. Đánh dấu bàn giao cũ không còn hiệu lực để nhận việc mới, ghi thông báo thu hồi và chờ phản hồi đơn vị nhận. Việc thiếu ACK ban đầu không chứng minh chưa ai bắt đầu sao giấy, nên phải giữ rõ điều còn chưa biết; không khẳng định tác vụ vật lý đã được đảo ngược.
- Giữ các xác nhận, phân bổ và phiên bản ban đầu. Thông điệp phát lại chỉ bổ sung dấu vết nhận lặp, không xóa hủy, không tạo lại bàn giao và không tăng giá trị giả lập.
- Hồ sơ xem xét điều chỉnh liên kết yêu cầu, bộ `REQ-v1/PRICE-v1/ALLOC-v1/DOC-v1`, các mã xác nhận, sự kiện hủy, bàn giao/thu hồi, người ghi nhận và lý do. Chúng giúp giải thích đối tượng điều chỉnh, không phải lệnh chi.
- Chưa có kết luận điều chỉnh hoàn tất khi mới lập hồ sơ. Trong giả định của bài, cần các xác nhận điều chỉnh hoàn tất phù hợp từng dòng 20.000 VND và 10.000 VND, đúng yêu cầu/phiên bản, mới đối chiếu được tổng điều chỉnh giả lập 30.000 VND; không suy diễn hoàn tiền ngoài đời.
- Chỉ yêu cầu sao giấy tùy chọn bị hủy. Lịch hẹn `A-SIM-045`, luồng khám và cấp cứu độc lập, vì không đối tượng nào trong chúng nhận đầu ra điều khiển từ hồ sơ sao giấy.

### Bài 3. Đánh giá lại theo bộ mới

| Dữ kiện cần đánh giá lại | Vì sao và đầu ra cần thấy |
|---|---|
| Yêu cầu ba bản và ảnh chụp giá/phân bổ v2 | Ghi `REQ-v2/PRICE-v2/ALLOC-v2`; 45.000 VND = 35.000 VND người bệnh + 10.000 VND hỗ trợ + 0 VND bảo hiểm theo giả định đã cho, không tự chuyển phần hỗ trợ |
| Các xác nhận hiện chỉ thuộc v1 | Ghi rõ sai bộ phiên bản khi đánh giá v2; chưa có đủ xác nhận phù hợp v2, không tự sửa tham chiếu cũ để làm khớp |
| Phiếu nguồn `DOC-v2` | Giữ `DOC-v1` và quan hệ bị thay thế; bản mới cần đúng nội dung hành chính được phép cung cấp |
| Quyền nhận mới | `DISC-SIM-01` mới chứng minh phạm vi `DOC-v1`; cần kết quả xác minh cho đúng `DOC-v2` và người nhận, không suy quyền từ tổng giá trị đã khớp |
| Hiệu lực và bàn giao | Kiểm tra không hủy và không còn bàn giao cũ có thể thực hiện nhầm; kết luận sẵn sàng v1 không áp dụng cho nội dung v2 |

Thông báo cho người phụ trách hành chính có thể là: “Yêu cầu ba bản v2 chưa có kết luận sẵn sàng; xác nhận hiện thuộc v1 và quyền nhận hiện chỉ bao phủ DOC-v1. Cần dữ kiện mô phỏng phù hợp bộ mới và xác minh quyền nhận DOC-v2.” Thông báo không yêu cầu thu chênh lệch, không mở quyền bằng tay; chuỗi cũ được giữ để giải thích thay đổi.

### Bài 4. Hai ý định, một sự kiện phát lại

| Lần gửi | Kết quả mong đợi | Số bàn giao hiệu lực cộng dồn trong riêng nhánh này |
|---|---|---:|
| `EVT-X-01` lần đầu | Tạo `HANDOFF-X-v1`, `DISPATCHED` cho X | 1 |
| Phát lại `EVT-X-01` | Nhận ra cùng `requestId` và `eventId`; trả tham chiếu `HANDOFF-X-v1`, không tạo việc mới | 1 |
| `EVT-Y-01` lần đầu | Tạo `HANDOFF-Y-v1`, `DISPATCHED` cho Y vì có ý định và căn cứ riêng | 2 |

Ngoài nhận diện sự kiện lặp, kiểm tra bàn giao hiệu lực theo đúng yêu cầu/bộ phiên bản để không tạo trùng vì một lần gửi có mã khác. Không chống trùng chỉ bằng `appointmentRef`, vì sẽ loại nhầm ý định Y hợp lệ. Chưa có ACK hoặc bằng chứng hoàn tất cho cả hai, nên cả hai dừng ở `DISPATCHED`.

Năm tiêu chí mẫu:

1. **Given** X chưa có bàn giao và đủ căn cứ hiện hành, **When** nhận `EVT-X-01`, **Then** có đúng một `HANDOFF-X-v1` ở `DISPATCHED`, liên kết kết luận sẵn sàng của X.
2. **Given** sự kiện X đã xử lý, **When** nhận lại cùng sự kiện, **Then** trả bàn giao đã có và không tăng số bản hoặc giá trị giả lập của X.
3. **Given** Y có ý định riêng và xác nhận chỉ thuộc Y, **When** nhận `EVT-Y-01`, **Then** có một bàn giao riêng của Y; không gộp vào X chỉ vì cùng lịch hẹn.
4. **Given** nhân viên sao giấy mở gói của X, **When** xem nội dung được giao, **Then** chỉ thấy phiếu hành chính đúng phiên bản, hai bản, người nhận và phạm vi được phép; không thấy hồ sơ tài chính đầy đủ, dữ liệu lâm sàng hoặc mã xác nhận của Y.
5. **Given** đã xử lý cả ba lần gửi, **When** đối chiếu tác động, **Then** không tạo lịch hẹn hay lượt khám mới, không đổi chỉ định/kết quả và không có quyết định về khám hoặc cấp cứu từ các cờ sao giấy. Nếu bộ phận đặt lịch phát hiện trùng lịch thì chuyển vấn đề sang quy trình riêng, không gộp lịch qua công việc sao giấy.

Vai trò theo dõi xác nhận kiểm tra căn cứ giả lập; người phụ trách cung cấp phiếu xác minh quyền nhận; nhân viên sao giấy chỉ nhận gói tối thiểu và ghi nhận tiến độ. Tách vai trò giúp truy nguyên quyết định mà không dùng quyền sao giấy để mở rộng quyền xem hồ sơ.

</details>

## Câu hỏi tự kiểm tra

1. Phân bổ phí và kết quả kiểm tra bộ xác nhận trả lời hai câu hỏi khác nhau như thế nào?
2. Vì sao `MATCHED` và một bản biên nhận hiển thị vẫn chưa đủ để suy ra `READY_FOR_ADMIN_COPY`?
3. `DISPATCHED`, `ACKNOWLEDGED` và `COPY_COMPLETED` cần những bằng chứng khác nhau nào?
4. Vì sao dòng bảo hiểm 0 VND không cần xác nhận khống, và vì sao phần hỗ trợ bị thiếu không chuyển tự động sang người bệnh?
5. Nếu hồ sơ người bệnh đã được gộp bằng quyết định được phê duyệt, các xác nhận và quyền nhận phiếu cũ có tự đổi sang hồ sơ chuẩn không?
6. Khi phiếu lịch hẹn được thay bằng `DOC-v2`, bằng chứng hoàn tất sao `DOC-v1` có chứng minh đã cung cấp bản mới hoặc đã trả kết quả chuyên môn không?

<details>
<summary>Đáp án sáu câu hỏi tự kiểm tra</summary>

1. **Phân bổ** cho biết bên nào chịu phần giá trị giả lập nào; **kiểm tra bộ xác nhận** cho biết dữ kiện hiện có phù hợp từng dòng và bộ phiên bản hay chưa. Tổng phân bổ khớp không chứng minh mọi dòng đều có xác nhận phù hợp.
2. Cần đồng thời đúng loại công việc, yêu cầu còn hiệu lực, quyền nhận đúng người/đúng phiếu, bộ phiên bản hiện hành và không có thay đổi hoặc bàn giao trùng. Biên nhận chỉ là bản biểu diễn tham chiếu, không tạo quyền nhận tài liệu hoặc thay thế các kiểm tra đó.
3. `DISPATCHED` cần dấu vết phát gói cụ thể; `ACKNOWLEDGED` cần phản hồi nhận việc liên kết gói đó; `COPY_COMPLETED` cần bằng chứng hoàn tất đúng phạm vi, số bản và phiên bản. Thiếu bằng chứng ở bước sau thì không tự nâng trạng thái.
4. 0 VND được xác định là `NOT_APPLICABLE` trong fixture nên không bịa một xác nhận để làm đầy dữ liệu. Dòng hỗ trợ 10.000 VND có bên chịu riêng; thiếu tham chiếu là thiếu dữ kiện, không phải căn cứ chuyển trách nhiệm cho người bệnh hoặc bảo hiểm.
5. Không tự đổi. Cần giữ ánh xạ định danh cũ → chuẩn cùng quyết định phê duyệt, đồng thời xác minh riêng liên kết yêu cầu, phiên bản và phạm vi quyền nhận. Gộp hồ sơ không tự hợp nhất hai ý định sao giấy hay mở quyền cung cấp phiếu.
6. Không. Bằng chứng cũ chỉ chứng minh công việc được ghi cho `DOC-v1`; phải giữ chuỗi thay thế và đánh giá lại nội dung/quyền nhận cho `DOC-v2`. Cả hai đều là phiếu lịch hẹn hành chính, không phải bằng chứng công bố hay điều chỉnh kết quả chuyên môn.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định loại yêu cầu là sao thêm phiếu lịch hẹn hành chính tùy chọn, không có nội dung lâm sàng.
- [ ] Phân biệt được hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và yêu cầu sao giấy; không tạo lịch hẹn/lượt khám từ sự kiện sao giấy.
- [ ] Đối chiếu 2 × 15.000 = 30.000 VND và các dòng 20.000 + 10.000 + 0; không quy phần thiếu của hỗ trợ sang người bệnh.
- [ ] Mỗi xác nhận được kiểm tra đúng yêu cầu và bộ `REQ/PRICE/ALLOC/DOC`; giữ lý do cụ thể cho sai liên kết hoặc phiên bản cũ.
- [ ] Kết luận sẵn sàng có người đánh giá, mốc đánh giá, bằng chứng và đúng phạm vi quyền nhận phiếu; biên nhận không thay thế quyền này.
- [ ] Lần phát lại cùng sự kiện không tạo thêm bàn giao, số bản hoặc giá trị; hai ý định hợp lệ cùng lịch hẹn vẫn được phân biệt.
- [ ] Tách bằng chứng phát, nhận việc và hoàn tất; không hiển thị hoàn tất khi chỉ có `DISPATCHED`.
- [ ] Hủy sao giấy giữ lịch sử, theo dõi thu hồi và không bị đảo ngược bởi xác nhận đến muộn; hồ sơ xem xét điều chỉnh chưa được gọi là điều chỉnh hoàn tất.
- [ ] Thay số bản hoặc phiếu nguồn tạo chuỗi phiên bản có căn cứ; không sửa âm thầm gói đã bàn giao hoặc xác nhận cũ.
- [ ] Gói sao giấy và nhật ký chỉ chứa dữ liệu tối thiểu được phân quyền; không có tài khoản, thẻ, dữ liệu chăm sóc hoặc khoản của yêu cầu khác.
- [ ] Mọi nhánh thiếu dữ kiện, sai quyền, hủy và phát lại đều không điều khiển tiếp cận khám, điều trị hoặc cấp cứu; không có giao dịch thật hay hướng dẫn lâm sàng/pháp lý.

## Ghi nhớ

Phân tích điểm bàn giao cần trả lời đồng thời ba việc: dữ kiện thuộc đúng phiên bản nào, ai được nhận đúng phiếu nào, và công việc thực sự đã đến bước nào. Giữ riêng phân bổ, xác nhận và bằng chứng công việc giúp giải thích ngoại lệ mà không sửa mất lịch sử hoặc vượt phạm vi hành chính tùy chọn.

## Tài liệu tham khảo

- [HL7 FHIR R4, Task](https://hl7.org/fhir/R4/task.html): mô tả tài nguyên theo dõi một công việc và tình trạng hoàn thành; có phân biệt trạng thái công việc với thông tin nghiệp vụ liên quan. Đây là tham khảo cho tư duy tách nhiệm vụ sao giấy khỏi các đối tượng khác, không phải ánh xạ bắt buộc của mô hình minh họa.
- [HL7 FHIR R4, PaymentNotice](https://hl7.org/fhir/R4/paymentnotice.html): mô tả thông báo trạng thái thanh toán; tài liệu phân biệt thông báo này với quyết định quyền lợi và đối chiếu thanh toán. Tham khảo này giúp tránh coi một thông báo là lời giải cho mọi câu hỏi tài chính. Bài không sử dụng tài nguyên đó để thực hiện giao dịch.
- [HL7 FHIR R4, AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra cứu khái niệm nhật ký kiểm tra về sự kiện, tác nhân, kết quả và truy cập dữ liệu; hỗ trợ phân tích dấu vết và quyền xem nhật ký, không thay cho chứng từ hay chính sách thu phí.
- [HL7 FHIR R4, Provenance](https://hl7.org/fhir/R4/provenance.html): tra cứu nguồn gốc và hoạt động tạo/sửa một phiên bản tài nguyên, cùng tham chiếu đến tác nhân và nguồn liên quan; hỗ trợ lập luận vì sao phải giữ quan hệ phiên bản phiếu hành chính.

Tên trường, trạng thái, mức giá và bảng phân quyền trong bài do tình huống học tập giả định. Chúng không phải quy định thu phí, hướng dẫn ngân hàng, quy tắc bảo hiểm hoặc chính sách tiếp nhận y tế. Khi ghi nhớ bài học, luôn giữ giới hạn: **xác nhận và cờ sẵn sàng chỉ phục vụ yêu cầu sao giấy hành chính tùy chọn, không quyết định tiếp cận lâm sàng hay cấp cứu**.
