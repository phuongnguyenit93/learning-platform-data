# Quản lý phiên bản quy tắc quyền lợi có nguồn xác nhận và ngày áp dụng

> **Trọng tâm bài học:** Thiết kế chuỗi nguồn xác nhận → phiên bản quy tắc → bản công bố → quyết định để chứng minh hệ thống đã chọn bản nào cho một dịch vụ tại một thời điểm. **Nguyên tắc cốt lõi:** Tách khoảng hiệu lực nghiệp vụ khỏi thời điểm hệ thống được phép sử dụng thông tin; bản sửa sai tạo lịch sử mới và yêu cầu rà soát, không ghi đè quyết định cũ hoặc tự biến chênh lệch phân bổ thành thu/hoàn.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Tách thời điểm nguồn được lập, nhận, xác nhận và phê duyệt khỏi khoảng hiệu lực nghiệp vụ.
- Mô hình hóa phiên bản bất biến, bằng chứng nguồn và quyết định đã sử dụng phiên bản đó.
- Chọn đúng phiên bản theo phạm vi, mốc nghiệp vụ và thông tin đã biết; chuyển rà soát khi không có hoặc có nhiều lựa chọn hợp lệ.
- Thiết kế xử lý bản sửa sai có hiệu lực quá khứ mà không ghi đè quyết định hoặc tự động thay đổi các khoản đã ghi nhận.
- Lần theo dấu vết từ phiên bản đến hồ sơ, lượt khám, chỉ định dịch vụ và bản phân bổ bị ảnh hưởng.

## 1. Phạm vi và vấn đề vận hành

Một cơ sở y tế có thể nhận bản mô tả quy tắc, phụ lục và thông báo sửa sai vào các thời điểm khác nhau. Một quy tắc có thể được nhận hôm nay nhưng nêu ngày áp dụng trước đó; một bản khác đã được xác nhận nhưng chỉ áp dụng trong tương lai. Vì vậy, câu hỏi nghiệp vụ không phải chỉ là “bản nào mới nhất?”, mà là:

> Với đúng dịch vụ, phạm vi và mốc nghiệp vụ này, hệ thống được phép dùng phiên bản nào theo những thông tin đã được xác nhận tại thời điểm xử lý, và có thể chứng minh lựa chọn đó bằng nguồn nào?

Bài học tập trung vào quản lý quy tắc trong vận hành cơ sở y tế: tiếp nhận nguồn, xác minh, phê duyệt, công bố, chọn phiên bản và rà soát quyết định chịu ảnh hưởng. Đây không phải hướng dẫn xác định quyền lợi bảo hiểm thực tế, điều kiện được hưởng, nghĩa vụ thanh toán hoặc xử lý pháp lý.

**Tất cả tổ chức, mã, nguồn, ngày tháng, quy tắc và con số bên dưới đều giả lập.** “Bên B” và “người bệnh” trong các bảng chỉ là hai vai trò phân bổ của mô hình học tập. Kết quả phân bổ không chứng minh có bảo hiểm hợp lệ, không phải cam kết chi trả hay khoản nợ thật. Đơn vị `đvmp` là đơn vị mô phỏng, không phải tiền dùng trong giao dịch. Bài học không đưa ra chỉ định, chẩn đoán hoặc hướng dẫn điều trị.

## 2. Đặt quy tắc đúng chỗ trong chuỗi dữ liệu y tế

Không gắn một “phiên bản bảo hiểm hiện tại” duy nhất vào hồ sơ người bệnh rồi dùng cho mọi giao dịch. Một hồ sơ có thể có nhiều lượt khám, nhiều dịch vụ và nhiều mốc nghiệp vụ nằm ở các khoảng hiệu lực khác nhau.

| Đối tượng | Ý nghĩa vận hành | Quan hệ với phiên bản quy tắc |
|---|---|---|
| Hồ sơ người bệnh | Định danh và liên kết dữ liệu của một người trong hệ thống | Không tự mang kết luận quyền lợi cho mọi dịch vụ |
| Lịch hẹn | Dự kiến sử dụng khung giờ, nguồn lực | Có thể dùng để ước tính; ngày đặt lịch không tự trở thành ngày chọn quy tắc |
| Lượt khám | Ngữ cảnh tiếp nhận và xử lý một lần đến cơ sở | Tập hợp các dịch vụ liên quan; không bảo đảm mọi dịch vụ dùng cùng phiên bản |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ cụ thể | Có mã dịch vụ, trạng thái và các mốc nghiệp vụ cần đối chiếu |
| Kết quả | Sản phẩm được tạo và có thể được sửa phiên bản | Việc sửa kết quả không tự làm thay đổi mốc chọn quy tắc phân bổ |
| Quyết định phân bổ | Bản ghi giải thích hệ thống đã đề xuất phân chia giá trị như thế nào | Phải chụp phiên bản quy tắc, nguồn đầu vào và thời điểm đánh giá |
| Ghi nhận thu/đối chiếu/hoàn | Các sự kiện tài chính vận hành riêng | Không đồng nhất với quy tắc hay quyết định phân bổ; thay đổi phải qua luồng được kiểm soát |

Một chỉ định có thể có nhiều lần đánh giá, nhưng mỗi lần phải có mã quyết định riêng. Việc gộp hai hồ sơ trùng không được khiến hệ thống xóa quyết định cũ hoặc chọn lại quy tắc chỉ vì mã hồ sơ hiển thị đã thay đổi.

## 3. Bốn lớp thông tin không được trộn lẫn

### 3.1. Nguồn mô tả quy tắc

Nguồn là tài liệu hoặc thông điệp được tiếp nhận qua kênh mà quy trình nội bộ cho phép. Trong môi trường thật, cách xác thực kênh và người xác nhận do đơn vị có thẩm quyền quy định. Trong bài này, mọi nguồn mang tiền tố `SIM-SRC` và đều là chứng từ học tập không có giá trị ngoài mô phỏng.

Một nguồn tối thiểu cần có:

- Mã nguồn, tên, phiên bản tài liệu, đơn vị phát hành giả lập và kênh nhận.
- Thời điểm lập/phát hành nếu nguồn nêu; thời điểm hệ thống tiếp nhận.
- Đoạn hoặc mục làm căn cứ cho từng quy tắc được trích xuất.
- Người kiểm tra, kết quả xác minh, thời điểm và phạm vi xác nhận.
- Tham chiếu bản chụp được kiểm soát cùng dấu kiểm tra toàn vẹn; không chỉ lưu một liên kết có thể đổi nội dung.
- Quan hệ với nguồn trước: bổ sung, thay thế, sửa sai hay chưa rõ.

**Đã nhận không đồng nghĩa với đã xác nhận. Đã xác nhận nguồn cũng không đồng nghĩa với xác nhận một người được hưởng quyền lợi.** Nguồn chỉ chứng minh đầu vào của quy trình quản trị quy tắc đã qua bước kiểm tra được ghi nhận.

### 3.2. Phiên bản quy tắc được chuẩn hóa

Phiên bản là bản diễn giải có cấu trúc mà hệ thống có thể áp dụng trong phạm vi đã phê duyệt. Nó phải trỏ về đúng mục nguồn, không chỉ có một trường ghi chú “theo thông báo mới”.

Để tham khảo cách tách siêu dữ liệu của một định nghĩa quy trình, HL7 mô tả riêng `version`, `approvalDate`, `lastReviewDate`, `effectivePeriod` và `relatedArtifact` trong [FHIR R4 PlanDefinition](https://hl7.org/fhir/R4/plandefinition.html). Bài học chỉ vận dụng ý tưởng quản trị này; không khẳng định quy tắc phân bổ giả lập là tài nguyên PlanDefinition, cũng không ánh xạ nguyên trạng quy ước khoảng nửa mở bên dưới sang kiểu thời gian của FHIR.

Ví dụ, cùng một tài liệu mô phỏng có thể chứa quy tắc cho hai nhóm dịch vụ. Việc xác nhận một nhóm không cho phép coi nhóm còn lại đã được xác nhận. Tương tự, nguồn cho cơ sở `SIM-CS-A` không tự mở rộng sang cơ sở `SIM-CS-B`.

### 3.3. Lần công bố cấu hình

Phiên bản đã được phê duyệt chưa chắc đã có mặt trong cấu hình đang phục vụ. Cần một **bản công bố cấu hình** có mã riêng để biết hệ thống đã nhìn thấy tập phiên bản nào tại một thời điểm.

Mỗi bản công bố ghi nhận:

- Danh sách phiên bản được phép chọn và quan hệ thay thế giữa chúng.
- Phạm vi phục vụ, thời điểm bắt đầu được hệ thống sử dụng và người cho phép công bố.
- Kết quả kiểm thử phạm vi, khoảng hiệu lực, mốc thời gian sát biên và các tình huống phải chuyển rà soát.
- Mã bản công bố trước để tái dựng lịch sử.

### 3.4. Quyết định sử dụng quy tắc

Quyết định là bằng chứng của **một lần đánh giá**, không phải thuộc tính có thể sửa tự do trên phiên bản. Nó lưu cả đầu vào, phiên bản được chọn, bản công bố và đầu ra. Quy tắc không thay thế dữ liệu về trạng thái dịch vụ, thu tiền hoặc kết quả đối chiếu thực tế.

## 4. Hai trục thời gian và mốc nghiệp vụ

### 4.1. Thời gian hiệu lực nghiệp vụ

`effectiveFrom` và `effectiveTo` trả lời: quy tắc được mô tả là áp dụng cho mốc nghiệp vụ trong khoảng nào?

Trong mô hình bài học, dùng khoảng nửa mở:

```text
effectiveFrom <= businessAnchorAt < effectiveTo
```

Đầu khoảng được tính, cuối khoảng không được tính. Nếu có bản áp dụng từ `2032-07-01T00:00:00+07:00`, một sự kiện đúng mốc đó không thuộc bản kết thúc ở cùng thời điểm. Khoảng không có ngày kết thúc phải được biểu diễn rõ là “chưa ấn định”, không để chuỗi rỗng có nhiều cách hiểu.

Đây là quy ước mô hình hóa của bài tập, không phải khẳng định cách tính thời hạn của một chương trình bảo hiểm thật. Nếu nguồn chỉ ghi ngày mà không nêu cách hiểu giờ hoặc biên thời gian, phải ghi nhận điểm cần làm rõ; không tự suy ra để xử lý hồ sơ thật.

### 4.2. Thời gian hệ thống biết và cho phép sử dụng

Các mốc khác nhau có thể gồm:

| Mốc | Câu hỏi trả lời |
|---|---|
| `sourceIssuedAt` | Nguồn tự ghi được phát hành khi nào? |
| `receivedAt` | Cơ sở đã nhận nguồn khi nào? |
| `sourceVerifiedAt` | Nguồn và phạm vi trích xuất được kiểm tra khi nào? |
| `approvedAt` | Phiên bản chuẩn hóa được người có quyền phê duyệt khi nào? |
| `publishedAt` | Phiên bản được đưa vào bản công bố cấu hình khi nào? |
| `evaluatedAt` | Lần đánh giá dịch vụ diễn ra khi nào? |

Không được lùi `receivedAt`, `approvedAt` hoặc `publishedAt` về ngày hiệu lực để làm cho lịch sử có vẻ đúng. Nguồn đến muộn phải được ghi nhận là đến muộn.

Hai câu hỏi cần cho ra hai cách tra cứu có chủ đích:

1. **Tái dựng lịch sử:** Tại lúc quyết định cũ được tạo, hệ thống đã được phép dùng bản công bố và phiên bản nào?
2. **Rà soát theo thông tin mới:** Với cùng mốc nghiệp vụ cũ nhưng thông tin đã được phê duyệt đến hiện tại, có đề xuất khác biệt nào cần xem xét?

Câu trả lời thứ hai không tự thay thế câu trả lời thứ nhất.

### 4.3. Mốc dùng để đối chiếu hiệu lực

Mỗi phạm vi quy tắc phải nêu `anchorType`. Các mốc như ngày đặt lịch, tiếp nhận, yêu cầu dịch vụ, thực hiện dịch vụ và lập bảng kê là những dữ kiện khác nhau. Không mặc định tất cả đều dùng ngày hiện tại hoặc ngày lập bảng kê.

Trong tình huống giả lập của bài, chủ quy trình mô phỏng đã phê duyệt dùng mốc **ghi nhận hoàn thành hành chính của dịch vụ** `serviceRecordedAt`. Đây chỉ là lựa chọn của tình huống; không suy rộng sang quy tắc của bên chi trả thật. Thiếu mốc, mốc chưa được xác thực hoặc có hai mốc mâu thuẫn thì chuyển rà soát thay vì lấy mốc tiện nhất.

## 5. Dữ liệu tối thiểu và các bất biến cần bảo vệ

### 5.1. Khóa phạm vi

Khóa phạm vi ví dụ:

```text
scopeKey = đơn_vị_mô_phỏng + chương_trình_mô_phỏng
         + cơ_sở + nhóm_dịch_vụ + loại_mốc_đối_chiếu
```

Một khóa thiếu chiều phạm vi có thể làm quy tắc của cơ sở này “lọt” sang cơ sở khác. Nếu cần nhiều lớp quy tắc, quan hệ ưu tiên phải được người có quyền phê duyệt và có ca kiểm thử. Không tự đặt ưu tiên bằng thời điểm cập nhật gần nhất.

### 5.2. Mẫu bản ghi học tập

```yaml
ruleVersionId: SIM-RULE-02
ruleSetId: SIM-RULESET-A
scopeKey: SIM-B|SIM-P|SIM-CS-A|SIM-G1|SERVICE_RECORDED_AT
anchorType: SERVICE_RECORDED_AT
effectiveFrom: '2032-06-01T00:00:00+07:00'
effectiveTo: '2032-07-01T00:00:00+07:00'
sourceRef: SIM-SRC-02
sourceSection: 'Mục 2, bảng phân bổ giả lập'
sourceIssuedAt: '2032-06-04T10:00:00+07:00'
receivedAt: '2032-06-05T08:00:00+07:00'
sourceVerifiedAt: '2032-06-05T10:00:00+07:00'
approvedAt: '2032-06-05T11:00:00+07:00'
supersedesVersionId: SIM-RULE-01
replacementMode: SAME_SCOPE_AND_INTERVAL_CORRECTION
allocationExample:
  totalUnits: 1000
  partyBUnits: 650
  patientUnits: 350
unit: dvmp
```

Mẫu được rút gọn để học; thông tin người xác nhận, người phê duyệt, dấu kiểm tra toàn vẹn và mã yêu cầu thay đổi phải có trong hồ sơ quản trị liên kết. Không điền số định danh người bệnh hoặc dữ liệu hồ sơ thật vào nguồn quy tắc.

### 5.3. Các bất biến

1. **Bản đã công bố là bất biến.** Sửa nội dung, nguồn, phạm vi hoặc hiệu lực đều tạo phiên bản mới, không sửa âm thầm bản cũ.
2. **Bản công bố là bất biến.** Công bố mới thêm một mốc lịch sử; không viết lại danh sách của bản cũ.
3. **Chọn duy nhất hoặc dừng.** Với một phạm vi và mốc nghiệp vụ, tập phiên bản được phép chọn trong cùng bản công bố phải trả về đúng một lựa chọn, hoặc trạng thái cần rà soát rõ nguyên nhân.
4. **Có nguồn và phê duyệt trước khi dùng.** Nguồn chưa xác nhận hoặc bản mới ở dạng nháp không được trở thành quy tắc phục vụ.
5. **Quyết định đã ghi không bị thay thế tại chỗ.** Đánh giá lại tạo quyết định mới có quan hệ với quyết định trước.
6. **Thay đổi đề xuất không phải thay đổi giao dịch.** Chênh lệch chỉ tạo hồ sơ rà soát; điều chỉnh thu, phải thu hoặc hoàn là bước độc lập có thẩm quyền và dấu vết riêng.

Hai phiên bản sửa sai có thể cùng ghi một khoảng hiệu lực trong kho lịch sử. Điều này chỉ chấp nhận được khi bản công bố mới có quan hệ thay thế rõ, khiến tập được phép chọn trong bản công bố đó không còn nhập nhằng. Hai bản cạnh tranh mà không có quan hệ đã phê duyệt là lỗi phải chặn, không phải cơ hội để “chọn bản có lợi hơn”.

## 6. Vòng đời quản trị phiên bản

```mermaid
flowchart TD
    A[Tiếp nhận nguồn giả lập] --> B[Kiểm tra nguồn và phạm vi]
    B -->|Thiếu hoặc mâu thuẫn| H[Giữ chờ làm rõ]
    B -->|Đủ căn cứ| C[Tạo bản nháp có liên kết nguồn]
    C --> D[Kiểm thử hiệu lực và lựa chọn phiên bản]
    D -->|Không đạt| C
    D -->|Đạt| E[Người có quyền phê duyệt]
    E --> F[Công bố tập phiên bản mới]
    F --> G[Theo dõi quyết định và yêu cầu rà soát]
    G -->|Có sửa sai| A
```

Cần phân biệt **trạng thái quản trị** với **vị trí trên trục hiệu lực**:

- `DRAFT`, `UNDER_REVIEW`, `APPROVED`, `REJECTED` mô tả công việc quản trị.
- “Chưa đến ngày”, “đang trong khoảng”, “đã qua khoảng” là kết quả so sánh thời gian, không nên là nhãn thủ công duy nhất quyết định việc chọn bản.
- “Đã bị thay thế trong bản công bố hiện tại” không có nghĩa là bị xóa khỏi lịch sử.
- Tạm dừng dùng một bản do nghi ngờ nguồn phải có sự kiện quản trị, lý do, người có quyền và hàng đợi xử lý; không âm thầm quay về một bản cũ đã hết khoảng hiệu lực.

## 7. Chọn phiên bản và ghi quyết định

### 7.1. Luồng lựa chọn ở mức nghiệp vụ

1. Xác định đúng dịch vụ và bản chụp dữ liệu đầu vào cần thiết, không lấy toàn bộ bệnh án.
2. Kiểm tra trạng thái dịch vụ và việc có được phép đánh giá ở bước hiện tại hay không.
3. Xác định `scopeKey`, `anchorType`, `businessAnchorAt` và mục đích: tái dựng lịch sử hay đánh giá mới.
4. Chọn bản công bố phù hợp với thời điểm hệ thống được phép biết; tái dựng quyết định cũ ưu tiên dùng chính `publicationId` đã lưu.
5. Trong tập phiên bản được phép chọn của bản công bố đó, lọc đúng phạm vi và khoảng hiệu lực; áp dụng quan hệ thay thế đã phê duyệt.
6. Không có bản: trả `REVIEW_NO_VERSION`. Nhiều bản còn cạnh tranh: trả `REVIEW_CONFLICT`. Không dùng nháp, bản gần nhất hoặc số phiên bản lớn nhất để lấp chỗ trống.
7. Có một bản: tạo quyết định mô phỏng và lưu dấu vết, bao gồm các cảnh báo hoặc điều kiện cần rà soát khác. Việc chọn được bản không tự xác nhận người bệnh có quyền lợi thực tế.

Mã lý do phải giúp người vận hành phân biệt thiếu nguồn, thiếu mốc nghiệp vụ, khoảng hiệu lực bị hổng và xung đột phiên bản. Một lỗi chung “không có bảo hiểm” vừa sai ý nghĩa vừa có thể dẫn đến ứng xử không phù hợp.

### 7.2. Bằng chứng của một lần đánh giá

| Nhóm | Dữ liệu cần ghi |
|---|---|
| Định danh | Mã quyết định, mã chỉ định dịch vụ, mã lượt khám, tham chiếu hồ sơ theo quyền truy cập |
| Ngữ cảnh | Phạm vi, loại mốc, giá trị mốc và nguồn ghi nhận mốc |
| Cấu hình | Mã phiên bản, mã bản công bố, mã nguồn và dấu kiểm tra toàn vẹn |
| Thời gian | Thời điểm đánh giá, thời điểm thông tin được sử dụng, thời điểm ghi sự kiện |
| Đầu vào/đầu ra | Bản chụp hoặc tham chiếu bất biến tới đầu vào tối thiểu; đề xuất phân bổ; mã lý do |
| Quan hệ | Quyết định trước, yêu cầu rà soát, quyết định thay thế nếu có |
| Trách nhiệm | Người/hệ thống thực hiện, người phê duyệt ngoại lệ, căn cứ và lý do |

Không chỉ lưu tên phiên bản trên giao diện. Tên có thể trùng; mã và bản chụp có kiểm soát mới giúp tái dựng.

Khi cần đối chiếu nguồn gốc một phiên bản, [FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html) mô tả hoạt động, tác nhân và thực thể liên quan đến việc tạo hoặc sửa phiên bản tài nguyên; tham chiếu cần chỉ rõ phiên bản khi phải phân biệt các bản. Đây là cơ sở tham khảo cho dấu vết nguồn, không phải bằng chứng rằng một nguồn đã được phê duyệt trong mô phỏng hay có hiệu lực ngoài đời.

## 8. Sản phẩm mẫu: nguồn sửa sai đến sau ngày áp dụng

### 8.1. Dữ kiện độc lập của bài tập

Mọi thời điểm trong tình huống đều có múi giờ `+07:00`. Không có dữ liệu người thật hay giao dịch thật.

Phạm vi `SIM-B|SIM-P|SIM-CS-A|SIM-G1|SERVICE_RECORDED_AT` có một dịch vụ mẫu giá trị **1.000 đvmp**, số lượng 1. Mốc đối chiếu đã được chủ quy trình giả lập xác nhận là `serviceRecordedAt`.

| Thuộc tính | Phiên bản `SIM-RULE-01` | Phiên bản `SIM-RULE-02` |
|---|---|---|
| Nguồn | `SIM-SRC-01`, mục 2 | `SIM-SRC-02`, mục 2, thông báo sửa sai giả lập |
| Khoảng hiệu lực | `[01/06/2032 00:00, 01/07/2032 00:00)` | Cùng khoảng với bản 01 |
| Nguồn phát hành | 24/05/2032 09:00 | 04/06/2032 10:00 |
| Nhận nguồn | 25/05/2032 08:00 | 05/06/2032 08:00 |
| Xác nhận nguồn/phạm vi | 25/05/2032 10:00 | 05/06/2032 10:00 |
| Phê duyệt phiên bản | 25/05/2032 11:00 | 05/06/2032 11:00 |
| Công bố | `SIM-PUB-01`, 25/05/2032 12:00 | `SIM-PUB-02`, 05/06/2032 12:00 |
| Phân bổ B / người bệnh | 600 / 400 đvmp | 650 / 350 đvmp |
| Quan hệ | Bản ban đầu | Thay thế bản 01 trong cùng phạm vi và khoảng; không mở rộng sang phạm vi khác |

`SIM-PUB-01` cho phép chọn bản 01. `SIM-PUB-02` ghi nhận thay thế bằng bản 02. Kho vẫn giữ nguyên cả hai bản và cả hai lần công bố.

Đối tượng xử lý:

- Hồ sơ `SIM-PAT-01`; lịch hẹn `SIM-APT-01` tạo ngày 30/05/2032.
- Lượt khám `SIM-ENC-01` tiếp nhận ngày 02/06/2032.
- Chỉ định `SIM-ORD-01`, có `serviceRecordedAt = 02/06/2032 09:00`.
- Quyết định `SIM-DEC-01` đánh giá lúc 02/06/2032 09:05.
- Sổ vận hành mô phỏng ghi nhận người bệnh đã nộp 400 đvmp lúc 09:10; phần B đang chờ đối chiếu 600 đvmp, **chưa nhận từ B**.

### 8.2. Quyết định ban đầu phải tái dựng được

Tại 09:05 ngày 02/06, bản 02 chưa được nhận, chưa xác nhận và chưa được công bố. `SIM-DEC-01` dùng `SIM-PUB-01` và `SIM-RULE-01` với mốc dịch vụ 09:00 là kết quả đúng theo dữ kiện mà hệ thống được phép sử dụng trong tình huống.

Ngày đặt lịch 30/05 không được lấy để chọn quy tắc thay cho mốc dịch vụ. Ngày nguồn sửa sai phát hành 04/06 cũng không phải ngày thực hiện dịch vụ và không được dùng để sửa lịch sử tiếp nhận nguồn.

Khi truy vấn quyết định cũ sau ngày 05/06, màn hình phải hiện được:

```text
Quyết định gốc: SIM-DEC-01
Mốc nghiệp vụ: 2032-06-02T09:00:00+07:00
Đánh giá lúc: 2032-06-02T09:05:00+07:00
Bản công bố / phiên bản: SIM-PUB-01 / SIM-RULE-01
Phân bổ mô phỏng: B 600; người bệnh 400 đvmp
Tình trạng rà soát: có nguồn sửa sai được công bố sau quyết định
```

Không hiển thị bản 02 như thể đó là phiên bản đã được dùng ngày 02/06.

### 8.3. Sau khi công bố bản sửa sai

Từ 12:00 ngày 05/06, hệ thống lập danh sách ứng viên chịu ảnh hưởng theo đúng phạm vi, khoảng hiệu lực và quan hệ thay thế. `SIM-ORD-01` là một ứng viên. Không quét rồi thay toàn bộ các lượt khám hoặc mọi người bệnh có cùng đơn vị mô phỏng.

Một lần đánh giá lại tạo `SIM-DEC-02`, liên kết `SIM-DEC-01`, dùng cùng bản chụp đầu vào và cùng mốc nghiệp vụ nhưng dùng `SIM-PUB-02 / SIM-RULE-02`:

| Thành phần | Quyết định gốc | Đề xuất mới | Chênh lệch mới trừ cũ |
|---|---:|---:|---:|
| Phần B trong mô hình | 600 | 650 | +50 |
| Phần người bệnh trong mô hình | 400 | 350 | -50 |
| Tổng giá trị dịch vụ | 1.000 | 1.000 | 0 |

Đây là **chênh lệch đề xuất phân bổ**, chưa phải tiền đã nhận hoặc khoản hoàn được phép thực hiện. Một thông báo sửa sai có hiệu lực quá khứ không đủ để tự động trừ tiền, thu thêm, hoàn tiền hoặc khẳng định nghĩa vụ của bên nào.

Hồ sơ rà soát cần cho người có quyền thấy nguồn cũ/mới, thời điểm nhận và công bố, mốc dịch vụ, chênh lệch, trạng thái đối chiếu của B và khoản người bệnh đã nộp trong mô phỏng. Nếu cùng hồ sơ bị đánh giá lại nhiều lần với cùng cặp quyết định và phiên bản, hệ thống không được tạo trùng yêu cầu điều chỉnh.

### 8.4. Hai nhánh xử lý không được cộng dồn

**Nhánh A: chấp thuận điều chỉnh trong mô phỏng.** Người có quyền phê duyệt hồ sơ rà soát; quyết định hiệu lực mới được liên kết với quyết định gốc. Các bút ghi điều chỉnh mô phỏng dẫn chiếu phê duyệt, không sửa số cũ tại chỗ. Khi đã ghi nhận điều chỉnh:

- Phần B chờ đối chiếu tăng từ 600 lên 650 đvmp; số đã nhận từ B vẫn là 0.
- Người bệnh đã nộp 400 đvmp, phần phân bổ mới là 350; chênh lệch 50 đvmp được ghi nhận chờ xử lý theo luồng riêng, **chưa coi là đã hoàn**.
- Tổng phân bổ vẫn là 1.000 đvmp. Số đã thu và trạng thái hoàn được trình bày riêng với số phân bổ.

Không thể suy ra tiền đã nhận tăng thêm 50 chỉ vì phần B tăng 50. Cũng không thể suy ra người bệnh đã nhận lại 50 khi chưa có sự kiện hoàn được phê duyệt và xác nhận.

**Nhánh B: giữ chờ làm rõ.** Nếu căn cứ thay thế hoặc dữ liệu dịch vụ còn mâu thuẫn, `SIM-DEC-02` tiếp tục là đề xuất. Quyết định hiệu lực và sổ vận hành hiện có không đổi; yêu cầu rà soát ghi rõ người phụ trách, điều cần xác minh và hạn xử lý nội bộ giả lập. Không biến trạng thái chờ thành kết luận từ chối quyền lợi.

### 8.5. Tiêu chí nghiệm thu của tình huống

- Có thể tái dựng `SIM-DEC-01` bằng bản công bố cũ sau khi bản 02 đã được công bố.
- Bản 02 chỉ thay thế bản 01 trong phạm vi đã được duyệt và không thay đổi thời điểm nhận nguồn thực tế.
- Đánh giá lại cùng dịch vụ giữ nguyên mốc 02/06 09:00, không lấy ngày 05/06 để thay mốc đó.
- Truy vấn đúng `01/07/2032 00:00+07:00` không chọn bản có `effectiveTo` bằng mốc này; nếu chưa có bản tiếp theo thì trả cần rà soát.
- Chênh lệch chỉ tạo hồ sơ rà soát, không tự tạo thu hoặc hoàn; người không có quyền không thể duyệt thay đổi.
- Tổng phân bổ của mỗi quyết định bằng 1.000 đvmp; các lần đánh giá và ghi nhận điều chỉnh không tạo bản sao trùng.

### 8.6. Giải thích thiết kế và bộ tiêu chí đầu ra

Bộ sản phẩm mẫu gồm bảng nguồn/phiên bản/công bố tại mục 8.1, bản hiển thị quyết định gốc tại mục 8.2, bảng chênh lệch tại mục 8.3 và hai kết quả xử lý thay thế nhau tại mục 8.4. Ba lựa chọn thiết kế quyết định khả năng kiểm chứng:

1. **Đóng băng bản công bố và đầu vào của quyết định:** Dù bản 02 ghi hiệu lực từ 01/06, bản công bố của ngày 02/06 vẫn chỉ dẫn đến bản 01. Nhờ vậy có thể giải thích quyết định cũ mà không giả vờ hệ thống đã biết nguồn đến ngày 05/06.
2. **Chọn theo từng dịch vụ và khóa phạm vi:** Giữ `SIM-ORD-01`, mốc 02/06 09:00 và phạm vi đã duyệt khi đánh giá lại. Thiết kế này tránh đổi toàn bộ lượt khám hoặc kéo quy tắc của cơ sở khác vào chỉ vì chúng cùng hồ sơ người bệnh.
3. **Tách quyết định, phê duyệt và sự kiện ghi nhận:** Đề xuất B/người bệnh 650/350 chỉ tạo hồ sơ rà soát; số đã nhận từ người bệnh 400, từ B 0 và số đã hoàn 0 vẫn độc lập. Tách như vậy ngăn một lần công bố cấu hình tạo ra thu/hoàn giả hoặc lặp điều chỉnh khi gửi lại yêu cầu.

| Mã | Given: dữ kiện trước thao tác | When: thao tác | Then: đầu ra phải quan sát được |
|---|---|---|---|
| AC-01 | `SIM-DEC-01` đã dùng `SIM-PUB-01`; bản 02 đã công bố sau đó | Kiểm tra nội bộ có quyền mở lịch sử | Hiện đúng bản 01 và phân bổ 600/400; hiển thị liên kết rà soát, không sửa nội dung quyết định gốc |
| AC-02 | `SIM-PUB-02` có quan hệ thay thế hợp lệ trong cùng phạm vi và khoảng | Đánh giá lại `SIM-ORD-01` | Tạo `SIM-DEC-02` liên kết bản gốc, đề xuất 650/350, chênh lệch +50/-50; mốc dịch vụ không đổi |
| AC-03 | Đã có đề xuất và hồ sơ rà soát cho cùng quyết định gốc, phiên bản đích và bản chụp đầu vào | Gửi lại yêu cầu không đổi đầu vào | Trả lại hồ sơ hiện có, không nhân đôi yêu cầu điều chỉnh hoặc bất kỳ sự kiện thu/hoàn nào |
| AC-04 | Nhánh A được phê duyệt và đã ghi nhận điều chỉnh mô phỏng, chưa có sự kiện hoàn | Xem bảng vận hành | B chờ đối chiếu 650, đã nhận từ B 0; người bệnh đã nộp 400, phân bổ 350, chênh lệch 50 chờ xử lý và đã hoàn 0 đvmp |
| AC-05 | Mốc dịch vụ đúng `01/07/2032 00:00+07:00`, chưa công bố bản tháng 7 | Yêu cầu đánh giá | Trả `REVIEW_NO_VERSION`, không dùng lại bản tháng 6 và không gán nhãn từ chối quyền lợi |
| AC-06 | Người xử lý dịch vụ không có quyền phê duyệt; nguồn thay thế còn mâu thuẫn | Người đó thử duyệt ngoại lệ | Chặn thao tác, ghi sự kiện theo quyền; nhánh B giữ đề xuất chờ, quyết định hiệu lực và số đã ghi nhận không đổi |

## 9. Ngoại lệ và quyền ghi đè phải có giới hạn

“Ghi đè” trong bài là **quyết định xử lý hành chính có phê duyệt**, không phải quyền sửa nguồn, sửa lịch sử hoặc tạo ra quyền lợi thực tế. Không cho nhập một số mới rồi che đi kết quả của hệ thống.

Một yêu cầu ngoại lệ tối thiểu gồm:

1. Đối tượng và quyết định bị tác động; kết quả hệ thống trước ngoại lệ.
2. Lý do có cấu trúc và mô tả cụ thể; bằng chứng được phép sử dụng.
3. Phạm vi giới hạn: một chỉ định hoặc danh sách đã xác định, không mặc định toàn bộ hồ sơ.
4. Người đề nghị, người phê duyệt độc lập theo phân quyền, thời điểm và căn cứ thẩm quyền.
5. Kết quả cho phép, thời hạn rà soát lại nếu có, và liên kết đến các điều chỉnh riêng.
6. Dấu vết trước/sau, quan hệ với quyết định gốc và khả năng phát hiện thao tác lặp.

Nếu phải áp dụng khác cách chọn phiên bản thông thường, ngoại lệ phải lộ rõ trên bản ghi và hàng đợi rà soát. Không thay `ruleVersionId` trong quyết định gốc để làm như hệ thống chưa từng trả kết quả khác. Nếu không có thẩm quyền hoặc chưa đủ căn cứ, giữ trạng thái rà soát; không dùng cơ chế ghi đè làm lối thoát cho một cấu hình bị lỗi.

| Vai trò giả lập | Được làm | Không được tự làm |
|---|---|---|
| Tiếp nhận nguồn | Ghi nguồn đến và chuyển kiểm tra | Tự xác nhận rồi công bố quy tắc |
| Chuyên trách cấu hình | Trích xuất, tạo bản nháp, chạy ca kiểm thử bằng dữ liệu giả lập | Phê duyệt bản mình soạn nếu cơ chế yêu cầu tách vai trò |
| Người phê duyệt | Duyệt phạm vi, hiệu lực, quan hệ thay thế theo quyền | Xóa dấu vết nguồn hoặc lùi thời điểm tiếp nhận |
| Nhân viên xử lý dịch vụ | Xem kết quả và gửi yêu cầu rà soát trong phạm vi được giao | Sửa bảng quy tắc hay lịch sử quyết định |
| Nhân viên đối chiếu | Xem phần phân bổ và trạng thái thu liên quan đến công việc | Xem toàn bộ dữ liệu y tế không cần thiết |
| Kiểm tra nội bộ | Truy xuất lịch sử và bằng chứng theo quyền | Sửa sự kiện để làm báo cáo khớp |

Việc kiểm tra quyền phải thực hiện ở thao tác xem, xuất, duyệt và thay đổi, không chỉ ẩn nút trên màn hình. Nhật ký chỉ ghi dữ liệu tối thiểu cần truy vết, không sao chép nội dung kết quả y tế vào mô tả lỗi cấu hình.

Đối với nhật ký thay đổi cấu hình và truy cập, [FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html) là tài liệu tham khảo về sự kiện, tác nhân, thời điểm và kết quả thao tác. Phần này bổ trợ dấu vết nguồn gốc, không thay thế hồ sơ phê duyệt ngoại lệ hoặc sổ ghi nhận thu/hoàn mô phỏng.

## 10. Bốn biến cố liên quan cần kiểm chứng

Các nhánh dưới đây là ca kiểm thử độc lập, không cộng các giá trị của chúng vào tình huống phân bổ ở mục 8.

| Biến cố giả lập | Điều phải giữ đúng về phiên bản | Dấu vết và kết quả mong đợi |
|---|---|---|
| Hai lịch hẹn trùng khung giờ cho cùng người `SIM-PAT-X` | Hai lịch hẹn không tạo ra hai quyết định phân bổ cho một dịch vụ; ngày đặt lịch không lấn át mốc nghiệp vụ đã duyệt | Hàng đợi xử lý trùng dẫn chiếu hai lịch; chỉ dịch vụ hợp lệ đi đến bước đánh giá, thao tác lặp không nhân đôi bản ghi |
| Gộp `SIM-PAT-X` và `SIM-PAT-Y` sau khi người có quyền xác nhận trùng | Gộp định danh không chọn lại phiên bản hoặc xóa quyết định cũ | Giữ quan hệ mã cũ/mã đích, phê duyệt gộp và nguồn gốc quyết định; không công khai thêm dữ liệu cho vai trò chưa được cấp quyền |
| Hủy một dịch vụ đã ghi nhận thu mô phỏng | Việc đảo/điều chỉnh phải đối chiếu quyết định hiệu lực và các điều chỉnh đã duyệt của chính dịch vụ, không tính lại theo bản mới nhất một cách mù quáng | Trạng thái hủy, yêu cầu hoàn và sự kiện xác nhận hoàn tách riêng; tổng hoàn không bị nhân đôi khi gửi lại yêu cầu |
| Sửa kết quả từ `SIM-RES-v1` sang `SIM-RES-v2` | Sửa nội dung kết quả không tự đổi mốc dịch vụ, quy tắc hoặc phân bổ | Giữ liên kết phiên bản kết quả và người duyệt; nếu có thay đổi hành chính thật sự ảnh hưởng đầu vào thì mở một yêu cầu rà soát riêng, không diễn giải lâm sàng |

Những ca này giúp phát hiện một thiết kế sai phổ biến: coi mọi thay đổi của hồ sơ là tín hiệu “tính lại theo cấu hình hôm nay”. Mỗi loại thay đổi cần xác định rõ nó có ảnh hưởng đầu vào của quyết định hay chỉ ảnh hưởng liên kết, trình bày hoặc trạng thái vận hành.

## Lỗi thường gặp và cách sửa

| Sai sót | Hậu quả vận hành | Cách kiểm soát |
|---|---|---|
| Dùng bản có `updatedAt` mới nhất | Chọn bản chưa đến hiệu lực, sai phạm vi hoặc chưa duyệt | Chọn theo bản công bố, phạm vi, mốc nghiệp vụ và quan hệ thay thế |
| Chỉ lưu ngày bắt đầu | Không xác định được biên hoặc khoảng hổng | Lưu khoảng hiệu lực có quy ước rõ; kiểm thử hai phía và đúng tại biên |
| Nguồn chỉ là liên kết động | Không chứng minh được nội dung đã được duyệt | Lưu bản chụp có kiểm soát, dấu kiểm tra toàn vẹn và mục trích dẫn |
| Sửa bản đã công bố tại chỗ | Quyết định cũ thay nghĩa khi tra cứu lại | Tạo phiên bản và bản công bố mới; giữ lịch sử bất biến |
| Tự dùng bản cũ đã hết hiệu lực khi nguồn mới còn chờ | Che giấu khoảng hổng hoặc xung đột | Trả đúng mã cần rà soát; ghi trách nhiệm xử lý; bản cũ còn đủ điều kiện chỉ được chọn theo bản công bố và khoảng hiệu lực đã duyệt |
| Dùng ngày lập bảng kê cho mọi dịch vụ | Dịch vụ qua mốc hiệu lực bị chuyển sang bản khác | Định nghĩa và lưu `anchorType`, mốc cùng nguồn mốc cho từng phạm vi |
| Công bố sửa sai rồi tự sửa số đã thu | Nhầm đề xuất phân bổ với giao dịch | Tách đánh giá lại, phê duyệt và ghi nhận điều chỉnh/hoàn |
| Cho một người sửa, duyệt và xóa nhật ký | Không có căn cứ kiểm soát ngoại lệ | Tách quyền phù hợp, ghi sự kiện bổ sung thay vì xóa lịch sử |
| Thấy chọn được phiên bản là thông báo “được bảo hiểm” | Đánh đồng kiểm tra cấu hình với xác nhận quyền lợi thật | Dùng nhãn kết quả đúng phạm vi và chuyển công việc xác minh liên quan cho vai trò có thẩm quyền |

## Bài thực hành

Bốn bài dưới đây là bốn yêu cầu độc lập. Chỉ dùng dữ liệu giả lập được nêu trong từng bài, không cộng số hoặc mang trạng thái xử lý từ bài trước sang bài sau. Mọi thời điểm đều có múi giờ `+07:00`; đơn vị là đvmp, không phải giao dịch thật.

### Bài 1: Kiểm thử hiệu lực

Đầu vào: Cùng phạm vi `SIM-B|SIM-P|SIM-CS-A|SIM-G1|SERVICE_RECORDED_AT`, bản 01 và bản 02 đều ghi khoảng `[01/06/2032 00:00, 01/07/2032 00:00)`. Bản 01 thuộc `SIM-PUB-01` công bố 25/05; `SIM-PUB-02` công bố lúc `05/06/2032 12:00` thay thế rõ bản 01 bằng bản 02. Không có bản tháng 7. Thời điểm đánh giá mới là `06/06/2032 08:00`; ba dịch vụ có mốc lần lượt `01/06/2032 00:00`, `30/06/2032 23:59:59`, `01/07/2032 00:00`.

Đầu ra: Lập bảng ba dòng gồm mốc, bản công bố, phiên bản hoặc mã rà soát và lý do biên thời gian. Giải thích vì sao không dùng ngày đánh giá để thay mốc dịch vụ.

### Bài 2: Nguồn đến nhưng chưa xác nhận

Đầu vào: Một nguồn `SIM-SRC-X` nhận lúc `05/06/2032 09:00`, đề nghị phân bổ B/người bệnh là 700/300 cho dịch vụ 1.000, thuộc phạm vi `SIM-B|SIM-P|SIM-CS-A|SIM-G1|SERVICE_RECORDED_AT`. Nguồn chưa xác minh, chưa phê duyệt và chưa công bố; dữ kiện không cho biết ngày phát hành hay khoảng hiệu lực.

Đầu ra: Mô tả vị trí/trạng thái của nguồn trong hàng đợi, một bản ghi tiếp nhận gồm ít nhất sáu trường và điều kiện để chuyển bước. Giải thích vì sao không được đưa 700/300 vào tập phiên bản phục vụ hoặc tự điền các mốc còn thiếu.

### Bài 3: Rà soát chênh lệch và tiền đã nhận

Đầu vào: Một dịch vụ giá trị 1.000 có `SIM-DEC-01` phân bổ B/người bệnh 600/400. Đã nhận từ người bệnh 400, từ B 0; B đang chờ đối chiếu 600; đã hoàn 0. `SIM-PUB-02` vừa công bố đề xuất mới 650/350, chưa ai phê duyệt điều chỉnh. Sau đó xét riêng khả năng nhánh A được phê duyệt và ghi nhận điều chỉnh, nhưng vẫn chưa có sự kiện nhận thêm hoặc hoàn.

Đầu ra: Lập bảng tách phân bổ gốc, đề xuất mới, chênh lệch, số đã nhận mỗi bên, B chờ đối chiếu và phần người bệnh chờ xử lý. Phân biệt thời điểm chỉ mới công bố với thời điểm đã ghi nhận nhánh A; chỉ ra ba trường không được tự đổi khi công bố `SIM-PUB-02`.

### Bài 4: Thiết kế dấu vết ngoại lệ

Đầu vào: `SIM-DEC-01` tạo ngày 02/06/2032 bằng `SIM-PUB-01 / SIM-RULE-01`, nguồn `SIM-SRC-01`. Nguồn sửa sai `SIM-SRC-02` được nhận ngày 05/06/2032; bản 02 đã được duyệt và công bố qua `SIM-PUB-02` ngày 05/06/2032, thay thế trong cùng phạm vi `SIM-B|SIM-P|SIM-CS-A|SIM-G1|SERVICE_RECORDED_AT` và khoảng `[01/06/2032 00:00, 01/07/2032 00:00)`. Một nhân viên chỉ có quyền đề nghị rà soát muốn sửa trực tiếp `SIM-DEC-01` thành “đã dùng bản 02” để báo cáo chỉ còn một dòng. Người phê duyệt độc lập mới có quyền quyết định điều chỉnh; chưa có thao tác điều chỉnh nào được duyệt.

Đầu ra: Vẽ sơ đồ nguồn → phiên bản → bản công bố → quyết định gốc → yêu cầu rà soát → quyết định mới, có nhánh riêng cho nguồn/bản công bố mới. Nêu quyền của hai vai trò, dữ liệu ngoại lệ phải giữ và cách xử lý nếu đề nghị được gửi lại; không thiết kế lại báo cáo bằng cách xóa lịch sử.

<details>
<summary>Đáp án gợi ý Bài thực hành</summary>

### Bài 1

| Mốc dịch vụ | Bản công bố để đánh giá mới | Kết quả | Giải thích |
|---|---|---|---|
| 01/06/2032 00:00 | `SIM-PUB-02` | `SIM-RULE-02` | Tính đầu khoảng; bản 02 đã thay thế rõ bản 01 ở thời điểm đánh giá mới |
| 30/06/2032 23:59:59 | `SIM-PUB-02` | `SIM-RULE-02` | Chưa đến cuối khoảng, còn thuộc hiệu lực mô phỏng |
| 01/07/2032 00:00 | `SIM-PUB-02` | `REVIEW_NO_VERSION` | Không tính cuối khoảng và chưa có bản tháng 7 |

Ngày đánh giá quyết định hệ thống được dùng thông tin đã công bố nào; mốc dịch vụ quyết định so vào khoảng hiệu lực nào. Đổi mốc dịch vụ thành ngày đánh giá sẽ làm sai câu hỏi nghiệp vụ. Đây là đánh giá mới; tái dựng một quyết định cũ vẫn dùng bản công bố đã lưu trên quyết định đó.

### Bài 2

Nguồn nằm ở hàng đợi tiếp nhận/chờ xác minh; cấu hình trích xuất nếu có chỉ ở dạng nháp, không phải bản phục vụ. Mẫu tiếp nhận có: `sourceRef=SIM-SRC-X`; `receivedAt=2032-06-05T09:00:00+07:00`; phạm vi đề nghị như đầu vào; tham chiếu bản chụp kiểm soát; mục trích 700/300; kênh nhận và người tiếp nhận theo dữ kiện thực có; `verificationStatus=PENDING`; ngày phát hành và khoảng hiệu lực ghi “chưa có dữ kiện”, không gán giờ nhận thay thế. Không bịa giá trị kênh hoặc người tiếp nhận khi đề chưa cung cấp.

Chỉ chuyển tiếp khi xác minh nguồn/phạm vi, làm rõ hiệu lực và mốc nghiệp vụ, kiểm thử lựa chọn/biên, phê duyệt rồi công bố theo vai trò. Chưa đủ các bước đó thì 700/300 vẫn là nội dung đề nghị, không phải quy tắc được phép sử dụng.

### Bài 3

| Chỉ tiêu | Gốc | Chỉ mới công bố đề xuất | Nhánh A đã duyệt và ghi nhận điều chỉnh |
|---|---:|---:|---:|
| Phân bổ hiệu lực B / người bệnh | 600 / 400 | 600 / 400 | 650 / 350 |
| Đề xuất mới B / người bệnh | Chưa có | 650 / 350 | 650 / 350, đã được chấp thuận |
| Chênh lệch mới trừ gốc B / người bệnh | 0 / 0 | +50 / -50, đề xuất | +50 / -50, đã ghi nhận điều chỉnh |
| Đã nhận từ B / người bệnh | 0 / 400 | 0 / 400 | 0 / 400 |
| B chờ đối chiếu | 600 | 600 | 650 |
| Chênh lệch người bệnh chờ xử lý | Chưa mở | Đề xuất 50, chưa được duyệt | 50 chờ luồng xử lý riêng |
| Đã hoàn | 0 | 0 | 0 |

Ba trường không tự đổi khi công bố là số đã nhận từ B, số đã nhận từ người bệnh và số đã hoàn; chúng chỉ đổi theo sự kiện được phép tương ứng, không theo chênh lệch quy tắc. Phân bổ hiệu lực và B chờ đối chiếu cũng chưa đổi ở giai đoạn chỉ mới công bố. Tổng phân bổ ở cả quyết định gốc và quyết định được duyệt mới đều là 1.000; không cộng hai quyết định thành 2.000.

### Bài 4

```mermaid
flowchart LR
    S1["SIM-SRC-01"] --> V1["SIM-RULE-01"]
    V1 --> P1["SIM-PUB-01"]
    P1 --> D1["SIM-DEC-01 bất biến"]
    D1 --> R["Hồ sơ rà soát có khóa chống trùng"]
    S2["SIM-SRC-02 nhận ngày 05/06"] --> V2["SIM-RULE-02 được duyệt"]
    V2 --> P2["SIM-PUB-02"]
    P2 --> R
    R --> D2["Quyết định mới dạng đề xuất"]
    D2 --> A["Người có quyền xét duyệt điều chỉnh"]
    A -->|Chấp thuận| L["Ghi nhận điều chỉnh riêng"]
    A -->|Chưa đủ căn cứ| W["Giữ chờ và giữ nguyên quyết định hiệu lực"]
```

Người đề nghị được tạo/xem yêu cầu trong phạm vi công việc, không sửa quyết định, nguồn hoặc tự duyệt. Người phê duyệt độc lập được chấp thuận hoặc giữ chờ theo thẩm quyền, không lùi thời điểm nguồn đến hay xóa lịch sử. Hồ sơ phải giữ quyết định gốc, đầu vào/mốc dịch vụ, nguồn cũ/mới, bản công bố, lý do, phạm vi ngoại lệ, người đề nghị/duyệt, thời điểm và trạng thái xử lý. Quyết định mới dẫn chiếu quyết định gốc, không chiếm mã của nó. Khóa chống trùng gắn quyết định gốc, phiên bản đích và bản chụp đầu vào; gửi lại cùng nội dung trả hồ sơ cũ. Báo cáo có thể gom một dòng tóm tắt trạng thái hiện tại kèm đường xem lịch sử theo quyền, thay vì làm sai lịch sử để bớt dòng.

</details>

## Câu hỏi tự kiểm tra

1. “Nguồn đã xác nhận” khác gì “quyền lợi của người bệnh đã được xác nhận”?
2. Một bản đã phê duyệt nhưng chưa đến khoảng hiệu lực có thể được chọn cho mọi dịch vụ hôm nay không?
3. Vì sao cần giữ cả `publishedAt` lẫn `effectiveFrom`?
4. Hai bản cùng khoảng hiệu lực trong kho lịch sử khi nào không gây nhập nhằng cho việc chọn bản?
5. Khi nguồn sửa sai đến muộn, cần tạo mới những đối tượng nào thay vì ghi đè quyết định cũ?
6. Chênh lệch phân bổ -50 ở phần người bệnh có chứng minh đã hoàn 50 không? Cần kiểm tra sự kiện nào?
7. Gộp hồ sơ và sửa kết quả có mặc nhiên đổi phiên bản quy tắc không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra</summary>

1. “Nguồn đã xác nhận” là kết quả kiểm tra nguồn và phạm vi của đầu vào quy tắc. Nó không kiểm tra đầy đủ các điều kiện của một hồ sơ cụ thể, nên không thể được dùng làm thông báo xác nhận quyền lợi thực tế.
2. Không. Cần so đúng mốc nghiệp vụ với khoảng hiệu lực và kiểm tra bản công bố/phạm vi; phê duyệt trước không làm một bản tương lai áp dụng cho mọi dịch vụ hôm nay. Một đánh giá cho dịch vụ tương lai phải được phân loại đúng mục đích, không lẫn với quyết định hiện tại.
3. `publishedAt` cho biết thông tin bắt đầu được hệ thống cho phép sử dụng; `effectiveFrom` cho biết đầu khoảng nghiệp vụ mà quy tắc mô tả. Tách hai mốc mới giải thích được nguồn đến muộn và tái dựng quá khứ mà không lùi giờ công bố.
4. Khi truy vấn xác định rõ bản công bố, phạm vi và mốc nghiệp vụ, đồng thời quan hệ thay thế đã phê duyệt khiến tập được phép chọn còn đúng một bản. Việc cùng tồn tại trong kho lịch sử không đồng nghĩa cùng cạnh tranh trong một bản công bố; nếu vẫn cạnh tranh thì chuyển `REVIEW_CONFLICT`.
5. Ghi nhận nguồn mới, tạo phiên bản quy tắc và bản công bố mới sau kiểm soát, rồi tạo hồ sơ rà soát có phạm vi và quyết định đánh giá lại liên kết bản gốc. Chỉ sau phê duyệt thích hợp mới có ghi nhận điều chỉnh riêng; không sửa bản cũ để giả lập rằng nguồn mới đã được biết từ trước.
6. Không. -50 chỉ mô tả phần phân bổ đề xuất giảm. Muốn nói đã hoàn phải có sự kiện hoàn được phép và xác nhận kết quả tương ứng, liên kết đúng dịch vụ và phê duyệt; yêu cầu hoàn hoặc phê duyệt đơn lẻ chưa chứng minh đã hoàn.
7. Không. Gộp hồ sơ đổi liên kết định danh có kiểm soát; sửa kết quả tạo dòng phiên bản kết quả. Chỉ khi có thay đổi hành chính được xác minh thật sự ảnh hưởng đầu vào của quyết định mới mở luồng rà soát riêng; cả hai thao tác đều không tự chọn lại bản mới nhất hoặc xóa quyết định cũ.

</details>

## Checklist trước khi xuất bản

- [ ] Tách hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả, quyết định và ghi nhận thu/hoàn.
- [ ] Nêu rõ khóa phạm vi và mốc nghiệp vụ đã được phê duyệt trong tình huống.
- [ ] Lưu nguồn xác nhận, mục trích, thời điểm nhận/xác minh/phê duyệt/công bố và bản chụp có kiểm soát.
- [ ] Định nghĩa khoảng hiệu lực, biên thời gian, múi giờ và xử lý mốc chưa đủ rõ.
- [ ] Tái dựng được quyết định cũ theo bản công bố và đầu vào tại thời điểm cũ.
- [ ] Bản sửa sai tạo phiên bản mới, quan hệ thay thế và danh sách ảnh hưởng có phạm vi.
- [ ] Không có hoặc nhiều phiên bản thì chuyển rà soát, không tự suy ra kết luận quyền lợi.
- [ ] Ngoại lệ có thẩm quyền, lý do, bằng chứng và quan hệ trước/sau; không xóa quyết định gốc.
- [ ] Phân biệt đề xuất phân bổ, khoản đã nhận, khoản đang chờ đối chiếu và khoản đã hoàn.
- [ ] Kiểm thử trùng lịch, gộp hồ sơ, hủy dịch vụ đã thu và sửa kết quả mà không làm mất dấu vết phiên bản.

**Điểm chốt:** Một quy tắc quản trị tốt không chỉ cho biết hệ thống đang dùng gì. Nó còn giải thích được vì sao đã dùng một bản trong quá khứ, căn cứ nào dẫn đến bản mới, ai cho phép xử lý khác đi và những khoản nào vẫn đang chờ rà soát. Không bước nào trong chuỗi đó tự tạo ra quyền lợi bảo hiểm thực tế.

## Tài liệu tham khảo

Các nguồn sau được dùng để tra cứu mô hình dữ liệu và khả năng truy vết, không phải để suy ra chính sách bảo hiểm thật. Các mã `SIM-*`, luồng phê duyệt, quy tắc chọn phiên bản và con số trong bài là thiết kế học tập, không được các tài liệu này xác nhận. Tham khảo bản FHIR R4 cố định v4.0.1; không coi đây là tuyên bố về phiên bản mới nhất của FHIR.

1. [HL7 FHIR R4 — PlanDefinition](https://hl7.org/fhir/R4/plandefinition.html): Tra cứu siêu dữ liệu phiên bản nghiệp vụ, ngày phê duyệt/rà soát, khoảng dự kiến sử dụng và tài liệu liên quan của một định nghĩa quy trình; không coi đây là đặc tả quyền lợi bảo hiểm hoặc ánh xạ trực tiếp của khoảng nửa mở trong bài.
2. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu tác nhân, hoạt động, thực thể nguồn và tham chiếu phiên bản để giải thích một bản ghi được tạo hoặc sửa như thế nào, bổ trợ thiết kế bằng chứng của quyết định.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cứu nhật ký sự kiện, thời điểm, tác nhân và kết quả thao tác, gồm thay đổi cấu hình và kiểm soát truy cập; phân biệt nhật ký thao tác với nguồn gốc dữ liệu và sổ thu/hoàn.
