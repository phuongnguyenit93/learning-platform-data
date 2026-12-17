# Khóa bảng kê trước quyết toán và kiểm soát mở lại

> **Trọng tâm bài học:** Khóa bảng kê là xác nhận một ảnh chụp có phiên bản của dòng phí, căn cứ nguồn và phần từng bên chịu trong phạm vi xác định. **Nguyên tắc cốt lõi:** Mở lại chỉ cấp quyền thay đổi có giới hạn để tạo bản kế tiếp được kiểm tra độc lập; luôn giữ nguyên bản đã khóa và tách thay đổi nghĩa vụ khỏi khoản tiền đã thu.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định chính xác bảng kê nào, lượt khám nào, tập dòng phí nào được khóa.
- Phân biệt khóa nội dung viện phí với cập nhật dữ liệu thu tiền và trạng thái đối chiếu.
- Đặc tả điều kiện khóa, hồ sơ xin mở lại, phân quyền và lịch sử phiên bản.
- Tính chênh lệch tổng phí và trách nhiệm từng bên khi một dịch vụ bị hủy sau khi đã ghi nhận khoản thu giả lập.
- Mô tả các nhánh dữ liệu đến muộn, sửa kết quả và gộp hồ sơ trùng mà không làm sai lịch sử viện phí.

## 1. Bối cảnh và phạm vi của việc khóa bảng kê

Trong vận hành viện phí, các bộ phận có thể cùng nhìn một lượt khám nhưng sử dụng những phiên bản dữ liệu khác nhau: nơi thực hiện dịch vụ vừa sửa trạng thái, bộ phận viện phí đã tính tiền, bộ phận đối chiếu đang xem phân bổ theo bên chịu phí. Nếu bảng kê còn thay đổi âm thầm khi đang đối chiếu, con số được xác nhận không còn là con số mà các bên đang sử dụng.

**Khóa bảng kê** trong bài này là tạo và xác nhận một phiên bản bất biến của tập dòng phí, căn cứ nguồn, quy tắc tính và phân bổ trách nhiệm cho một phạm vi xác định. Mọi sửa đổi có tác động tới nội dung đã khóa phải đi qua yêu cầu thay đổi có thẩm quyền, tạo phiên bản kế tiếp và giữ nguyên bản cũ.

Toàn bộ mã, giá, số tiền, tỷ lệ phân bổ và vai trò dưới đây là **giả lập cho phân tích nghiệp vụ**. Bài không quy định chính sách bảo hiểm, hóa đơn hay kế toán áp dụng thực tế; không hướng dẫn nộp hồ sơ yêu cầu chi trả, khiếu nại, thanh toán hoặc hoàn tiền. Các trạng thái “sẵn sàng” chỉ dùng cho đối chiếu nội bộ mô phỏng. Không có nội dung chẩn đoán hay điều trị, tư vấn tài chính hoặc pháp lý.

## 2. Khóa đúng đối tượng, không khóa nhầm toàn bộ hành trình

### 2.1. Phân biệt các thực thể

| Thực thể | Ý nghĩa trong quy trình | Quan hệ với bảng kê được khóa |
|---|---|---|
| Hồ sơ người bệnh | Định danh người nhận dịch vụ và liên kết lịch sử | Bảng kê giữ tham chiếu định danh đã dùng; thay đổi liên kết hồ sơ phải có dấu vết |
| Lịch hẹn | Dự kiến thời điểm, nơi tiếp nhận | Hai lịch hẹn giống nhau không tự tạo hai dòng phí hoặc chứng minh một dòng phí bị trùng |
| Lượt khám | Lần tương tác vận hành cụ thể tại cơ sở | Là một căn cứ xác định phạm vi bảng kê; không đồng nhất với hồ sơ người bệnh |
| Chỉ định/yêu cầu dịch vụ | Yêu cầu thực hiện một hoạt động dịch vụ | Cung cấp mã nguồn, trạng thái và căn cứ kiểm tra điều kiện ghi phí |
| Ghi nhận thực hiện | Bằng chứng vận hành về việc cung ứng dịch vụ | Là căn cứ theo quy tắc giả lập để xác định dòng phí đủ điều kiện |
| Kết quả | Đối tượng thông tin do quy trình trả kết quả quản lý | Có phiên bản riêng; sửa kết quả không mặc nhiên là làm thêm dịch vụ hoặc thay đổi tiền |
| Dòng phí | Đơn vị ghi nhận phí gắn với nguồn, số lượng, đơn vị tính | Được chụp vào phiên bản bảng kê cùng các căn cứ tính tiền |
| Bảng kê | Tập dòng phí và tổng hợp theo phạm vi đã chọn | Là đối tượng được khóa nội dung trong bài |
| Sổ khoản thu giả lập | Ghi nhận độc lập tiền đã thu/đã điều chỉnh theo từng bên | Được tham chiếu theo phiên bản khi đối chiếu; không được viết lại khi đổi bảng kê |
| Hồ sơ đối chiếu nội bộ | Kết quả kiểm tra bảng kê với các nguồn và sổ giả lập | Phải chỉ rõ phiên bản bảng kê và phiên bản sổ đã dùng |

HL7 FHIR R4 mô tả `Account` là đầu mối liên kết các khoản phí và thông tin trách nhiệm của các bên, còn cách tính số dư và phân bổ nằm trong hệ thống viện phí. Vì vậy, không nên coi chỉ một trạng thái tài khoản là đủ biểu diễn việc khóa bảng kê. [Tham khảo Account của HL7](https://hl7.org/fhir/R4/account.html).

### 2.2. Phạm vi khóa phải được ghi thành dữ liệu

Ví dụ một phạm vi khóa hợp lệ trong mô hình học tập:

```text
statement_id: BK-SIM-011
account_ref: TK-SIM-011
encounter_ref: LK-SIM-011
patient_ref_at_freeze: NB-SIM-011
scope: toàn bộ dòng phí đủ điều kiện của LK-SIM-011 tại cơ sở CS-SIM-A
currency: VND
version: 1
price_rule_version: GIA-SIM-04
allocation_rule_version: PB-SIM-02
```

Phạm vi cần xác định rõ có bao gồm những lượt khám khác hoặc đợt phục vụ kéo dài hay không. Nếu một bảng kê bao gồm nhiều lượt, phải liệt kê tập tham chiếu; không suy ra “cùng người bệnh thì chung bảng kê”. Một dòng nguồn không được xuất hiện hai lần trong cùng phạm vi hiệu lực vì được đọc từ hai màn hình khác nhau.

Khóa bảng kê không khóa quyền cập nhật kết quả của bộ phận chuyên trách, không đóng mọi lượt khám, không xác nhận đã nhận đủ tiền và không xác nhận bên bảo hiểm thực tế đã chấp thuận số tiền phân bổ. Các đối tượng đó có vòng đời và thẩm quyền riêng.

### 2.3. Ba lớp trạng thái cần tách

1. **Nội dung bảng kê:** bản nháp hay bản đã khóa; bản nào đang được chọn sử dụng.
2. **Yêu cầu thay đổi:** đang xin duyệt, được duyệt, bị từ chối, hết hạn hay đã hoàn tất.
3. **Tình trạng đối chiếu:** chưa kiểm tra, đang có ảnh hưởng cần rà soát hoặc sẵn sàng theo bộ điều kiện mô phỏng.

Ví dụ `BK-SIM-011/v1` vẫn là bản đã khóa khi yêu cầu mở lại đang chờ duyệt. Tuy nhiên, tình trạng đối chiếu phải thể hiện có vấn đề chưa giải quyết. Không nên mở khóa nội dung ngay lúc nhân viên nhấn “Gửi yêu cầu”.

## 3. Bộ điều kiện trước khi khóa

### 3.1. Kiểm tra dữ liệu vận hành

| Nhóm kiểm tra | Câu hỏi phải trả lời | Cách xử lý khi chưa đạt |
|---|---|---|
| Đúng phạm vi | Các dòng đều thuộc đúng cơ sở, tài khoản và tập lượt khám đã chọn? | Dừng khóa; hiển thị các dòng sai phạm vi cho người có quyền xử lý |
| Trạng thái nguồn | Trạng thái thực hiện và ghi phí có phù hợp quy tắc đang áp dụng? | Đưa vào danh sách cần xác minh, không tự đoán dịch vụ đã hoàn tất |
| Hủy/điều chỉnh | Có yêu cầu hủy hoặc thay đổi đang được thẩm tra? | Đánh dấu chặn cho các ảnh hưởng chưa giải quyết |
| Trùng lặp | Có lặp cùng sự kiện nguồn trong phạm vi hiệu lực? | Phân biệt bản tin lặp với hai lần thực hiện hợp lệ trước khi xử lý |
| Định danh | Có tranh chấp liên kết hồ sơ trùng làm chưa rõ chủ thể chịu phí? | Chờ quy trình xác minh định danh có thẩm quyền |
| Dữ liệu đến muộn | Các nguồn bắt buộc đã xác nhận mốc đồng bộ chưa? | Không dùng việc “không thấy thêm dòng” làm bằng chứng đã đủ dữ liệu |
| Kết quả liên quan | Có sửa đổi kết quả làm phát sinh yêu cầu rà soát dòng phí? | Kiểm tra tác động nghiệp vụ; không đọc hoặc suy diễn nội dung chuyên môn |

Trong mô hình này, chỉ những dòng đạt điều kiện ghi phí của bộ quy tắc giả lập mới được đưa vào bảng kê khóa. Việc đã có chỉ định hoặc đã có kế hoạch thực hiện chưa đủ để kết luận được tính phí. FHIR `ChargeItem` phân biệt dữ liệu cung ứng dùng làm cơ sở tính phí với giao dịch tài chính thực tế; hệ thống viện phí phải đánh giá các quy tắc liên quan. [Tham khảo ChargeItem của HL7](https://hl7.org/fhir/R4/chargeitem.html).

### 3.2. Kiểm tra số tiền và trách nhiệm từng bên

Trước khi khóa phải xác định:

- Số lượng, đơn vị tính, giá, phiên bản danh mục và quy tắc làm tròn của từng dòng.
- Các dòng điều chỉnh đã được duyệt và liên kết tới dòng gốc.
- Tổng dòng bằng tổng bảng kê tại cùng đơn vị tiền.
- Tổng phần từng bên chịu bằng tổng phí ròng. Một khoản chưa phân định phải hiển thị là chưa phân định và chặn khóa trong mô hình học tập này, không tự chuyển cho người bệnh.
- Phân bổ bảo hiểm là kết quả theo dữ liệu giả lập đã chọn; không được hiển thị như xác nhận chi trả thực tế.
- Khoản thu được tham chiếu từ sổ độc lập, có bên đã nộp và phiên bản nguồn. Khoản đã thu khác với phần phải chịu.

Chính sách làm tròn được gắn phiên bản. Nếu có phần chênh làm tròn, phải giải thích dòng hoặc cách phân bổ đã được cấu hình, không tự thêm một số để ép tổng khớp.

### 3.3. Kiểm tra mốc dữ liệu và xác nhận khóa

Mỗi nguồn có thể có thời điểm nghiệp vụ và thời điểm hệ thống nhận dữ liệu khác nhau. Một bản tin nhận sau mốc chốt vẫn có thể mô tả hoạt động trước mốc chốt. Do đó, lưu cả:

- `business_cutoff`: ranh giới nghiệp vụ của phạm vi bảng kê.
- `captured_at`: thời điểm chụp bản dữ liệu để khóa.
- `source_manifest`: danh sách nguồn, mã đối tượng và phiên bản đã được sử dụng.
- `source_checkpoint`: mốc đồng bộ hoặc xác nhận đầy đủ của các nguồn bắt buộc.

Người xác nhận khóa xem được bản tổng hợp, các ngoại lệ đã xử lý và căn cứ nguồn trong phạm vi quyền của họ. Chỉ khi dữ liệu không đổi so với bộ đã được kiểm tra, việc khóa mới thành công. Nếu nguồn thay đổi giữa lúc xem và lúc xác nhận, phải kiểm tra lại phần ảnh hưởng; không khóa một bản khác với bản người dùng vừa duyệt.

## 4. Mô hình phiên bản và trạng thái đề xuất

Các tên trạng thái sau là **mô hình nội bộ cho bài học**, không phải bộ trạng thái chuẩn bắt buộc của HL7 FHIR hoặc quy định pháp luật.

### 4.1. Nội dung phiên bản

| Trạng thái nội dung | Ý nghĩa | Được sửa những gì? |
|---|---|---|
| `DRAFT` | Chưa khóa lần đầu | Người được phân quyền sửa nội dung theo nguồn và quy tắc |
| `VALIDATING` | Đang kiểm tra một tập dữ liệu xác định | Không cho thay đổi âm thầm; có thay đổi phải quay lại nháp và kiểm tra |
| `FROZEN` | Nội dung phiên bản đã xác nhận | Chỉ đọc nội dung, không sửa/xóa các dòng đã chụp |
| `CORRECTION_DRAFT` | Bản kế tiếp được tạo sau chấp thuận mở lại | Chỉ người được chỉ định và chỉ các thay đổi trong phạm vi duyệt |

Quan hệ sử dụng được quản lý riêng: `current_version` chỉ tới một bản `FROZEN` đang được chọn làm cơ sở. Bản bị thay thế vẫn giữ nguyên nội dung `FROZEN`; quan hệ thay thế được ghi thành sự kiện có tham chiếu phiên bản trước và sau. Giao diện có thể gắn nhãn “Đã được thay thế”, nhưng không viết lại các con số của bản lịch sử.

### 4.2. Yêu cầu mở lại

Một yêu cầu thay đổi có vòng đời riêng:

```text
SUBMITTED -> APPROVED -> IN_PROGRESS -> COMPLETED
          -> REJECTED
APPROVED  -> EXPIRED       nếu chưa bắt đầu trong thời hạn duyệt
IN_PROGRESS -> CANCELLED  nếu hủy bản chỉnh sửa theo thẩm quyền
```

`APPROVED` chỉ cấp quyền tạo/chỉnh bản kế tiếp theo phạm vi đã duyệt. Phê duyệt đó không đồng thời xác nhận mọi số liệu mà người sửa sẽ nhập. Bản kế tiếp vẫn phải được kiểm tra và xác nhận khóa bởi vai trò có thẩm quyền.

Trong thiết kế tối giản, chỉ cho một yêu cầu thay đổi đang hoạt động trên một bảng kê. Yêu cầu trùng được liên kết tới yêu cầu hiện có hoặc đưa vào hàng chờ, không tạo nhiều bản nháp cùng tranh quyền trở thành bản hiện hành.

```mermaid
flowchart TD
    A[Nháp v1] --> B[Kiểm tra nguồn và phân bổ]
    B -->|Chưa đạt| A
    B -->|Đạt và được xác nhận| C[Khóa v1 - bản hiện hành]
    C --> D[Phát hiện ảnh hưởng cần rà soát]
    D --> E[Yêu cầu mở lại gắn v1]
    E -->|Từ chối hoặc hết hạn| F[Giữ v1 và ghi quyết định]
    E -->|Duyệt phạm vi và người sửa| G[Tạo bản chỉnh sửa v2 từ v1]
    G --> H[So sánh thay đổi và kiểm tra lại]
    H -->|Chưa đạt| G
    H -->|Đạt và xác nhận khóa| I[Khóa v2 và chuyển bản hiện hành]
    I --> J[Giữ v1 cùng quan hệ thay thế]
```

Trong toàn bộ thời gian chỉnh v2, v1 vẫn là bản lịch sử hiện hành để tra cứu. Trạng thái đối chiếu thể hiện `BLOCKED_PENDING_CHANGE`; không được coi v1 là đủ điều kiện sử dụng tiếp chỉ vì chưa có v2. Nếu yêu cầu bị từ chối, chưa mặc nhiên bỏ chặn: phải có quyết định có căn cứ về vấn đề ban đầu. Một sai lệch nguồn còn tồn tại vẫn cần chủ thể chịu trách nhiệm giải quyết.

### 4.3. Kết thúc bản chỉnh sửa

Khi v2 đạt điều kiện:

1. Xác nhận lại v1 vẫn là phiên bản cơ sở hiện hành và quyền sửa/phê duyệt còn hiệu lực.
2. Khóa nội dung v2 cùng manifest nguồn và kết quả kiểm tra của v2.
3. Chuyển con trỏ bản hiện hành từ v1 sang v2, ghi quan hệ thay thế và hoàn tất yêu cầu thay đổi như một kết quả nhất quán.
4. Đánh dấu các bản đối chiếu nội bộ phụ thuộc v1 cần rà soát lại. Bản đã tạo trước đó vẫn được giữ để truy vết.

Nếu một phần cập nhật chưa hoàn tất, hệ thống không được hiển thị v2 là bản hiện hành đã khóa thành công. Trạng thái chờ khôi phục phải ngăn bước sử dụng tiếp trong mô phỏng. Gửi lại cùng một yêu cầu đã thành công phải nhận lại cùng kết quả, không tạo thêm phiên bản hay thêm dòng điều chỉnh.

## 5. Phê duyệt mở lại phải giới hạn điều gì?

### 5.1. Hồ sơ yêu cầu

Một lý do dạng “sửa số liệu” không đủ làm căn cứ. Yêu cầu cần chứa:

| Nhóm thông tin | Nội dung tối thiểu |
|---|---|
| Đích thay đổi | Mã bảng kê, phiên bản cơ sở, cơ sở quản lý và lượt khám liên quan |
| Nguyên nhân | Mã lý do và diễn giải nghiệp vụ cụ thể, ví dụ trạng thái thực hiện bị ghi sai |
| Bằng chứng | Tham chiếu tài liệu/sự kiện nguồn có phiên bản; chỉ đọc trong phạm vi quyền |
| Phạm vi | Các dòng được phép tác động, loại thay đổi, trường được đổi và lý do cần đổi |
| Ảnh hưởng dự kiến | Chênh lệch phí, phân bổ từng bên, ảnh hưởng tới đối chiếu đã lập |
| Phân công | Người đề nghị, người duyệt mở lại, người chỉnh sửa, người xác nhận khóa lại |
| Hiệu lực | Thời điểm duyệt, thời hạn, trạng thái ủy quyền và điều kiện hết hiệu lực |
| Quyết định | Đồng ý/từ chối, lý do quyết định và phiên bản nội dung đề nghị đã được duyệt |

Một bản đề nghị đã duyệt không được thay nội dung dưới cùng mã phiên bản. Nếu người sửa phát hiện phải thay thêm dòng khác hoặc phân bổ khác phạm vi, họ gửi bản đề nghị sửa đổi để được duyệt lại; không tận dụng phiên mở lại cũ để chỉnh mọi thứ.

### 5.2. Ma trận quyền mẫu

Đây là cách phân nhiệm cho mô hình học tập, không phải sơ đồ tổ chức bắt buộc của mọi cơ sở.

| Vai trò | Xem | Đề nghị | Duyệt mở lại | Sửa bản kế tiếp | Xác nhận khóa lại |
|---|---|---|---|---|---|
| Nhân viên viện phí được giao | Bảng kê thuộc phạm vi | Có | Không tự duyệt | Có nếu được chỉ định | Không tự xác nhận phần mình sửa |
| Kiểm soát viện phí độc lập | Bảng kê và căn cứ cần thiết | Có | Có trong thẩm quyền | Không trong cùng yêu cầu mình duyệt | Có nếu không phải người sửa, theo phân nhiệm đã quy định |
| Bộ phận quản lý thực hiện dịch vụ | Tham chiếu dòng thuộc bộ phận | Đề nghị sửa nguồn | Không | Chỉ sửa nguồn theo quy trình nguồn | Không |
| Nhân viên đối chiếu quyền lợi giả lập | Phần phân bổ và căn cứ cần dùng | Có | Chỉ với phạm vi được giao | Theo nhiệm vụ được cấp, không tự xác nhận | Theo phân nhiệm, không tự xác nhận phần mình sửa |
| Người kiểm tra lịch sử | Phiên bản và nhật ký được cho phép | Không | Không | Không | Không |
| Quản trị nền tảng | Dữ liệu vận hành kỹ thuật theo nhiệm vụ | Không thay vai trò nghiệp vụ | Không mặc nhiên có | Không mặc nhiên có | Không |

Nếu sửa cả dữ liệu dịch vụ và phần phân bổ, hệ thống phải thu đủ quyết định thuộc các phạm vi liên quan. Quyền ghi vào bảng kê không cấp quyền sửa kết quả chuyên môn. Quyền đọc nhật ký không cấp quyền xem toàn bộ hồ sơ người bệnh.

Sự vắng mặt của người duyệt không tự động biến người đề nghị thành người duyệt. Cơ chế ủy quyền, nếu được tổ chức cấu hình, phải có phạm vi, thời hạn và dấu vết. Khi hết hạn hoặc bị thu hồi, các hành động chưa hoàn thành phải được kiểm tra lại quyền.

## 6. Dữ liệu cần giữ để tái dựng một lần khóa và mở lại

### 6.1. Nội dung phiên bản bảng kê

- Mã bảng kê, số phiên bản, phiên bản cha và phạm vi.
- Mã hồ sơ, tài khoản và lượt khám theo liên kết đã dùng tại lần khóa.
- Mỗi dòng: mã nguồn, phiên bản nguồn, mã dịch vụ, số lượng, đơn vị, giá và quy tắc làm tròn.
- Trạng thái nguồn được dùng, lý do được ghi phí hoặc điều chỉnh, liên kết dòng điều chỉnh tới dòng gốc.
- Số tiền từng dòng, tổng phí ròng, phần phân bổ của từng bên và phiên bản quy tắc tương ứng.
- Người xác nhận, vai trò, thời điểm khóa, manifest nguồn và kết quả kiểm tra.

Thông tin giá và phân bổ cần là dữ liệu đã chụp, không phải liên kết động tới “giá hiện tại”. Mở lại một bảng kê cũ để hủy một dòng không phải lý do tự áp bảng giá mới cho mọi dòng còn lại.

### 6.2. Dữ liệu đối chiếu độc lập

Một bản đối chiếu phải tham chiếu cặp dữ liệu, ví dụ:

```text
reconciliation_id: DC-SIM-011-02
statement_ref: BK-SIM-011/v2
receipt_ledger_snapshot_ref: SO-THU-SIM-011/v1
allocation_rule_ref: PB-SIM-02
status: NEEDS_REVIEW
```

Chỉ có số tiền đã thu thay đổi trong sổ giả lập thì không nhất thiết phải mở lại nội dung phí. Có thể tạo bản đối chiếu mới tham chiếu phiên bản sổ mới. Nhưng nếu sự kiện đến muộn làm thay đổi giá trị phí hoặc phần phải chịu, cần đánh giá và thực hiện quy trình thay đổi bảng kê. Hai luồng này không được nhập chung thành một nút “cập nhật tổng tiền”.

### 6.3. Nhật ký và nguồn gốc dữ liệu

Nhật ký phục vụ trả lời: ai thực hiện hành động nào, với vai trò và phạm vi nào, lên phiên bản nào, vào lúc nào, kết quả ra sao. Với mở lại cần ghi thêm mã yêu cầu, lý do, quyết định phê duyệt và tham chiếu trước/sau. Các quyết định từ chối do không đủ quyền hoặc sai phiên bản cũng phải có dấu vết phù hợp.

Không ghi toàn bộ nội dung kết quả chuyên môn hay định danh nhạy cảm vào phần diễn giải tự do. Ưu tiên tham chiếu đối tượng có kiểm soát quyền. Nhật ký cần được bảo vệ khỏi sửa/xóa thông thường, quyền đọc tách khỏi quyền sửa nghiệp vụ; thời hạn lưu theo chính sách được tổ chức xác định.

FHIR R4 `AuditEvent` cung cấp mô hình ghi sự kiện kiểm toán, còn `Provenance` mô tả hoạt động, chủ thể và nguồn đã góp phần tạo hoặc thay đổi một phiên bản dữ liệu. Hai khía cạnh này bổ trợ nhau; chỉ có nhật ký đăng nhập chưa giải thích được vì sao số tiền của v2 khác v1. [AuditEvent](https://hl7.org/fhir/R4/auditevent.html), [Provenance](https://hl7.org/fhir/R4/provenance.html).

Việc lưu một mã kiểm tra toàn vẹn có thể hỗ trợ phát hiện nội dung bị thay đổi ngoài quy trình; nó không tự chứng minh người sửa có thẩm quyền hoặc nội dung nghiệp vụ đúng. Bài chỉ đặt yêu cầu phòng vệ, phân quyền và truy vết, không mô tả cách vượt quyền hoặc thử khai thác hệ thống.

## 7. Sản phẩm mẫu: khóa rồi sửa một dòng dịch vụ đã thu tiền giả lập

### 7.1. Dữ kiện ban đầu

Cơ sở giả lập `CS-SIM-A` quản lý người bệnh `NB-SIM-011`, lượt khám `LK-SIM-011`, tài khoản `TK-SIM-011`. Có hai bên chịu phí: người bệnh, viết tắt **NB**; bên bảo hiểm giả lập, viết tắt **BH**. Các mức phân bổ đã được cung cấp sẵn cho bài, không suy ra từ quy định hoặc hợp đồng thực tế.

Quy ước: dùng VND nguyên; mỗi dòng có số lượng 1; chưa có thuế, giảm trừ hay thành phần khác trong tình huống. `GIA-SIM-04` và `PB-SIM-02` là hai bộ quy tắc giả lập đang dùng. Không có khoản hoàn tiền nào đã xảy ra trong bài.

Bảng kê `BK-SIM-011/v1` được khóa từ các dữ liệu nguồn lúc đó đều thể hiện đủ điều kiện ghi phí:

| Dòng | Nguồn | Giá trị phí | NB chịu | BH chịu |
|---|---|---:|---:|---:|
| D1: dịch vụ A | YC-SIM-A/v1 | 1.200.000 | 300.000 | 900.000 |
| D2: dịch vụ B | YC-SIM-B/v1 | 800.000 | 400.000 | 400.000 |
| D3: dịch vụ C | YC-SIM-C/v1 | 400.000 | 200.000 | 200.000 |
| **Tổng v1** | | **2.400.000** | **900.000** | **1.500.000** |

Sổ giả lập `SO-THU-SIM-011/v1` đã có hai khoản thu: NB 900.000 và BH 600.000. Đây là dữ kiện đầu vào, bài không thực hiện hoặc hướng dẫn thực hiện khoản thu nào. Tổng đã thu là 1.500.000. Chênh lệch nghĩa vụ trừ đã thu của v1: NB bằng 0, BH bằng 900.000.

Sau khi khóa, bộ phận nguồn xác nhận trạng thái “đã thực hiện” của dịch vụ C trước đó bị ghi sai. Bản sửa nguồn `YC-SIM-C/v2` xác nhận dịch vụ chưa được thực hiện và đã được hủy theo thẩm quyền giả lập. Theo quy tắc của tình huống, giá trị ròng của D3 cần bằng 0. Bằng chứng nghiệp vụ có mã `BC-SIM-C/v1`, không chứa nội dung lâm sàng.

### 7.2. Yêu cầu mở lại

Nhân viên viện phí tạo `CR-SIM-011/v1`:

- Phiên bản cơ sở: `BK-SIM-011/v1`.
- Lý do: điều chỉnh phí do bản sửa trạng thái nguồn đã được xác nhận.
- Phạm vi đề nghị: ghi dòng điều chỉnh cho D3, giảm phí 400.000, giảm phần NB 200.000 và BH 200.000.
- Căn cứ: `YC-SIM-C/v2`, `BC-SIM-C/v1` và quy tắc `PB-SIM-02`.
- Ngoài phạm vi: D1, D2; hồ sơ người bệnh; nội dung kết quả; sổ khoản thu; các thủ tục thanh toán thực tế.
- Bản đối chiếu dựa trên v1 cần được đánh dấu rà soát. Không tự thay dữ liệu ở nơi đã dùng v1.

Người kiểm soát độc lập thẩm tra nguồn, ảnh hưởng theo từng bên, phạm vi người sửa và thời hạn thực hiện rồi ghi quyết định. Chấp thuận chỉ tạo quyền sửa đúng phạm vi trên; nếu đề nghị khác số tiền hoặc thêm dòng khác, phải duyệt lại nội dung đề nghị tương ứng.

### 7.3. Tạo bản kế tiếp và so sánh

Bản `BK-SIM-011/v2` giữ các dòng gốc và thêm dòng điều chỉnh tham chiếu D3. Đây là một cách biểu diễn có dấu vết trong mô hình học tập; không phải chỉ dẫn lập chứng từ kế toán hoặc hóa đơn thực tế.

| Thành phần v2 | Tổng phí | NB chịu | BH chịu | Quan hệ |
|---|---:|---:|---:|---|
| D1 giữ nguyên | 1.200.000 | 300.000 | 900.000 | Kế thừa D1 của v1 |
| D2 giữ nguyên | 800.000 | 400.000 | 400.000 | Kế thừa D2 của v1 |
| D3 gốc | 400.000 | 200.000 | 200.000 | Giữ lịch sử D3 |
| DC-D3 | -400.000 | -200.000 | -200.000 | Điều chỉnh D3 theo CR-SIM-011/v1 |
| **Tổng v2** | **2.000.000** | **700.000** | **1.300.000** | |

Không cộng tổng v1 với tổng v2. Đây là hai ảnh chụp của cùng một phạm vi; chỉ chọn một phiên bản hiện hành. Trong v2, D3 và DC-D3 có tổng ròng bằng 0. Một yêu cầu gửi lặp không được tạo thêm DC-D3 thứ hai.

Người xác nhận khóa lại cần thấy bảng so sánh v1 với v2: chỉ D3 chịu tác động ròng; D1, D2 và phiên bản giá/phân bổ không đổi. Nếu tổng thay đổi đúng 400.000 nhưng phần NB giảm 250.000 thay vì 200.000, v2 vẫn không đạt nội dung đã duyệt.

### 7.4. Đối chiếu sau thay đổi

Sổ khoản thu giữ nguyên vì bài chưa có bất kỳ giao dịch tiền mới nào:

| Chỉ tiêu | NB | BH | Tổng |
|---|---:|---:|---:|
| Phần phải chịu theo v2 | 700.000 | 1.300.000 | 2.000.000 |
| Đã thu theo sổ giả lập v1 | 900.000 | 600.000 | 1.500.000 |
| Chênh lệch: phải chịu trừ đã thu | -200.000 | 700.000 | 500.000 |

Giá trị NB âm 200.000 biểu thị đã thu cao hơn phần đang phân bổ trong tình huống. Đây là một **ngoại lệ cần rà soát**, không phải bằng chứng hệ thống đã hoàn tiền hoặc tự động được phép hoàn tiền. BH còn chênh 700.000 theo mô hình giả lập, không có nghĩa khoản này đã được bên BH thực tế cam kết.

Không dùng con số tổng 500.000 để che hai trạng thái khác nhau: NB chênh âm 200.000 và BH chênh dương 700.000. Không tự lấy tiền của bên này bù cho nghĩa vụ bên kia. Quy trình thanh toán hoặc xử lý khoản chênh thực tế nằm ngoài bài.

Sau khi v2 được khóa và chọn hiện hành, bản đối chiếu mới tham chiếu v2 cùng sổ giả lập v1, mang trạng thái cần rà soát vì còn các chênh lệch đã nêu. Bản đối chiếu cũ vẫn tham chiếu v1. Không sửa số liệu cũ để tạo cảm giác hai lần đối chiếu vốn giống nhau.

### 7.5. Các bằng chứng nghiệm thu tình huống

- Xem lại v1 vẫn thấy đúng ba dòng và tổng 2.400.000.
- Xem v2 thấy dòng điều chỉnh, liên kết D3 và căn cứ mở lại đã được duyệt.
- Tại một thời điểm chỉ có một bản được chọn làm hiện hành trong cùng phạm vi.
- Tổng v2 bằng 2.000.000; phân bổ NB 700.000, BH 1.300.000.
- Hai khoản thu đầu vào vẫn là 900.000 và 600.000, không bị tự đổi hoặc nhân đôi.
- Chênh lệch hiển thị riêng theo từng bên; không có trạng thái “đã hoàn tiền” tự phát sinh.
- Nhật ký giải thích được người đề nghị, người duyệt, người sửa, người khóa lại và các phiên bản liên quan.

### 7.6. Các quyết định thiết kế và lý do

1. **Giữ nguyên v1, tạo v2 có dòng điều chỉnh:** Bảng v1 cho biết chính xác bộ số liệu từng được xác nhận; bảng v2 giải thích được D3 giảm về 0 qua liên kết DC-D3. Nếu xóa D3 ở mọi nơi, không thể tái dựng căn cứ của lần đối chiếu trước.
2. **Gắn phê duyệt với dòng và phần từng bên chịu:** Chấp thuận giảm tổng 400.000 chưa đủ, vì giảm sai bên vẫn làm trách nhiệm NB/BH sai. So sánh phải kiểm tra cả mã nguồn của D1, D2 và mức giảm 200.000 của từng bên ở D3.
3. **Tách sổ khoản thu khỏi bảng kê:** Phiên bản phí mới không chứng minh đã có giao dịch tiền mới. Giữ sổ v1 giúp nhận diện NB chênh âm và BH chênh dương, thay vì tự ghi hoàn tiền hoặc bù chéo hai bên.
4. **Chỉ chuyển bản hiện hành khi khóa lại thành công:** Trong lúc v2 đang sửa, v1 vẫn được tra cứu nhưng đối chiếu bị chặn vì có ảnh hưởng chưa xử lý. Chuyển con trỏ cùng kết quả khóa và quan hệ thay thế tránh để một bản nháp trở thành căn cứ đã xác nhận.

### 7.7. Bộ tiêu chí chấp nhận đầu-cuối

Để cụ thể hóa phân nhiệm của ca mẫu, dùng ba mã vai trò-người giả lập: `NV-SIM-01` đề nghị và sửa; `KS-SIM-02` duyệt mở lại; `KS-SIM-03` kiểm tra và khóa lại. Gọi thời điểm duyệt là `T0`, quyết định có hiệu lực từ `T0` đến trước `T0 + 30 phút`; ca thành công bắt đầu sửa ở `T0 + 5 phút` và khóa lại ở `T0 + 10 phút`. Hành động mới tại hoặc sau `T0 + 30 phút` không được dùng quyền duyệt cũ. Đây là đồng hồ và quyền giả lập để kiểm chứng, không phải quyền truy cập thật.

| Mã | Given: điều kiện đã có | When: hành động nghiệp vụ mô phỏng | Then: kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | v1 đã khóa, `CR-SIM-011/v1` mới `SUBMITTED` | NV-SIM-01 đề nghị sửa D3 | Không cho đổi v1 hoặc tạo bản sửa được phép ghi; ghi nhận yêu cầu và chặn đối chiếu vì đang chờ quyết định |
| AC-02 | KS-SIM-02 đã duyệt đúng CR, đúng D3, còn hiệu lực và v1 vẫn hiện hành | NV-SIM-01 bắt đầu sửa | Tạo v2 `CORRECTION_DRAFT` từ v1; chỉ cho phạm vi đã duyệt, không đổi khoản thu hoặc kết quả |
| AC-03 | v2 đã có DC-D3, tổng và phân bổ đúng như bảng 7.3 | KS-SIM-03 xác nhận sau khi xem so sánh và kiểm tra quyền còn hiệu lực | v2 thành `FROZEN`, bản hiện hành chuyển v1 → v2, CR hoàn tất; v1 vẫn giữ 2.400.000 |
| AC-04 | v2 đúng đã được chọn hiện hành, sổ thu vẫn v1 | Lập bản đối chiếu nội bộ mới | Tham chiếu `(BK-SIM-011/v2, SO-THU-SIM-011/v1)`; NB -200.000, BH 700.000, tổng 500.000; trạng thái `NEEDS_REVIEW`, không tự sinh hoàn tiền |
| AC-05 | Tổng v2 là 2.000.000 nhưng NB 650.000, BH 1.350.000 hoặc có sửa D2 | Đề nghị khóa lại | Từ chối xác nhận, chỉ rõ dòng/trường lệch phạm vi; v1 vẫn hiện hành, v2 còn nháp và đối chiếu vẫn bị chặn |
| AC-06 | CR đã hết hạn, quyền bị thu hồi hoặc bản cơ sở không còn hiện hành | Thực hiện bước sửa hay khóa lại chưa hoàn thành | Không áp dụng thay đổi; ghi lý do và đưa về rà soát đúng thẩm quyền, không kéo dài quyền cũ ngầm định |
| AC-07 | Hành động hoàn tất CR đã thành công nhưng người dùng chưa nhận thông báo | Gửi lại cùng mã hành động | Trả lại cùng tham chiếu v2; chỉ một DC-D3, một quan hệ chuyển hiện hành và không phát sinh thay đổi tiền |

Bộ sản phẩm cuối ca gồm: hai ảnh chụp tại 7.1 và 7.3; CR có phiên bản cùng quyết định duyệt; bảng so sánh mức dòng/phân bổ; bản đối chiếu tại 7.4; và chuỗi sự kiện từ đề nghị, duyệt, tạo bản sửa đến khóa/chuyển bản hiện hành. Mỗi sự kiện ghi người, vai trò, thời điểm, phiên bản đích, CR, kết quả và liên kết trước/sau, không chép nội dung kết quả chuyên môn. Các nhánh từ chối vẫn giữ bằng chứng nhưng không được gắn nhãn hoàn tất thay đổi.

## 8. Quy tắc bất biến và kiểm soát đồng thời

### 8.1. Các bất biến nghiệp vụ

Với mỗi phiên bản bảng kê:

```text
Tổng phí ròng = tổng các dòng gốc và dòng điều chỉnh thuộc phiên bản
Tổng phí ròng = tổng phần phải chịu của các bên trong cùng phiên bản
Chênh lệch bên X = phần X phải chịu - khoản đã thu ròng của X tại sổ tham chiếu
```

Trong bài, khoản đã thu ròng bằng khoản đã thu vì chưa có hoàn/điều chỉnh tiền. Khi xây dựng dữ liệu học tập khác, cần khai báo rõ sổ đã chứa những loại sự kiện nào trước khi tính, không suy từ số tiền bảng kê.

Các bất biến khác:

1. Bản đã khóa không bị sửa nội dung trực tiếp, kể cả khi tạo bản kế tiếp thất bại.
2. Mỗi bản kế tiếp truy được về bản cha và yêu cầu thay đổi có hiệu lực.
3. Thay đổi thực tế không vượt phạm vi duyệt; số tổng khớp chưa đủ nếu dòng hoặc bên chịu phí sai.
4. Không có hai phiên bản hiện hành đồng thời cho cùng phạm vi.
5. Một sự kiện điều chỉnh đã áp dụng không được áp dụng lần nữa vì nhận lặp.
6. Chỉ duyệt mở lại không làm thay đổi số tiền đã thu và không đồng nghĩa v2 đã được chấp nhận.

### 8.2. Hai người cùng thao tác

Giả sử kiểm soát viên đang xem v1, trong khi một yêu cầu khác vừa hoàn tất chuyển bảng kê sang v2. Hành động còn dựa trên v1 phải nhận kết quả “Phiên bản cơ sở đã thay đổi, cần rà soát lại”, không ghi đè v2.

Đặc tả nghiệp vụ nên yêu cầu mỗi quyết định gắn với phiên bản dữ liệu mà người quyết định đã xem. Trước thời điểm áp dụng, hệ thống xác nhận lại phiên bản cơ sở, tình trạng yêu cầu, quyền và thời hạn. Đây là yêu cầu kiểm soát tính nhất quán, không phải hướng dẫn can thiệp trái quyền vào hệ thống.

Nếu tác vụ khóa lại bị gián đoạn, người dùng cần thấy một trạng thái rõ ràng và mã tham chiếu để kiểm tra kết quả. Không yêu cầu họ nhập lại toàn bộ dòng điều chỉnh chỉ vì chưa thấy thông báo thành công.

## 9. Các nhánh nghiệp vụ dễ làm sai

### 9.1. Bản tin dịch vụ đến sau lần khóa

Giữ v1 nguyên vẹn. Đánh dấu sự kiện chưa được xét trong manifest của v1; giao người có quyền xác minh sự kiện thuộc phạm vi nào, có đủ điều kiện ghi phí và đã được tính ở nơi khác chưa. Nếu có ảnh hưởng phí trong phạm vi đã khóa, tạo yêu cầu thay đổi. Nếu không ảnh hưởng, ghi căn cứ kết luận. Không tự chèn vào v1 chỉ vì thời điểm nghiệp vụ của sự kiện nằm trước mốc khóa.

### 9.2. Hủy dịch vụ nhưng đã có khoản thu

Thay đổi trạng thái dịch vụ, thay đổi phần phải chịu và thay đổi tiền thực tế là ba nội dung khác nhau. Mỗi phần có nguồn và thẩm quyền riêng. Trong phạm vi bài, chỉ mô phỏng xác minh nguồn hủy, tạo điều chỉnh phí có phiên bản và nhận diện chênh lệch theo sổ đã cho; không triển khai giao dịch hoàn tiền.

Nếu mới có đề nghị hủy mà chưa có quyết định nguồn hợp lệ, chưa thể coi phí đã được giảm. Trạng thái cần rà soát phải nêu rõ chờ căn cứ nào.

### 9.3. Kết quả được sửa phiên bản

Ví dụ `KQ-SIM-01/v2` thay thế `KQ-SIM-01/v1`. Bộ phận viện phí chỉ cần biết tham chiếu, trạng thái phát hành/sửa và đánh giá tác động được bên nguồn xác nhận trong phạm vi cần thiết. Sửa kết quả không mặc nhiên phát sinh thêm một lần dịch vụ hoặc một khoản phí mới.

Nếu không thay đổi thông tin dùng để tính phí, bảng kê giữ nguyên; ghi nhận việc đã đánh giá tác động và tham chiếu tới chuỗi phiên bản kết quả. Nếu có thay đổi thông tin ghi phí đã được thẩm quyền nguồn xác nhận, xử lý theo yêu cầu thay đổi. Không cho người sửa viện phí chỉnh kết quả để làm cho bảng kê hợp lệ.

### 9.4. Gộp hồ sơ người bệnh trùng

Gộp hồ sơ phải được quy trình định danh thẩm tra và chấp thuận trước. Bảng kê lịch sử vẫn giữ tham chiếu đã dùng cùng liên kết truy vết sang hồ sơ hợp nhất. Gộp hồ sơ không tự gộp lượt khám, tài khoản, bảng kê hoặc xóa dòng được cho là trùng.

Nếu hai bảng kê có cùng mã dịch vụ, cần kiểm tra sự kiện nguồn và lần cung ứng; hai lần hợp lệ có thể cùng mã. Khi phát hiện thực sự ghi lặp cùng một sự kiện, xử lý thay đổi có phê duyệt trên đúng bảng kê bị ảnh hưởng. Người dùng chỉ thấy các hồ sơ và căn cứ mà vai trò của họ được phép xem.

### 9.5. Hai lịch hẹn trùng thời điểm

Lịch hẹn `LH-SIM-01` và `LH-SIM-02` trùng người, cơ sở và khung giờ là tín hiệu vận hành cần xác minh. Chưa thể kết luận hai dòng phí tương ứng là trùng nếu chưa kiểm tra lượt khám và nguồn thực hiện. Hủy lịch hẹn cũng không tự chứng minh mọi dịch vụ trong lượt khám đã bị hủy.

### 9.6. Bản cũ đã được sử dụng ở quy trình khác

Quan hệ phụ thuộc phải ghi rõ bản nào đã được dùng. Trong mô phỏng, đánh dấu bản đối chiếu phụ thuộc v1 là cần rà soát khi v2 được chấp nhận, thay vì xóa bản cũ hoặc tự cho rằng nơi sử dụng đã nhận nội dung mới. Nếu quy trình thực tế đã vượt mốc cho phép mở lại thông thường, chỉ ghi nhận nhu cầu chuyển đúng quy trình điều chỉnh được tổ chức phê duyệt. Bài không hướng dẫn sửa chứng từ đã phát hành, gửi hồ sơ hoặc liên lạc bên chi trả.

## Lỗi thường gặp và cách sửa

| Thiết kế dễ gây lỗi | Hậu quả | Cách đặc tả phù hợp hơn |
|---|---|---|
| Một nút “Mở khóa” cho mọi người có quyền viện phí | Không biết ai cho phép và cho phép sửa gì | Yêu cầu có phiên bản, phê duyệt có phạm vi, người sửa và thời hạn |
| Đánh dấu đã khóa nhưng số tiền lấy động từ danh mục hiện tại | Bản cũ tự thay đổi khi giá mới có hiệu lực | Lưu căn cứ và giá trị đã chụp cùng phiên bản quy tắc |
| Nhấn gửi đề nghị là mở sửa ngay | Yêu cầu chưa duyệt đã tác động dữ liệu | Giữ bản cũ chỉ đọc; chờ duyệt mới tạo bản chỉnh sửa |
| Người sửa tự xác nhận toàn bộ phần mình sửa | Thiếu kiểm soát độc lập | Phân nhiệm theo từng yêu cầu, kiểm tra cả vai trò và người thực hiện |
| Chỉ lưu tổng trước/sau | Tổng khớp nhưng sai dòng hoặc sai bên chịu | Lưu so sánh mức dòng và phân bổ, gắn bằng chứng nguồn |
| Xóa dòng hủy khỏi tất cả phiên bản | Không tái dựng được bảng kê từng được xác nhận | Giữ bản cũ, bản mới có liên kết điều chỉnh và lý do |
| Tự đổi khoản đã thu khi giảm phí | Lịch sử tiền không còn đúng dữ kiện | Giữ sổ thu độc lập, thể hiện chênh lệch cần rà soát |
| Dùng số tổng để bù chênh giữa NB và BH | Che khuất trách nhiệm từng bên | Đối chiếu riêng từng bên, không tự bù chéo |
| Ghi “mở lại thành công” chỉ vì đã tạo v2 nháp | Người dùng tưởng v2 đã đủ điều kiện | Tách tạo bản sửa, khóa bản sửa và chọn bản hiện hành |
| Ghi cả nội dung hồ sơ nhạy cảm vào nhật ký | Phơi bày dữ liệu vượt nhu cầu | Lưu mã tham chiếu và thông tin tối thiểu, kiểm soát quyền xem |

## Bài thực hành

Các bài dưới đây chỉ sử dụng dữ liệu giả lập, không yêu cầu thao tác lên hệ thống viện phí hoặc dịch vụ thanh toán thật. Mỗi bài là một ca độc lập, không kế thừa thao tác hay lỗi của bài trước; bài 1–3 dùng ảnh chụp chuẩn ở mục 7 làm dữ kiện, bài 4 có bộ định danh riêng.

### Bài 1. Từ yêu cầu mở lại tới bản hiện hành

Với tình huống `BK-SIM-011`, hãy vẽ ba cột trạng thái riêng cho nội dung bảng kê, yêu cầu thay đổi và đối chiếu. Thể hiện các mốc: v1 đã khóa; gửi đề nghị; đề nghị được duyệt; v2 đang sửa; v2 không đạt kiểm tra phân bổ; v2 được sửa đúng và khóa lại.

Sản phẩm cần có: bản nào chỉ đọc ở từng mốc, ai được thay đổi gì, khi nào `current_version` được chuyển, và lý do đối chiếu chưa thể coi là hoàn tất.

### Bài 2. Số tổng đúng nhưng phạm vi sai

Giữ nguyên dữ kiện tình huống. Người sửa tạo v2 có tổng phí 2.000.000 nhưng phân bổ NB 650.000, BH 1.350.000, đồng thời đổi mã nguồn của D2. Yêu cầu đã duyệt chỉ cho tác động D3 và giảm phần mỗi bên 200.000.

Hãy liệt kê các vi phạm, dữ liệu cần hiển thị cho người kiểm soát và kết quả mong đợi của hành động xác nhận khóa lại. Không giải quyết bằng cách sửa bản phê duyệt cũ.

### Bài 3. Một khoản thu giả lập đến muộn

Độc lập với bài 2: v2 đúng của tình huống xuyên suốt đã khóa. Sổ khoản thu có bản v2 thêm dữ kiện BH đã nộp 100.000, không có thay đổi phí, phân bổ hoặc hoàn tiền. Khoản này là dữ liệu được cung cấp sẵn, không phải yêu cầu thực hiện một giao dịch.

Hãy xác định có cần mở lại nội dung bảng kê không; lập cặp phiên bản cho bản đối chiếu mới và tính chênh lệch NB, BH, tổng. Giải thích vì sao không được sửa con số đã thu trong bản đối chiếu cũ.

### Bài 4. Gộp hồ sơ và sửa kết quả

Độc lập với bài 3: hai hồ sơ `NB-SIM-X`, `NB-SIM-Y` đã được xác nhận là cùng một người qua quy trình định danh có phê duyệt. Mỗi hồ sơ có một lượt khám và một bảng kê đã khóa. Một kết quả được sửa từ v1 sang v2 nhưng bộ phận nguồn xác nhận không phát sinh lần thực hiện mới và không thay thông tin dùng tính phí.

Hãy nêu các liên kết lịch sử cần giữ, lý do không tự hợp nhất hai bảng kê, dữ kiện bổ sung cần có nếu nghi một dòng bị ghi lặp và phạm vi quyền đọc tối thiểu của nhân viên viện phí. Không đọc hoặc suy luận nội dung kết quả chuyên môn.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Có thể lập bảng trạng thái sau; các trạng thái đối chiếu là nhãn nội bộ của mô hình:

| Mốc | Nội dung bảng kê và bản hiện hành | Yêu cầu thay đổi | Đối chiếu và quyền thao tác |
|---|---|---|---|
| Trước khi có sai lệch | v1 `FROZEN`, hiện hành v1 | Chưa có CR | Đối chiếu v1 có chênh BH 900.000 cần rà soát; chỉ đọc v1 |
| Phát hiện sai và gửi đề nghị | v1 không đổi | `SUBMITTED` | `BLOCKED_PENDING_CHANGE`; người đề nghị chưa được sửa bảng kê |
| Duyệt phạm vi | v1 vẫn chỉ đọc, chưa đổi con trỏ | `APPROVED` | Cấp cho người được chỉ định quyền tạo/sửa bản kế tiếp trong hạn; đối chiếu còn chặn |
| Bắt đầu sửa | v2 `CORRECTION_DRAFT`, hiện hành vẫn v1 | `IN_PROGRESS` | Chỉ sửa D3 theo CR; không sửa sổ thu, kết quả hoặc các dòng khác |
| Kiểm tra phân bổ không đạt | v2 vẫn nháp, v1 nguyên vẹn | `IN_PROGRESS` | Từ chối khóa lại và chỉ rõ sai khác; người sửa chỉnh lại trong phạm vi duyệt |
| Sửa đúng và khóa lại | v2 `FROZEN`, chuyển hiện hành sang v2; v1 giữ lịch sử | `COMPLETED` | Người kiểm soát độc lập xác nhận; tạo đối chiếu cặp v2/sổ v1, `NEEDS_REVIEW` vì NB -200.000, BH 700.000 |

Chỉ chuyển `current_version` ở mốc cuối với kết quả nhất quán. Việc hết sai lệch nội dung D3 không xóa những chênh lệch tiền theo từng bên.

**Bài 2.** Tổng 2.000.000 khớp nhưng NB thấp hơn mức được duyệt 50.000 và BH cao hơn 50.000. So với v1, NB đã bị giảm 250.000 thay vì 200.000, BH chỉ giảm 150.000 thay vì 200.000; D2 còn bị thay mã nguồn ngoài phạm vi. Màn hình kiểm soát cần đặt cạnh nhau CR đã duyệt, ảnh chụp v1, bản nháp v2, chênh lệch từng dòng/trường, phân bổ từng bên, căn cứ nguồn và tình trạng quyền. Kết quả là không khóa, không chuyển bản hiện hành, giữ v1 nguyên vẹn và ghi lý do. Người sửa hoàn nguyên thay đổi D2 và sửa phân bổ đúng; nhu cầu hợp lệ ngoài phạm vi phải có đề nghị phiên bản mới được duyệt, không viết lại phê duyệt cũ.

**Bài 3.** Không cần mở lại phí chỉ vì sổ thu có dữ kiện mới. Lập bản đối chiếu mới tham chiếu `BK-SIM-011/v2` và `SO-THU-SIM-011/v2`; khoản BH 100.000 là tăng thêm nên đã thu BH = 600.000 + 100.000 = 700.000, NB vẫn 900.000. Chênh NB = 700.000 - 900.000 = -200.000; BH = 1.300.000 - 700.000 = 600.000; tổng = 400.000. Tổng đã thu mới 1.600.000 và 2.000.000 - 1.600.000 = 400.000 kiểm tra chéo đúng. Giữ đối chiếu cũ trỏ sổ v1 vì nó giải thích số liệu đã được xem tại mốc trước; bản mới vẫn cần rà soát hai bên, không tự bù chéo hay sinh hoàn tiền.

**Bài 4.** Giữ tham chiếu NB-SIM-X/NB-SIM-Y tại lần khóa, liên kết tới hồ sơ hợp nhất và quyết định định danh; giữ hai lượt khám, hai tài khoản/phạm vi bảng kê, từng phiên bản bảng kê và chuỗi kết quả v1 → v2 cùng xác nhận tác động của bên nguồn. Hai lần cung ứng hợp lệ có thể cùng mã dịch vụ nên không tự gộp bảng kê hoặc xóa phí. Muốn kết luận ghi lặp phải có mã sự kiện nguồn, lần cung ứng, phiên bản, lượt khám, dòng phí đích và bằng chứng đã được tính ở đâu. Nếu thực sự trùng, lập yêu cầu thay đổi cho đúng bảng kê theo thẩm quyền. Nhân viên viện phí chỉ cần định danh và liên kết được phép xem, tham chiếu/trạng thái kết quả và xác nhận không ảnh hưởng phí, không cần nội dung kết quả chuyên môn. Việc sửa kết quả đã nêu không tạo lần thực hiện hay phí mới.

</details>

## Câu hỏi tự kiểm tra

1. `FROZEN` và `current_version` mô tả hai khía cạnh nào? Vì sao bản bị thay thế vẫn có thể là `FROZEN`?
2. Vì sao lưu giá động theo danh mục hiện tại làm mất ý nghĩa của lần khóa trước?
3. `business_cutoff` khác `captured_at` như thế nào khi bản tin nguồn đến muộn?
4. Tại sao một yêu cầu bị từ chối hoặc hết hạn chưa đủ để gỡ chặn đối chiếu?
5. Nhật ký sự kiện và nguồn gốc phiên bản trả lời những câu hỏi khác nhau nào?
6. Mã kiểm tra toàn vẹn có đủ chứng minh thay đổi đã được đúng người phê duyệt không? Giải thích.

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `FROZEN` mô tả nội dung phiên bản đã được xác nhận và chỉ đọc; `current_version` chọn bản dùng làm cơ sở hiện hành. Sau khi v2 thay v1, v1 vẫn `FROZEN` để tái dựng lịch sử nhưng không còn được chọn hiện hành.
2. Giá động làm bản đã khóa tự đổi số khi danh mục đổi, dù không có CR. Phải chụp giá trị đã dùng cùng phiên bản giá, số lượng, đơn vị và quy tắc làm tròn để tái dựng đúng bộ số liệu cũ.
3. `business_cutoff` là ranh giới nghiệp vụ được chọn; `captured_at` là lúc chụp dữ liệu. Một hoạt động trước cutoff có thể được nhận sau lúc chụp; vì vậy cần manifest và checkpoint nguồn, không suy đủ dữ liệu chỉ từ thời điểm nghiệp vụ.
4. Từ chối/hết hạn chỉ kết thúc hoặc làm mất hiệu lực quyền trong CR, không chứng minh sai lệch ban đầu đã hết. Cần quyết định có căn cứ về ảnh hưởng còn tồn tại và xử lý theo thẩm quyền trước khi gỡ chặn.
5. Nhật ký sự kiện cho biết ai làm gì, lúc nào, trên bản nào, kết quả và quyết định quyền; nguồn gốc phiên bản cho biết v2 được tạo từ v1 và căn cứ nguồn nào. Kết hợp hai loại mới giải thích cả hành động lẫn lý do dữ liệu thay đổi.
6. Không. Mã toàn vẹn chỉ hỗ trợ phát hiện nội dung thay đổi; phải kiểm tra CR có phiên bản, người duyệt, quyền theo cơ sở/phạm vi, hiệu lực và so sánh thay đổi thực tế mới xác định đúng thẩm quyền. Nội dung nghiệp vụ vẫn phải được kiểm tra độc lập.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng cơ sở, tài khoản, tập lượt khám, mã bảng kê và các phiên bản nguồn trong phạm vi khóa.
- [ ] Chụp giá trị dòng, phiên bản giá/phân bổ, đơn vị tiền, làm tròn, manifest và checkpoint; tra cứu v1 không phụ thuộc danh mục hiện tại.
- [ ] Tách trạng thái nội dung, CR và đối chiếu; gửi đề nghị hoặc duyệt mở lại không biến bản nháp thành bản hiện hành.
- [ ] CR ghi rõ bản cơ sở, D3, mức giảm 400.000 và mỗi bên 200.000, căn cứ nguồn, người được sửa và thời hạn.
- [ ] Kiểm tra quyền theo cơ sở/phạm vi cùng phân nhiệm; từ chối hành động khi ủy quyền hết hạn, bị thu hồi hoặc người sửa tự xác nhận.
- [ ] So sánh mức dòng và phân bổ; thử ca tổng đúng nhưng sai NB/BH hoặc thay nguồn D2 phải bị chặn khóa lại.
- [ ] Sau thành công, chỉ v2 được chọn hiện hành và v1 còn nguyên ba dòng/tổng 2.400.000; khi gián đoạn không hiển thị nháp là đã khóa.
- [ ] Gửi lặp cùng mã hành động không sinh thêm DC-D3, bản v3 hoặc lần chuyển hiện hành thứ hai; bản cơ sở cũ bị đưa về rà soát.
- [ ] Bản đối chiếu ghi cặp phiên bản bảng kê/sổ thu, tính riêng NB -200.000 và BH 700.000 ở ca chuẩn; không tự hoàn tiền hay bù chéo.
- [ ] Bản đối chiếu cũ và chuỗi sự kiện giữ được liên kết trước/sau, CR, người, thời điểm, kết quả; quyền xem nhật ký không lộ nội dung chuyên môn.
- [ ] Ca gộp hồ sơ, lịch hẹn trùng và sửa kết quả chỉ thay phí sau xác minh tác động đúng nguồn; không tự gộp bảng kê hay nhân đôi dịch vụ.
- [ ] Tất cả dữ liệu và vai trò là giả lập; không có yêu cầu chi trả, thanh toán, hoàn tiền thật hoặc hướng dẫn chẩn đoán/điều trị.

## Câu hỏi rà soát yêu cầu với bộ phận nghiệp vụ

- Phạm vi bảng kê được định nghĩa theo tài khoản, lượt khám hay tập lượt khám nào?
- Nguồn nào phải xác nhận đủ dữ liệu trước khóa; ai chịu trách nhiệm khi dữ liệu tới muộn?
- Tổ chức phân biệt khóa bảng kê, xác nhận đối chiếu và các mốc bên ngoài ra sao?
- Loại sai lệch nào cho phép mở lại trong quy trình này, loại nào phải chuyển sang quy trình điều chỉnh khác?
- Người duyệt mở lại được duyệt theo cơ sở, nhóm dòng và mức ảnh hưởng nào? Khi nào cần thêm người xác nhận phần phân bổ?
- Thời hạn duyệt và cách xử lý ủy quyền hết hiệu lực được biểu diễn ở đâu?
- Người dùng có xem được so sánh trước/sau ở mức dòng và mức bên chịu phí không?
- Có thể tái dựng đúng bản đã khóa mà không dùng bảng giá, quy tắc hoặc liên kết hồ sơ hiện tại không?
- Mỗi bản đối chiếu có chỉ rõ phiên bản bảng kê và sổ khoản thu không?
- Hủy bản chỉnh sửa hoặc từ chối đề nghị có thật sự giải quyết sai lệch ban đầu chưa, hay vẫn cần giữ trạng thái cần rà soát?

## Tài liệu tham khảo

Các tài liệu chính thức dưới đây được dùng để đối chiếu ranh giới dữ liệu, không áp đặt quy trình mở lại hoặc chính sách chi trả tại Việt Nam:

1. [HL7 FHIR R4 Account](https://hl7.org/fhir/R4/account.html): bối cảnh tài khoản và trách nhiệm các bên.
2. [HL7 FHIR R4 ChargeItem](https://hl7.org/fhir/R4/chargeitem.html): dữ liệu ghi nhận cung ứng làm căn cứ tính phí.
3. [HL7 FHIR R4 Invoice](https://hl7.org/fhir/R4/invoice.html): mô hình tập hợp dòng, giá và tổng cho tài liệu viện phí. Không mặc nhiên đồng nhất bảng kê nội bộ trong bài với hóa đơn pháp lý hoặc bộ hồ sơ yêu cầu chi trả.
4. [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html): sự kiện phục vụ truy vết và kiểm toán.
5. [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html): nguồn và hoạt động tạo, sửa phiên bản dữ liệu.

Chuỗi trạng thái, yêu cầu phê duyệt, quy tắc phân nhiệm, mã dữ liệu và số tiền trong bài là thiết kế giả lập để học phân tích vận hành y tế. Khi đặc tả cho một tổ chức cụ thể, BA cần thu thập chính sách được chủ thể có thẩm quyền cung cấp và xác nhận phạm vi áp dụng; không dùng tình huống học tập như chỉ dẫn nghiệp vụ tài chính, pháp lý hoặc chuyên môn y tế thực tế.
