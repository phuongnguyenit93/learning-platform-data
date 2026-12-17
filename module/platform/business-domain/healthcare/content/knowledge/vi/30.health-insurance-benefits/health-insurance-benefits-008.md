# Quyền lợi có hạn mức và số đã sử dụng theo thông tin được xác nhận

> **Trọng tâm:** Một con số chỉ có ý nghĩa khi đi cùng người thụ hưởng, chương trình, nhóm quyền lợi, kỳ áp dụng, đơn vị, thời điểm chốt và bằng chứng xác nhận. Chênh lệch số học giữa hạn mức và số đã sử dụng không phải quyết định chi trả cho một dịch vụ.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định tối thiểu tám thuộc tính ngữ cảnh trước khi so sánh hai bản xác nhận hạn mức.
2. Phân biệt hạn mức, số đã sử dụng, số đang xử lý tại cơ sở và chênh lệch số học.
3. Chọn phiên bản hiển thị mà không dùng thứ tự nhận phản hồi làm thứ tự nghiệp vụ.
4. Viết quy tắc xử lý phản hồi thiếu dữ liệu, khác phạm vi, trùng lặp hoặc được sửa.
5. Chứng minh rằng đặt lịch, gộp hồ sơ, hủy dịch vụ và sửa kết quả không tự thay đổi số đã sử dụng do nguồn ngoài xác nhận.

## 1. Phạm vi bài học

Trong vận hành cơ sở y tế, nhân viên có thể nhận thông tin về một nhóm quyền lợi có hạn mức và số đã sử dụng do đầu mối bảo hiểm xác nhận. Bài học tập trung vào cách tiếp nhận, đối chiếu, lưu phiên bản và trình bày thông tin đó trong hệ thống. Các kỹ thuật BA cơ bản đã có ở BUSINESS_ANALYSIS; ở đây chỉ xét các điểm dễ nhầm của nghiệp vụ y tế.

Mọi tổ chức, mã định danh, mốc thời gian và số tiền trong bài đều là dữ liệu giả lập. “Được xác nhận” trong tình huống nghĩa là có phản hồi của đầu mối bảo hiểm mô phỏng ngoài hệ thống cơ sở y tế, có mã tham chiếu và phạm vi rõ ràng. Không có quyền lợi thực tế nào được xác minh ở đây. Bài không xác định điều kiện hưởng bảo hiểm, mức khấu trừ, tỷ lệ chi trả, phần thực tế được bảo hiểm, nghĩa vụ thanh toán hay quyền lợi theo pháp luật; không hướng dẫn chẩn đoán hoặc điều trị và không thực hiện thu, hoàn hay chuyển tiền.

## 2. Hiểu đúng các con số

### 2.1. Bốn loại thông tin cần tách

| Thông tin | Ý nghĩa trong thiết kế giả lập | Không được tự hiểu thành |
|---|---|---|
| Hạn mức được nguồn ngoài xác nhận | Giá trị giới hạn cho đúng phạm vi, kỳ và đơn vị được phản hồi | Giá dịch vụ, khoản được duyệt hoặc tiền đã sẵn sàng chi trả |
| Số đã sử dụng được nguồn ngoài xác nhận | Giá trị lũy kế mà nguồn xác nhận tại thời điểm chốt theo định nghĩa của nguồn | Tổng tiền cơ sở đã thu; tổng chỉ định; tổng yêu cầu đang gửi |
| Khoản tại cơ sở đang chờ đối chiếu | Dữ liệu nội bộ chưa được xác nhận là đã vào số lũy kế của nguồn | Một khoản chắc chắn làm giảm hạn mức hoặc một khoản giữ chỗ tại nguồn |
| Chênh lệch số học | Hạn mức trừ số đã sử dụng, chỉ khi các điều kiện so sánh đã được xác nhận | “Số được bảo hiểm trả”, “số người bệnh được dùng tiếp”, hoặc phần phải thu |

Nếu hạn mức là 12.000.000 VND và số đã sử dụng là 7.200.000 VND trong cùng một bản xác nhận phù hợp, phép trừ cho kết quả 4.800.000 VND. Nhãn phù hợp là “Chênh lệch số học theo bản xác nhận”, kèm thời điểm chốt. Không gắn nhãn “Bảo hiểm sẽ trả 4.800.000 VND”.

Một số quyền lợi được biểu diễn bằng số lượt hoặc nội dung văn bản thay vì tiền. Không quy đổi lượt thành tiền bằng giá dịch vụ tại cơ sở. Không đổi giá trị “chưa cung cấp” thành 0, “không giới hạn” hoặc “không được hưởng”.

### 2.2. Cùng người bệnh vẫn có thể khác phạm vi

Ví dụ, một người có thể có hai chương trình giả lập, hai nhóm quyền lợi hoặc hai kỳ áp dụng. Hai dòng cùng tên “dịch vụ nhóm A” chưa đủ để đối chiếu. Cần phân biệt:

- Chủ thể hưởng: cá nhân hay nhóm gia đình theo mô tả được xác nhận.
- Chương trình và phiên bản điều kiện mà nguồn dùng.
- Mã nhóm quyền lợi, hệ mã và phiên bản ánh xạ.
- Kỳ tính hạn mức, không chỉ năm tạo yêu cầu.
- Phạm vi cơ sở hoặc mạng lưới nếu nguồn phân biệt.
- Loại đại lượng: tiền, lượt hay mô tả.
- Đơn vị, tiền tệ và quy ước độ chính xác.
- Thời điểm nguồn chốt số đã sử dụng.
- Ý nghĩa của số lũy kế, các loại khoản đã bao gồm hoặc loại trừ.

Nếu chưa biết khoản đang xử lý ở cơ sở có nằm trong số nguồn phản hồi hay chưa, hệ thống phải ghi “chưa xác định quan hệ”, không cộng hoặc trừ để tạo một số “còn lại thực tế”.

## 3. Tách đối tượng y tế khỏi dữ liệu quyền lợi

| Đối tượng | Vai trò trong tình huống | Quan hệ với bản xác nhận |
|---|---|---|
| Hồ sơ người bệnh | Định danh người tại cơ sở, ví dụ PAT-SIM-031 | Dùng liên kết có kiểm chứng với định danh người thụ hưởng ở nguồn |
| Lịch hẹn | Giữ thông tin đặt lịch, ví dụ APT-SIM-031 | Có thể là ngữ cảnh yêu cầu thông tin, không chứng minh đã sử dụng quyền lợi |
| Lượt khám | Ghi nhận lần tiếp nhận, ví dụ ENC-SIM-031 | Liên kết ngữ cảnh vận hành, không thay cho kỳ hạn mức |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ, ví dụ ORD-SIM-031 | Không tự động là khoản đã được nguồn bảo hiểm ghi nhận |
| Kết quả | Sản phẩm nghiệp vụ có thể có nhiều phiên bản | Thay phiên bản kết quả không tự sửa số lũy kế quyền lợi |
| Bản xác nhận quyền lợi | Ảnh chụp dữ liệu tại nguồn ngoài, ví dụ SNAP-SIM-032 | Có phạm vi, thời điểm và quan hệ phiên bản riêng |
| Hồ sơ viện phí và chứng từ | Theo dõi khoản đã ghi nhận theo quy trình riêng | Không đồng nhất với hạn mức hoặc số đã sử dụng ở nguồn ngoài |

Một phản hồi có thể được tra cứu trong ngữ cảnh một lượt khám nhưng mô tả mức sử dụng của cả kỳ, kể cả dữ liệu ngoài cơ sở. Vì vậy không gắn nhãn “đã dùng tại lượt khám này” cho một số lũy kế toàn kỳ.

## 4. Hồ sơ dữ liệu tối thiểu của một bản xác nhận

Mô hình sau là đề xuất nội bộ cho bài tập, không phải cấu trúc FHIR hay quy định bắt buộc áp dụng tại mọi cơ sở.

| Nhóm | Trường gợi ý | Câu hỏi phải trả lời |
|---|---|---|
| Định danh bản tin | snapshotId, requestId, sourceResponseId | Phản hồi này thuộc yêu cầu nào; đã nhận trước đó chưa? |
| Nguồn | sourceOrganization, sourceChannel, evidenceRef | Ai xác nhận; có thể truy vết bằng chứng nào? |
| Chủ thể | beneficiaryRef, coverageRef, patientLinkVersion | Quyền lợi của ai; liên kết hồ sơ đã được duyệt chưa? |
| Chương trình | planId, planVersion | Nguồn đang áp dụng mô tả nào? |
| Phạm vi | benefitCode, codeSystem, scopeVersion, beneficiaryScope, networkScope | Hai số có thuộc cùng một phạm vi không? |
| Kỳ | periodStart, periodEnd, periodConvention | Ngày bắt đầu và kết thúc được hiểu thế nào? |
| Thời gian | dataAsOf, sourceIssuedAt, receivedAt, verifiedAt | Chốt số, phát hành, nhận và kiểm tra khác nhau ra sao? |
| Đại lượng | valueType, unit, currency, capValue, usedValue | Có thể so sánh bằng phép toán không? |
| Ngữ nghĩa | utilizationDefinitionRef, inclusionStatus | Số đã sử dụng bao gồm những loại khoản nào? |
| Phiên bản | sourceRevision, supersedesRef, contentFingerprint | Có thay thế bản nào; nguồn có xác nhận quan hệ thay thế không? |
| Kiểm soát nội bộ | reviewState, reviewer, reason, displayEligible | Bản này có được dùng để hiển thị theo quy trình nội bộ không? |

Không yêu cầu người dùng điền thêm dữ liệu lâm sàng chỉ để hoàn thiện bảng hạn mức. Bằng chứng có thể được lưu ở kho giới hạn truy cập; màn hình nghiệp vụ chỉ giữ tham chiếu cần thiết, tránh sao chép toàn bộ phản hồi chứa dữ liệu không liên quan.

### Phân biệt bốn mốc thời gian

- **dataAsOf:** mốc mà số liệu tại nguồn được chốt.
- **sourceIssuedAt:** lúc nguồn phát hành phản hồi.
- **receivedAt:** lúc hệ thống cơ sở nhận được phản hồi.
- **verifiedAt:** lúc hoàn tất kiểm tra nội bộ đối với phản hồi.

receivedAt muộn hơn không chứng minh số liệu mới hơn. verifiedAt mới hơn cũng không làm thay đổi dataAsOf. Quy định “cần làm mới sau bao lâu” phải do đơn vị nghiệp vụ thống nhất cho từng ngữ cảnh; không tự đặt một thời hạn chung cho mọi bảo hiểm.

## 5. Quy trình tiếp nhận và đối chiếu

```mermaid
flowchart TD
    A["Nhận phản hồi và bằng chứng nguồn"] --> B["Đối chiếu yêu cầu và người thụ hưởng"]
    B --> C{"Đúng chủ thể và phạm vi?"}
    C -- Không hoặc thiếu --> H["Đưa vào hàng chờ xác minh"]
    C -- Có --> D["Kiểm tra kỳ, đơn vị, thời điểm và ngữ nghĩa"]
    D --> E{"Đủ điều kiện đối chiếu?"}
    E -- Không --> H
    E -- Có --> F["Đối chiếu trùng bản tin và quan hệ phiên bản"]
    F --> G{"Có mâu thuẫn chưa giải quyết?"}
    G -- Có --> H
    G -- Không --> I["Lưu bản bất biến và cập nhật con trỏ hiển thị"]
    I --> J["Hiển thị số nguồn, chênh lệch nếu phù hợp và cảnh báo"]
    H --> K["Ghi lý do, người phụ trách và yêu cầu làm rõ"]
```

### Bước 1. Tạo ngữ cảnh yêu cầu

Ghi rõ người thụ hưởng, chương trình, phạm vi quyền lợi, ngày dịch vụ dự kiến nếu cần và mục đích tra cứu. Tránh gửi yêu cầu thứ hai chỉ vì người dùng bấm lặp. Nếu phải gửi lại, có liên kết với yêu cầu trước để không nhầm hai phản hồi thành hai khoản sử dụng.

### Bước 2. Nhận phản hồi nguyên gốc

Lưu nguồn, mã phản hồi, thời điểm nhận và tham chiếu nội dung nguyên gốc theo quyền truy cập. Chỉ tiếp nhận qua kênh được quy trình cho phép. Ảnh chụp do người bệnh đưa hoặc bản nhập tay chưa có bằng chứng phù hợp phải có trạng thái riêng, không tự ngang hàng với phản hồi nguồn đã xác thực.

### Bước 3. Kiểm tra phạm vi trước số tiền

Đối chiếu người thụ hưởng và chương trình trước, sau đó mới tới nhóm quyền lợi, kỳ, đơn vị và ngữ nghĩa. Tên người giống nhau không đủ xác định chủ thể. Nếu phản hồi trả cho nhóm gia đình nhưng yêu cầu đang xét cá nhân, phải làm rõ, không chia đều hạn mức.

### Bước 4. Đối chiếu phiên bản

Quy tắc phiên bản của bài tập:

1. Cùng sourceResponseId, cùng revision và cùng nội dung: bản truyền lại; không tạo hiệu ứng nghiệp vụ mới.
2. Cùng định danh và revision nhưng khác nội dung: xung đột; giữ bằng chứng cả hai lần nhận, không âm thầm chọn một bản.
3. Cùng phạm vi nhưng phản hồi cũ đến muộn: lưu lịch sử, không làm lùi bản hiện hành.
4. Bản sửa cùng dataAsOf chỉ thay bản cũ khi quan hệ sửa/thay thế được nguồn xác nhận và người có quyền hoàn tất kiểm tra.
5. Hai nguồn khác nhau chưa có quy tắc ưu tiên được thống nhất: đưa đối chiếu, không mặc định chọn số nhỏ hơn, số lớn hơn hoặc số vừa nhận.
6. Khác kỳ hoặc phạm vi: là chuỗi riêng, không phải hai phiên bản của cùng số liệu.

Hệ thống nên tách “bản gần nhất đủ kiểm tra”, “bản nguồn bị thay thế” và “khả năng dùng trong ngữ cảnh hiện tại”. Một bản được giữ để xem lịch sử không nhất thiết đủ mới hoặc đủ phù hợp để hỗ trợ lượt tiếp nhận mới.

### Bước 5. Hiển thị và bàn giao

Màn hình nêu rõ bản nguồn nào, số liệu chốt lúc nào, phạm vi nào và điểm nào còn chờ đối chiếu. Bàn giao sang luồng viện phí chỉ chuyển thông tin có nguồn và trạng thái; không tự sinh quyết định phân bổ viện phí hoặc lệnh thu tiền.

## 6. Quy tắc so sánh và chênh lệch số học

### 6.1. Điều kiện cho phép tính

Chỉ tạo chênh lệch khi:

- Hạn mức và số đã sử dụng cùng phạm vi, cùng kỳ và cùng chủ thể.
- Hai giá trị là số cùng loại, cùng đơn vị hoặc tiền tệ; không tự quy đổi.
- Ngữ nghĩa được xác nhận cho phép lấy hạn mức trừ số đã sử dụng.
- Hai số thuộc cùng bản xác nhận hoặc nguồn xác nhận rõ khả năng ghép theo cùng thời điểm.
- Không có mâu thuẫn chưa giải quyết làm mất ý nghĩa phép so sánh.
- Không bị rút xác nhận và đáp ứng yêu cầu độ mới của ngữ cảnh đang dùng.

```text
D = C - U

C: hạn mức theo bản xác nhận phù hợp
U: số đã sử dụng theo cùng ngữ cảnh được xác nhận
D: chênh lệch số học, không phải khoản chi trả được duyệt
```

Không dùng D để tự quyết định một dịch vụ cụ thể có được bảo hiểm hay không. Bài không cung cấp công thức tính phần bảo hiểm hoặc người bệnh chịu.

### 6.2. Các tình huống không được “sửa cho đẹp”

| Tình huống | Xử lý phù hợp trong thiết kế |
|---|---|
| Có C, thiếu U | Hiển thị U là chưa được cung cấp; D không xác định |
| C theo VND, U theo lượt | Không thực hiện phép trừ |
| C của kỳ mới, U của kỳ trước | Tách kỳ; chờ dữ liệu phù hợp |
| U lớn hơn C | Giữ giá trị nguồn, đưa cảnh báo đối chiếu; không tự cắt U về C |
| Nguồn ghi giá trị bằng văn bản | Hiển thị theo nguồn, không ép thành số |
| Khoản nội bộ đang chờ chưa rõ có trong U | Hiển thị riêng, không cộng/trừ vào U hoặc D |
| Phản hồi bị rút xác nhận | Giữ lịch sử và lý do, bỏ quyền dùng làm bản hiện hành |
| Hết thời hạn làm mới của ngữ cảnh | Gắn nhãn cần cập nhật, không thay bằng số 0 |

Nếu U lớn hơn C, có thể có khác biệt định nghĩa, điều chỉnh hoặc lỗi dữ liệu cần làm rõ. Bài không giả định nguyên nhân. Nếu hiển thị hiệu số âm phục vụ đối chiếu thì phải ghi rõ là số học bất thường, không phải khoản người bệnh đang nợ.

## 7. Sản phẩm mẫu: phản hồi đến muộn và bản sửa

### 7.1. Dữ kiện gốc

Cơ sở giả lập CS-SIM-01 tiếp nhận PAT-SIM-031, đã có liên kết được duyệt tới người thụ hưởng BEN-SIM-031 ở nguồn BH-SIM-A.

Phạm vi xác nhận của bài tập:

- Chương trình PLAN-SIM-A, phiên bản P3.
- Nhóm quyền lợi BEN-GRP-A, hệ mã nội bộ SIM-BEN, phiên bản S2.
- Phạm vi cá nhân BEN-SIM-031, cơ sở CS-SIM-01.
- Kỳ từ 01/01/2027 đến hết 31/12/2027, múi giờ +07:00 theo xác nhận mô phỏng.
- Loại giá trị là tiền, tiền tệ VND, đơn vị nguyên VND.
- Hạn mức 12.000.000 VND.
- Nguồn xác nhận U là số lũy kế toàn kỳ cho đúng phạm vi trên. Khoản nội bộ đang chờ WIP-SIM-08 chưa nằm trong U của các bản được liệt kê.
- Các mốc, revision và quan hệ thay thế trong bảng được nguồn mô phỏng xác nhận bằng bằng chứng EV-SIM-031.
- Trong bài tập, bộ phận nghiệp vụ đã xác nhận các bản ngày 18/03 phù hợp để hiển thị trong phiên đối chiếu này. Không suy rộng thành thời hạn làm mới chung.

Không có dữ kiện về phê duyệt một dịch vụ cụ thể hoặc phân bổ viện phí.

| Bản nguồn | Thời điểm chốt +07:00 | Thời điểm nhận +07:00 | Revision | U, VND | Thông tin phiên bản |
|---|---|---|---|---:|---|
| RESP-SIM-031 | 18/03/2027 08:00 | 18/03/2027 08:02 | r1 | 7.200.000 | Bản đầu của mốc 08:00 |
| RESP-SIM-030 | 17/03/2027 17:00 | 18/03/2027 08:04 | r1 | 6.900.000 | Phản hồi cũ đến muộn |
| RESP-SIM-032 | 18/03/2027 08:00 | 18/03/2027 08:06 | r2 | 7.000.000 | Bản sửa thay RESP-SIM-031, nguồn nêu đã loại một ghi nhận trùng 200.000 |

Trong bài tập này, nguồn dùng revision theo chuỗi phạm vi và thời điểm chốt, đồng thời chỉ rõ supersedesRef; không so thứ tự revision giữa các chuỗi khác nhau.

Cơ sở còn có WIP-SIM-08 trị giá 600.000 VND đang xử lý nội bộ, được xác nhận là chưa có trong U. Đây không phải khoản giữ chỗ tại nguồn và chưa có quyết định trách nhiệm chi trả. Không lấy 600.000 VND để điều chỉnh số nguồn.

### 7.2. Diễn biến và kết quả đúng

**Tại 08:02:** kiểm tra RESP-SIM-031 xong, lưu SNAP-SIM-031. Chênh lệch số học của bản này là:

```text
12.000.000 - 7.200.000 = 4.800.000 VND
```

**Tại 08:04:** RESP-SIM-030 đến sau nhưng chốt số sớm hơn. Lưu như bản lịch sử của mốc 17/03. Bản đang hiển thị không đổi. Không cộng 6.900.000 với 7.200.000 vì đây là các ảnh chụp lũy kế, không phải các khoản phát sinh độc lập.

**Tại 08:06:** lưu RESP-SIM-032 vào hàng kiểm tra bản sửa. Trong lúc chưa hoàn tất kiểm tra, màn hình phải báo có bản sửa chờ xác minh; không tiếp tục trình bày bản cũ như thể không có vấn đề. Sau khi kiểm tra liên kết thay thế và bằng chứng nguồn, đánh dấu SNAP-SIM-031 bị thay thế, chuyển con trỏ hiển thị tới SNAP-SIM-032.

Chênh lệch số học theo bản sửa:

```text
12.000.000 - 7.000.000 = 5.000.000 VND
```

Chênh lệch tăng 200.000 VND vì nguồn sửa U, không phải vì cơ sở tự hoàn tiền hoặc có quyền tạo thêm quyền lợi. Không lấy giá trị 5.000.000 VND để kết luận bảo hiểm sẽ thanh toán cho một chỉ định mới. WIP-SIM-08 vẫn hiển thị riêng là khoản nội bộ đang chờ đối chiếu.

### 7.3. Ví dụ nội dung màn hình

```text
Quyền lợi giả lập: BEN-GRP-A / PLAN-SIM-A P3
Phạm vi: BEN-SIM-031, cá nhân, CS-SIM-01
Kỳ: 01/01/2027 đến hết 31/12/2027 (+07:00)
Nguồn: BH-SIM-A | Phản hồi: RESP-SIM-032 r2
Số liệu chốt: 18/03/2027 08:00 (+07:00)

Hạn mức theo nguồn:                  12.000.000 VND
Số đã sử dụng theo nguồn:             7.000.000 VND
Chênh lệch số học theo xác nhận:       5.000.000 VND
Khoản nội bộ đang chờ, chưa vào U:       600.000 VND

Bản sửa thay RESP-SIM-031; lịch sử được giữ lại.
Thông tin này không phải phê duyệt chi trả hoặc số phải thu.
Trách nhiệm bảo hiểm/người bệnh/bên khác: chưa được xác nhận
trong phạm vi bản thông tin này.
```

### 7.4. Tiêu chí nghiệm thu của ca

- RESP-SIM-030 nhận sau không làm lùi mốc chốt của bản đang hiển thị.
- Phản hồi truyền lại không tăng U và không tạo hai bản nghiệp vụ hiệu lực.
- Bản sửa chỉ có hiệu lực hiển thị sau khi kiểm tra quan hệ thay thế.
- Có thể mở lịch sử để thấy 7.200.000, 7.000.000 và lý do sửa; không ghi đè mất bản cũ.
- Không cộng các ảnh chụp lũy kế.
- WIP-SIM-08 không tự cộng vào U hoặc trừ vào D.
- Không có số “bảo hiểm phải trả” hoặc “người bệnh phải trả” được sinh từ D.
- Mọi thao tác xem, xác minh và chuyển bản hiển thị đều có người thực hiện hoặc dịch vụ thực hiện, thời điểm và lý do.

### 7.5. Các quyết định thiết kế và lý do

1. **Khóa chuỗi theo ngữ cảnh, không theo hồ sơ cơ sở:** ghép người thụ hưởng, chương trình/phiên bản, nhóm quyền lợi, kỳ, phạm vi và đơn vị. Nhờ vậy gộp PAT-SIM-031 với hồ sơ trùng không cộng hai lần cùng ảnh chụp, nhưng vẫn giữ được hai chuỗi thực sự khác kỳ hoặc khác phạm vi.
2. **Bản nguồn bất biến, con trỏ hiển thị có kiểm soát:** giữ SNAP-SIM-031 và SNAP-SIM-032, chỉ thay con trỏ sau kiểm tra. Thiết kế này tái hiện được con số đã thấy trước và sau bản sửa mà không biến nhân viên cơ sở thành người sửa U của nguồn.
3. **Tách thời điểm và ngữ nghĩa trước phép tính:** RESP-SIM-030 không thể thắng chỉ vì nhận sau; WIP-SIM-08 không đi vào U chỉ vì có số tiền. Điều kiện đối chiếu được lưu cùng kết quả tính để giải thích vì sao đã hiển thị 5.000.000 VND.
4. **Tách trạng thái thông tin khỏi trách nhiệm viện phí:** bản tóm tắt chỉ bàn giao mã bản nguồn, phạm vi, thời điểm chốt và cảnh báo. Những phần bảo hiểm/người bệnh/bên khác chịu vẫn là “chưa xác nhận”; không có dòng phải thu, hoàn tiền hay quyết định chi trả được tạo ra từ sản phẩm này.

### 7.6. Bộ kiểm thử nghiệm thu đầu-cuối và nhánh ngoại lệ

| Mã | Given: dữ kiện đầu vào | When: biến cố | Then: đầu ra kiểm chứng được |
|---|---|---|---|
| AC-01 | Liên kết BEN-SIM-031 đã được duyệt; RESP-SIM-031 phù hợp phiên đối chiếu | Chuyên viên hoàn tất kiểm tra bản đầu | Lưu SNAP-SIM-031 cùng EV-SIM-031; hiển thị C = 12.000.000, U = 7.200.000, D = 4.800.000 VND với nhãn số học |
| AC-02 | SNAP-SIM-031 đang là bản hiển thị | RESP-SIM-030 nhận muộn | Lưu lịch sử mốc 17/03; con trỏ không lùi; không cộng hai U |
| AC-03 | RESP-SIM-032 có bằng chứng sửa thay RESP-SIM-031 | Người có quyền kiểm tra xong bản sửa | Chuyển con trỏ sang SNAP-SIM-032; U = 7.000.000, D = 5.000.000 VND; WIP 600.000 hiển thị riêng; giữ cả bản cũ và nhật ký chuyển |
| AC-04 | SNAP-SIM-032 đã nhận và kiểm tra | Cùng mã phản hồi, revision và nội dung được truyền lại | Ghi nhận lần nhận kỹ thuật, không tạo thêm bản nghiệp vụ hiệu lực, không thay U/D và không cộng số tiền |
| AC-05 | Nhánh ngoại lệ độc lập: có phản hồi tự nhận là bản sửa nhưng thiếu bằng chứng thay thế | Hệ thống đối chiếu với bản đang hiển thị | Giữ hai bằng chứng, đưa bản mới vào hàng chờ; bản cũ có cảnh báo mâu thuẫn, không tiếp tục dùng như dữ liệu không có nghi vấn; không suy trách nhiệm chi trả |
| AC-06 | Nhân viên tiếp nhận chỉ có quyền xem tóm tắt | Yêu cầu sửa trực tiếp U hoặc mở bằng chứng ngoài phạm vi được cấp | Từ chối thao tác; ghi sự kiện kiểm soát truy cập, không ghi nguyên dữ liệu nguồn vào nhật ký kỹ thuật |

Đầu ra bàn giao của ca gồm ba bản nguồn và quan hệ phiên bản, tóm tắt màn hình ở mục 7.3, trạng thái kiểm tra, tham chiếu EV-SIM-031 và lịch sử thao tác. AC-05 chỉ là nhánh kiểm thử giả lập riêng, không thay dữ kiện bản sửa có đủ chứng cứ trong ca chính. Mỗi sự kiện đổi con trỏ có mã sự kiện, chủ thể thực hiện, thời điểm, bản trước/sau và lý do để đối chiếu lại; quyền đọc lịch sử vẫn theo ma trận ở mục 9.

## 8. Liên hệ các biến cố vận hành thường gặp

### 8.1. Đặt trùng lịch

Hai lịch APT-SIM-031 và APT-SIM-032 trùng người, thời gian và dịch vụ dự kiến. Nhân viên xử lý lịch trùng theo quy trình lịch hẹn. Dù còn hai lịch, U vẫn là số nguồn đã xác nhận; không nhân đôi mức đã sử dụng. Hủy một lịch cũng không tự hoàn hạn mức. Nếu nguồn có cơ chế giữ chỗ riêng thì cần một nghiệp vụ được xác nhận riêng; tình huống này không giả định có cơ chế đó.

### 8.2. Gộp hồ sơ người bệnh trùng

PAT-SIM-031 và PAT-SIM-099 nghi trùng. Chỉ sau khi người có quyền duyệt mới thực hiện liên kết/gộp theo quy trình, giữ lịch sử định danh và bản liên kết cũ. Hai bản tra cứu cho cùng BEN-SIM-031 không trở thành hai quyền lợi để cộng hạn mức. Nếu hai hồ sơ đang gắn với hai định danh thụ hưởng khác nhau, dừng đối chiếu và làm rõ, không sửa mã để ép khớp.

### 8.3. Hủy dịch vụ đã thu tiền

ORD-SIM-031 bị hủy sau khi cơ sở đã ghi nhận thu 300.000 VND. Đây là dữ liệu giả lập của luồng viện phí, không phải hướng dẫn thực hiện hoàn tiền. Quy trình hủy và hồ sơ điều chỉnh/hoàn tiền được theo dõi riêng, có tham chiếu chứng từ gốc và người phê duyệt phù hợp.

Tại màn hình hạn mức, vẫn giữ U theo bản xác nhận hiện hành. Không tự giảm U 300.000 VND dù nội bộ đã duyệt hủy, kể cả khi hồ sơ hoàn tiền nội bộ có trạng thái hoàn tất. Chỉ bản nguồn mới có phạm vi phù hợp mới cho biết nguồn đã điều chỉnh số lũy kế ra sao. Bằng chứng nội bộ và bằng chứng nguồn phải phân biệt được.

### 8.4. Điều chỉnh kết quả có lưu vết

Kết quả RES-SIM-031 v2 thay v1 do sửa thông tin hành chính trong dữ liệu giả lập, có người phê duyệt và lý do. Giữ hai phiên bản và liên kết tới cùng chỉ định. Việc này không mặc nhiên hủy dịch vụ, thay chứng từ hay thay U. Nếu phát sinh nhu cầu đối chiếu quyền lợi, tạo việc kiểm tra có tham chiếu kết quả đúng phiên bản; không xóa lịch sử để làm các con số “khớp”.

## 9. Trách nhiệm tài chính và quyền truy cập

### 9.1. Không suy trách nhiệm chi trả từ hạn mức

Bảng quyền lợi cần tách ít nhất các nhóm sau:

| Dữ liệu | Trạng thái trong ca | Ai/luồng nào xác nhận tiếp |
|---|---|---|
| C và U theo phạm vi | Có phản hồi nguồn mô phỏng | Bộ phận quyền lợi kiểm tra bản nguồn |
| Khoản WIP-SIM-08 | Đang xử lý nội bộ | Bộ phận đối chiếu theo quy trình đã thống nhất |
| Phần bảo hiểm chịu cho từng dòng viện phí | Chưa có xác nhận trong bài | Luồng phân bổ viện phí dùng chứng cứ phù hợp riêng |
| Phần người bệnh chịu | Chưa xác định từ dữ liệu bài này | Luồng phân bổ viện phí; không lấy phần còn thiếu làm mặc định |
| Phần bên khác chịu | Chưa xác định | Luồng đối chiếu bên liên quan nếu được giao |
| Tiền đã thu hoặc đã hoàn | Theo chứng từ của luồng riêng | Bộ phận có quyền đối chiếu chứng từ |

“Chưa xác định” khác 0. Không được hiển thị 0 VND ở phần người bệnh chịu chỉ vì còn chênh lệch hạn mức dương. Cũng không được chuyển toàn bộ sang người bệnh chỉ vì phản hồi lỗi hoặc hết thời hạn làm mới.

### 9.2. Ma trận quyền gợi ý cho hệ thống giả lập

| Vai trò | Quyền cần thiết | Hạn chế |
|---|---|---|
| Tiếp nhận | Xem tóm tắt cần cho lượt đang xử lý, yêu cầu làm mới theo quyền | Không sửa C/U, không xem bằng chứng ngoài nhu cầu |
| Chuyên viên quyền lợi | Đối chiếu phản hồi, ghi nhận mâu thuẫn, liên kết bằng chứng | Không tự sửa số nguồn cho khớp dự kiến |
| Người duyệt dữ liệu | Duyệt liên kết chủ thể và bản sửa theo phân công | Không xóa dấu vết bản cũ |
| Bộ phận viện phí | Xem bản tham chiếu và trạng thái để đối chiếu luồng tài chính | Không dùng D làm lệnh thu hoặc hoàn |
| Quản trị tích hợp | Xử lý bản tin trùng, lỗi định dạng và truyền lại theo quyền | Không tự quyết định quyền lợi |
| Kiểm tra nội bộ | Đọc lịch sử theo phạm vi được cấp | Không được mặc nhiên truy cập toàn bộ hồ sơ lâm sàng |

Nhật ký cần đủ truy vết ai đã xem hoặc thay trạng thái dữ liệu nào, khi nào và phục vụ việc gì. Không ghi nguyên phản hồi nhạy cảm vào nhật ký kỹ thuật mở rộng cho mọi người. Khi xuất báo cáo, áp dụng cùng giới hạn phạm vi và kiểm tra người nhận.

## Lỗi thường gặp và cách sửa

| Sai sót | Hậu quả nghiệp vụ | Cách sửa yêu cầu |
|---|---|---|
| Đặt nhãn “còn được chi” cho C - U | Biến số học thành cam kết không có chứng cứ | Dùng nhãn chênh lệch số học và nêu giới hạn |
| Nhận phản hồi cuối cùng là chọn làm hiện hành | Bản cũ đến muộn làm lùi số liệu | Kiểm tra dataAsOf, revision và quan hệ thay thế |
| Cộng U của hai lần tra cứu | Nhân đôi số lũy kế | Tách ảnh chụp khỏi biến động phát sinh |
| Dùng một cột trạng thái “hợp lệ” cho mọi việc | Lẫn tính xác thực, độ mới và khả năng dùng theo ngữ cảnh | Tách các chiều trạng thái và lý do |
| Xem thiếu U như U = 0 | Tạo chênh lệch giả | Biểu diễn thiếu dữ liệu rõ ràng |
| Trừ khoản chờ vào D | Giả định đã giữ chỗ hoặc đã chi | Giữ khoản chờ riêng, xác minh quan hệ với U |
| Lấy hạn mức cá nhân ghép U gia đình | Tạo phép trừ sai phạm vi | So khóa phạm vi trước khi so số |
| Gộp hồ sơ rồi cộng hạn mức hai hồ sơ | Tăng quyền lợi giả | Duyệt liên kết định danh và khử trùng bản nguồn |
| Xóa bản cũ sau khi sửa | Không chứng minh được số đã hiển thị trước đó | Giữ bản bất biến và quan hệ thay thế |
| Tự giảm U khi hủy dịch vụ hoặc sửa kết quả | Dữ liệu cơ sở khác dữ liệu nguồn | Chờ bản xác nhận nguồn phù hợp, không sửa hộ nguồn |

## Bài thực hành

Mỗi bài dưới đây độc lập, không cộng vào ca ở mục 7.

### Bài 1. Nhận diện phép so sánh sai

Nguồn mô phỏng xác nhận:

- Bản A: hạn mức 8.000.000 VND, phạm vi cá nhân, kỳ 2027, nhóm G-A.
- Bản B: số đã sử dụng 3.000.000 VND, phạm vi gia đình, kỳ 2027, nhóm G-A.
- Bản C: số đã sử dụng 5 lượt, phạm vi cá nhân, kỳ 2027, nhóm G-A.
- Bản D: số đã sử dụng chưa được cung cấp, phạm vi cá nhân, kỳ 2027, nhóm G-A.

Hãy giải thích vì sao chưa được tính chênh lệch của A với B, C hoặc D. Viết một câu hiển thị phù hợp cho từng tình huống.

### Bài 2. Thiết kế bằng chứng cho bản sửa

Nguồn mô phỏng gửi bản X có U = 2.000.000 VND, sau đó gửi bản Y cùng mốc chốt có U = 1.800.000 VND nhưng không có liên kết thay thế. Các thuộc tính còn lại giống nhau. Liệt kê dữ kiện cần làm rõ, trạng thái tạm thời của Y và cách cảnh báo về X trong khi chờ. Không tự chọn một trong hai số là đúng.

### Bài 3. Hủy dịch vụ và gộp hồ sơ

Một dịch vụ đã thu tiền bị hủy. Cùng lúc, hai hồ sơ tại cơ sở được duyệt gộp về một người thụ hưởng. Hãy mô tả:

1. Đối tượng nào cần giữ lịch sử.
2. Vì sao không thể giảm U bằng số đã thu.
3. Vì sao không được cộng hạn mức từ hai hồ sơ.
4. Thông tin nào được bàn giao cho bộ phận quyền lợi mà không đưa thêm nội dung lâm sàng.

### Bài 4. Thiết kế đối chiếu số học bất thường và phân quyền

Ca độc lập tại CS-SIM-09 cho BEN-SIM-090, chương trình PLAN-SIM-Q phiên bản Q1, nhóm G-Q, phạm vi cá nhân/cơ sở CS-SIM-09, kỳ từ 01/01/2028 đến hết 31/12/2028 (+07:00). Trong một bản phản hồi giả lập R-Q1 chốt lúc 09:00 ngày 04/04/2028, nguồn xác nhận C = 10.000.000 VND và U = 10.300.000 VND cùng phạm vi, đơn vị nguyên VND và định nghĩa lũy kế. Danh tính, nguồn và bằng chứng E-Q1 đã được kiểm tra, nhưng U lớn hơn C là bất thường chưa được làm rõ. Khoản WIP-Q trị giá 250.000 VND được nguồn xác nhận chưa nằm trong U. Tiếp nhận chỉ được xem tóm tắt; chuyên viên quyền lợi được lập việc đối chiếu và liên kết bằng chứng, không được sửa C/U.

Hãy tạo: (a) bản tóm tắt 5–7 dòng giữ nguyên C/U và tách WIP, (b) bốn tiêu chí Given–When–Then cho hiển thị bất thường, xử lý WIP, ngăn sửa U và bàn giao viện phí, (c) danh sách tối thiểu sáu thuộc tính nhật ký/bằng chứng cần giữ. Nếu trình bày hiệu số âm thì phải ghi là phép tính phục vụ đối chiếu, không phải số được sử dụng tiếp hay khoản người bệnh đang nợ. Không được tự kết luận nguyên nhân sai lệch hoặc phân bổ khoản phải trả.

<details>
<summary>Đáp án gợi ý cho Bài 1–4, chỉ mở sau khi tự làm</summary>

- **Bài 1:** B khác chủ thể áp dụng; C khác loại đại lượng; D thiếu giá trị. Cả ba đều không đủ điều kiện thực hiện phép trừ. Nhãn có thể là “Khác phạm vi cá nhân/gia đình”, “Không cùng đơn vị để đối chiếu”, “Số đã sử dụng chưa được cung cấp”. Không hiển thị D = 8.000.000 VND cho bản D.
- **Bài 2:** Cần mã phản hồi, định danh chuỗi, revision, nguồn/bằng chứng, quan hệ sửa hay phản hồi độc lập và lý do chênh lệch. Y ở trạng thái chờ làm rõ, giữ cả hai bản. X phải có cảnh báo đang có mâu thuẫn chưa giải quyết; không trình bày như dữ liệu hiện hành đã hết nghi vấn. Việc dùng tiếp theo ngữ cảnh phải tuân theo quy trình nội bộ đã thống nhất.
- **Bài 3:** Giữ lịch sử hai hồ sơ, quyết định gộp, phiên bản liên kết người thụ hưởng, chỉ định, chứng từ hủy/điều chỉnh và các bản xác nhận nguồn. Thu/hoàn nội bộ không chứng minh thay đổi số lũy kế nguồn. Hai hồ sơ không tạo hai quyền lợi. Bàn giao mã chủ thể, phạm vi, mã chỉ định/chứng từ cần đối chiếu, thời điểm, trạng thái và tham chiếu bằng chứng theo quyền, không chép cả hồ sơ kết quả.

- **Bài 4:** Một tóm tắt đạt yêu cầu là:

  ```text
  BEN-SIM-090 | PLAN-SIM-Q Q1 | G-Q | cá nhân, CS-SIM-09
  Kỳ 01/01/2028–hết 31/12/2028 (+07:00); R-Q1; bằng chứng E-Q1
  Số liệu chốt 04/04/2028 09:00 (+07:00)
  C theo nguồn: 10.000.000 VND; U theo nguồn: 10.300.000 VND
  Cảnh báo U lớn hơn C: chờ làm rõ, chưa dùng như số khả dụng
  WIP-Q: 250.000 VND, chưa vào U; không phải giữ chỗ tại nguồn
  Bảo hiểm/người bệnh/bên khác chịu: chưa xác nhận; không tạo khoản phải thu
  ```

  Nếu màn hình đối chiếu có hiển thị phép trừ thì 10.000.000 - 10.300.000 = -300.000 VND chỉ là hiệu số âm bất thường, không phải nghĩa vụ thanh toán. Bốn tiêu chí: **(1)** Given R-Q1 có U > C, When mở tóm tắt, Then giữ nguyên hai số, cảnh báo và lập việc đối chiếu, không cắt U về C; **(2)** Given WIP-Q chưa nằm trong U, When bàn giao, Then hiển thị riêng 250.000 VND, không trừ/cộng vào số nguồn; **(3)** Given vai trò không được sửa U, When yêu cầu cập nhật U, Then từ chối, dữ liệu bất biến và có sự kiện truy cập; **(4)** Given chưa có xác nhận phân bổ, When luồng viện phí nhận thông tin, Then phần từng bên là chưa xác nhận, không tự tạo thu/hoàn. Giữ ít nhất mã phản hồi, phạm vi/phiên bản liên kết chủ thể, dataAsOf, tham chiếu E-Q1, trạng thái/lý do đối chiếu, người thực hiện, thời điểm thao tác và mã sự kiện. Các đầu ra này giữ được tính truy vết mà không giả định vì sao U vượt C.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng tên người bệnh và tên nhóm quyền lợi vẫn chưa đủ để ghép C với U?
2. receivedAt và verifiedAt mới hơn có làm số liệu nguồn mới hơn không? Vì sao?
3. U = 0 và U chưa được cung cấp khác nhau thế nào khi hiển thị chênh lệch?
4. Vì sao C - U dương không chứng minh phần người bệnh chịu bằng 0?
5. Phân biệt “truyền lại cùng một ảnh chụp” với “nguồn phát hành bản sửa”. Vì sao hai trường hợp không được xử lý giống nhau?
6. Sửa một kết quả hoặc hoàn tất hồ sơ hủy dịch vụ tại cơ sở có tự làm U của nguồn giảm không? Cần bằng chứng nào để thay thông tin U?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Tên có thể giống nhau dù khác người thụ hưởng, chương trình, phạm vi cá nhân/gia đình, kỳ hoặc đơn vị. Cần khóa ngữ cảnh và liên kết chủ thể đã được kiểm tra để không tạo phép trừ giữa các chuỗi không liên quan.
2. Không. Hai mốc đó chỉ phản ánh lúc nhận và lúc kiểm tra; dataAsOf mới mô tả lúc nguồn chốt số. Bản cũ có thể đến muộn, còn kiểm tra muộn không làm dữ liệu tự được cập nhật.
3. U = 0 là giá trị nguồn đã nêu trong ngữ cảnh phù hợp; U chưa được cung cấp là thiếu dữ kiện. Trường hợp thiếu phải để D không xác định, không thay U bằng 0 rồi tạo chênh lệch bằng C.
4. D chỉ phản ánh chênh lệch số học của đúng bản xác nhận. Bài chưa có quyết định phân bổ cho từng dòng viện phí nên phần bảo hiểm, người bệnh và bên khác vẫn phải ghi chưa xác nhận, không biến thành các khoản 0 VND.
5. Truyền lại có cùng mã, revision và nội dung nên không tạo hiệu ứng nghiệp vụ mới; bản sửa cần chứng cứ quan hệ thay thế và kiểm tra của người có quyền trước khi chuyển con trỏ. Nhầm hai trường hợp sẽ hoặc nhân đôi dữ liệu, hoặc bỏ qua thay đổi có căn cứ.
6. Không. Đó là các vòng đời nội bộ riêng. Cần bản xác nhận mới hoặc bản sửa của nguồn có đúng phạm vi, ngữ nghĩa và quan hệ phiên bản đã được kiểm tra; giữ lịch sử thay vì sửa U bằng tiền thu/hoàn nội bộ.

</details>

## Checklist nghiệm thu

- [ ] Bản xác nhận gắn đúng người thụ hưởng và phiên bản liên kết hồ sơ đã duyệt; không dùng tên làm khóa duy nhất.
- [ ] Khóa đối chiếu có chương trình/phiên bản, nhóm quyền lợi, kỳ và phạm vi cá nhân/gia đình/cơ sở được xác nhận.
- [ ] Tách dataAsOf, sourceIssuedAt, receivedAt, verifiedAt; phản hồi cũ đến muộn không làm lùi con trỏ.
- [ ] Chỉ tính D khi C/U cùng loại, đơn vị, phạm vi, kỳ và ngữ nghĩa phù hợp; thiếu U không hiển thị như 0.
- [ ] Nhãn D là chênh lệch số học kèm nguồn và thời điểm chốt, không diễn đạt thành cam kết chi trả hoặc khoản phải thu.
- [ ] Truyền lại cùng mã/revision/nội dung không tạo hiệu ứng mới; trùng định danh nhưng khác nội dung tạo việc đối chiếu.
- [ ] Bản sửa có bằng chứng thay thế và người kiểm tra; bản cũ vẫn truy vết được, mâu thuẫn chưa xử lý có cảnh báo.
- [ ] WIP hiển thị riêng; đặt trùng lịch, gộp hồ sơ, hủy dịch vụ và sửa kết quả không tự sửa số nguồn hoặc cộng hạn mức.
- [ ] Mỗi phần bảo hiểm/người bệnh/bên khác chịu ghi đúng trạng thái chưa xác nhận nếu thiếu chứng cứ riêng; không sinh thao tác thu/hoàn.
- [ ] Kiểm thử vai trò xem, duyệt và quản trị tích hợp; có nhật ký ai/lúc nào/lý do/bản trước-sau, bằng chứng theo quyền và không sao chép nội dung lâm sàng không cần thiết.

## Kết luận

Thiết kế tốt không chỉ lưu hai con số C và U. Hệ thống cần giữ đúng chủ thể, phạm vi, thời điểm chốt, định nghĩa, bằng chứng và quan hệ phiên bản. Khi dữ liệu thiếu hoặc mâu thuẫn, kết quả đúng có thể là “cần xác minh”, thay vì một con số đẹp nhưng không có cơ sở. Chỉ bản xác nhận nguồn phù hợp mới cập nhật thông tin sử dụng quyền lợi; lịch hẹn, lượt khám, chỉ định, kết quả và chứng từ nội bộ vẫn có vòng đời riêng.

## Tài liệu tham khảo

Các liên kết dưới đây là tài liệu kỹ thuật chính thức, đã được mở để đối chiếu khái niệm. Chọn bản cố định FHIR R4 4.0.1 cho nhất quán; không trình bày đây là bản mới nhất hoặc quy định bảo hiểm tại Việt Nam.

- HL7 phân biệt phản hồi thông tin quyền lợi với phản hồi xét một yêu cầu chi trả. Bài dùng ranh giới này để tách dữ liệu tham khảo khỏi quyết định cho từng dòng viện phí. Xem [FHIR R4 CoverageEligibilityResponse, Scope and Boundaries](https://hl7.org/fhir/R4/coverageeligibilityresponse.html).
- Mô hình R4 có các thuộc tính kỳ quyền lợi, phạm vi cá nhân/gia đình, mạng lưới và các giá trị allowed[x], used[x]. Bài tham khảo cách phân biệt ngữ nghĩa đó; mô hình nội bộ và các quy tắc tính ở trên là thiết kế giả lập, không phải quy tắc do HL7 quy định. Xem [FHIR R4 CoverageEligibilityResponse, Detailed Descriptions](https://hl7.org/fhir/R4/coverageeligibilityresponse-definitions.html).
- HL7 mô tả Provenance để ghi nhận hoạt động và tác nhân tạo hoặc sửa một phiên bản dữ liệu. Bài dùng ý tưởng truy nguồn cho lịch sử xác nhận; đây không phải triển khai đầy đủ chuẩn. Xem [FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html).
