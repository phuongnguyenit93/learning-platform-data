# Tách số lượng được yêu cầu khỏi số lượng đã thực hiện

> **Trọng tâm bài học:** tách lượng đã được phê duyệt yêu cầu, lượng thực hiện đã xác nhận và lượng đủ điều kiện tính phí để giải thích được từng phần công việc. **Nguyên tắc cốt lõi:** chỉ sự kiện hợp lệ mới làm tăng lượng thực hiện; rút phần chưa làm, sửa sai dữ liệu và thu/hoàn tiền phải đi theo các sổ riêng có liên kết nguồn, quyền và lịch sử.

## Mục tiêu học tập

- Phân biệt lượng yêu cầu ban đầu, phạm vi còn hiệu lực, lượng chờ xác nhận và lượng đã được xác nhận bằng đối tượng nguồn tương ứng.
- Tính `Q_effective`, `R` và lượng còn có thể giao mới từ A, C, F, W; kiểm chứng bất biến khi xác nhận từng phần hoặc rút phần chưa làm.
- Thiết kế luồng chống gửi lặp, kiểm tra phiên bản và giải phóng giữ chỗ mà không cộng hay trừ cùng một U hai lần.
- Phân loại hủy phần chưa thực hiện, sửa sự kiện sai, làm lại thật và miễn/giảm phí; xác định quyền và bằng chứng cần cho từng trường hợp.
- Tính riêng lượng thực hiện, lượng tính phí sau làm tròn, nghĩa vụ từng bên, khoản phải thu và khoản phải hoàn trong dữ liệu giả lập.
- Viết tiêu chí chấp nhận có số liệu và kiểm tra dấu vết nối yêu cầu, thực hiện, đầu ra, điều chỉnh phí và giao dịch tiền.

## 1. Phạm vi bài học

Trong chương **Chỉ định dịch vụ**, từ “chỉ định” được dùng ở lớp đối tượng yêu cầu của hệ thống vận hành: ai yêu cầu dịch vụ nào, cho hồ sơ và lượt nào, với phạm vi bao nhiêu, ai được tiếp nhận và ai xác nhận công việc đã hoàn thành. Bài này không bàn về quyết định chuyên môn để yêu cầu một dịch vụ.

Nội dung thuộc **BUSINESS_DOMAIN_HEALTHCARE**, phục vụ phân tích vận hành từ lịch, tiếp nhận, lượt, yêu cầu dịch vụ đến kết quả, viện phí và bảo hiểm. Các kỹ thuật BA nền tảng như khai thác yêu cầu, mô hình hóa dữ liệu và viết tiêu chí chấp nhận đã nằm trong BUSINESS_ANALYSIS; ở đây tập trung áp dụng chúng cho ranh giới số lượng trong chuỗi vận hành.

Toàn bộ mã, đơn vị, giá, tỷ lệ chi trả và chứng từ bên dưới là giả lập. Dịch vụ dùng trong ca chính là công việc hành chính quy ước, không đại diện thuốc, thao tác chuyên môn, tiêu chí chỉ định, chẩn đoán hoặc điều trị. Các quy tắc thanh toán là giả định học tập, không phải quy định viện phí hay bảo hiểm áp dụng tại một cơ sở thực tế.

**Ý chính:** yêu cầu là căn cứ giao việc; sự kiện thực hiện là bằng chứng về công việc; phí là kết quả áp dụng quy tắc tài chính lên căn cứ phù hợp. Không dùng một ô `quantity` duy nhất để biểu diễn cả ba.

## 2. Vì sao một cột “Số lượng” dễ gây sai nghiệp vụ?

Giả sử một yêu cầu có 8 đơn vị công việc. Đơn vị tiếp nhận xác nhận xong 3 đơn vị và còn xử lý tiếp. Nếu phần mềm thay `quantity = 8` bằng `quantity = 3`, người đối soát không biết:

1. Ban đầu người yêu cầu giao 3 hay 8 đơn vị?
2. Có 5 đơn vị chưa làm, hay 5 đơn vị đã được hủy?
3. Có phải đã hoàn thành đủ phạm vi mới sau khi sửa yêu cầu?
4. Phí 3 đơn vị là số dự kiến, số đã chốt hay số đã thu tiền?
5. Người nào thay đổi khối lượng, theo thẩm quyền nào?

Chiều ngược lại cũng sai: giữ `quantity = 8` và đánh dấu “Hoàn tất” sau một xác nhận từng phần có thể khiến báo cáo đếm đủ 8 đơn vị, tạo phí cho cả phần chưa làm. Một khoản tạm ứng đủ cho 8 đơn vị cũng không phải bằng chứng đã thực hiện 8 đơn vị.

Cần đặt câu hỏi có đủ ngữ nghĩa: **bao nhiêu của đối tượng nào, ở trạng thái nào, dùng đơn vị gì, có hiệu lực tại thời điểm nào, do ai xác nhận?**

| Thông tin đang có | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Yêu cầu đã phát hành 8 U | Có phạm vi yêu cầu 8 U theo phiên bản được dẫn chiếu | Đã làm 8 U |
| Có lịch hoặc 8 vị trí công việc | Đã có kế hoạch phân bổ | Đã tiếp nhận hoặc đã hoàn thành |
| Đơn vị báo xong 3 U | Có khai báo chờ hoặc đã được xác nhận, tùy trạng thái | Có quyền ghi nhận thực hiện ngay nếu chưa kiểm tra trạng thái |
| Có xác nhận thực hiện hợp lệ 3 U | Có căn cứ vận hành cho 3 U | Tất cả 3 U đều được tính phí hoặc đã thu tiền |
| Đã thu tạm ứng 800.000 đồng | Có giao dịch thu với mục đích được ghi nhận | Người nộp cuối cùng phải chịu 800.000 đồng |
| Có hai phiên bản kết quả bàn giao | Có lịch sử phiên bản của một đầu ra hoặc nhiều đầu ra cần phân biệt | Đã thực hiện thêm hai đơn vị công việc |

## 3. Giữ riêng hồ sơ, lịch, lượt, yêu cầu, thực hiện và kết quả

Mô hình số lượng phải bám đúng đối tượng. Đối tượng hồ sơ định danh người sử dụng dịch vụ không thay thế lượt phục vụ; lượt không thay thế yêu cầu; yêu cầu không thay thế bằng chứng thực hiện.

| Đối tượng | Vai trò đối với số lượng | Liên kết cần giữ |
|---|---|---|
| Hồ sơ giả lập | Xác định đối tượng nhận dịch vụ | Mã hồ sơ ổn định và lịch sử thay đổi định danh nếu có |
| Lịch | Dự kiến thời gian, nguồn lực hoặc suất phục vụ | Lịch gốc, lịch đổi, yêu cầu/lượt liên quan |
| Lượt | Gom bối cảnh phục vụ và đối soát | Hồ sơ, cơ sở, thời điểm, tài khoản thanh toán |
| Dòng yêu cầu dịch vụ | Xác định dịch vụ, lượng được yêu cầu và phiên bản | Mã dòng, phiên bản, người phát hành, đơn vị đo |
| Công việc được giao | Theo dõi tiếp nhận, đang làm, đang giữ chỗ khối lượng | Dòng yêu cầu, đơn vị nhận, phần khối lượng được giao |
| Sự kiện thực hiện | Ghi nhận từng phần đã được xác nhận | Dòng yêu cầu, công việc, bằng chứng, người xác nhận |
| Đầu ra/kết quả bàn giao | Đối tượng đầu ra và các phiên bản | Sự kiện nguồn, phiên bản trước, người sửa và người nhận |
| Dòng phí/chứng từ | Diễn giải căn cứ tính phí và phân bổ trách nhiệm | Sự kiện nguồn, quy tắc giá, người chịu phí, chứng từ gốc |
| Giao dịch tiền | Ghi thu, hoàn hoặc điều chuyển theo quyền | Tài khoản, người nộp/nhận, chứng từ được phân bổ |

Một yêu cầu có thể được thực hiện nhiều lần từng phần. Một lần thực hiện cũng có thể tạo nhiều tài liệu đầu ra. Vì vậy, đếm dòng kết quả hoặc đếm số phiên bản kết quả không phải cách tính khối lượng thực hiện.

```mermaid
flowchart LR
    HS["Hồ sơ giả lập"] --> L["Lượt phục vụ"]
    H["Lịch và lịch sử đổi lịch"] -. "kế hoạch" .-> L
    L --> YC["Dòng yêu cầu và phiên bản"]
    YC --> CV["Công việc được giao"]
    CV --> SK["Các sự kiện thực hiện từng phần"]
    SK --> KQ["Đầu ra và phiên bản bàn giao"]
    SK --> DG["Đánh giá điều kiện tính phí"]
    DG --> PH["Dòng phí và điều chỉnh"]
    PH --> PC["Trách nhiệm từng bên"]
    PC --> TT["Thu, phân bổ và hoàn tiền"]
```

Các mũi tên biểu diễn liên kết nghiệp vụ, không khẳng định bước nào cũng phải chạy đồng bộ. Chẳng hạn, kết quả bàn giao có thể được sửa sau khi có chứng từ phí. Việc sửa đó mở quy trình đánh giá ảnh hưởng, không tự nhân số lượng thực hiện lên.

## 4. Hợp đồng đơn vị đo phải có trước công thức

### 4.1. Không chỉ lưu giá trị số

Một lượng nên được hiểu bằng bộ thông tin:

```text
quantity = (value, unit_code, unit_definition_version, service_code)
```

Đồng thời cần biết phạm vi cộng gộp: cùng dòng yêu cầu, cùng đối tượng công việc, cùng phiên bản quy tắc, cùng kỳ hay cùng lượt. Hai số cùng ghi “2” nhưng khác đơn vị không được cộng trực tiếp.

Trong ca chính:

- Dịch vụ giả lập: `SV-Q07`, cấp bộ bản sao chứng từ vận hành giả lập.
- `U` là **một bộ bản sao hành chính đã được bàn giao thành công theo biên nhận vận hành**. Không chứa thông tin người thật.
- Danh mục `CAT-Q07-v1` chỉ cho phép số nguyên U; không có 0,5 U.
- Một U hợp lệ được tính đáp ứng một U yêu cầu, trừ khi có phân loại làm lại thật được phê duyệt riêng.
- Mã các vị trí `U01` đến `U08` trong ví dụ là vị trí khối lượng logic để minh họa chống đếm trùng, không phải mã hồ sơ hay mã dịch vụ mới.
- Một sự kiện bàn giao có thể chứa nhiều U. Số sự kiện không bằng số U.

Điều kiện bàn giao ở đây chỉ là điều kiện vận hành của tình huống. Bài không xác định điều kiện hoàn thành cho bất kỳ công việc chuyên môn nào.

### 4.2. Những điều BA phải chốt với chủ nghiệp vụ

| Câu hỏi | Ví dụ quyết định trong bài | Nếu chưa có quyết định |
|---|---|---|
| Đơn vị có chia nhỏ không? | U chỉ nhận số nguyên dương ở dòng yêu cầu và sự kiện gốc | Không tự làm tròn số nhập |
| Có quy đổi giữa đơn vị yêu cầu và thực hiện không? | Ca chính dùng cùng U, hệ số 1:1 | Chặn tổng hợp qua đơn vị khác |
| Ai xác nhận khối lượng? | Người xác nhận vận hành có phạm vi tại đơn vị nhận việc | Khai báo chỉ ở trạng thái chờ |
| Có được làm thêm vượt yêu cầu không? | Chưa có phê duyệt thì không phân bổ thêm vào phần đáp ứng | Giữ sai lệch để xử lý, không sửa mất bằng chứng |
| Có được thu phí cho mọi U đã làm không? | Chỉ U có căn cứ và đủ điều kiện theo quy tắc giả lập `PRICE-Q07-v1` | Treo đánh giá phí, không mặc định bằng 0 hay tính đủ |
| Sửa sai ảnh hưởng kỳ đã khóa thế nào? | Mở hồ sơ điều chỉnh và chứng từ liên kết theo quyền | Không ghi đè chứng từ đã chốt |

Giá trị `null` phải phân biệt với `0`. `0 U đã xác nhận` có nghĩa chưa có U hợp lệ được xác nhận trong dữ liệu đã kiểm tra. `Chưa biết khối lượng` có nghĩa thiếu dữ liệu hoặc chưa đối soát, không được lặng lẽ đổi thành 0 để đóng yêu cầu.

## 5. Các loại số lượng và công thức đối soát

### 5.1. Từ điển số lượng

Đặt các ký hiệu tại **một thời điểm đối soát t**, cùng dòng yêu cầu và cùng đơn vị U:

| Ký hiệu | Ý nghĩa | Nguồn |
|---|---|---|
| `A` | Tổng lượng đã được phê duyệt yêu cầu: lượng ban đầu cộng các lần tăng hợp lệ | Lịch sử quyết định yêu cầu |
| `C` | Tổng lượng chưa thực hiện đã được rút/hủy hợp lệ, không tính trùng một phần | Lịch sử quyết định rút phần chưa làm |
| `Q_effective = A - C` | Phạm vi yêu cầu còn có hiệu lực, gồm phần đã đáp ứng và phần còn mở | Tính từ A và C |
| `Q_actual` | Tổng lượng thực hiện thực tế có xác nhận hợp lệ sau khi loại khai báo sai bằng nghiệp vụ sửa sai | Sổ sự kiện thực hiện |
| `F` | Phần lượng thực hiện hợp lệ đã được phân bổ là đáp ứng dòng yêu cầu này | Liên kết thực hiện với phạm vi yêu cầu |
| `R = A - C - F` | Khối lượng còn mở của yêu cầu | Phép đối soát, không nhập tay |
| `Q_pending` | Lượng khai báo chưa được xác nhận | Sổ khai báo chờ, không cộng vào Q_actual hoặc F |
| `W` | Lượng còn mở đang được giao/giữ chỗ cho công việc chưa kết thúc | Sổ phân công và giữ chỗ |
| `Q_billable` | Lượng được chấp nhận tính phí theo quy tắc, có đơn vị tính phí riêng nếu khác U | Kết quả đánh giá phí có phiên bản |
| `Q_billed_net` | Lượng tính phí ròng đã lên chứng từ, sau các điều chỉnh hợp lệ | Chứng từ phí và dòng điều chỉnh |

`A` được giữ theo nghĩa tích lũy phê duyệt; khi giảm 2 U chưa làm, ghi `C += 2`, không đồng thời trừ A thêm 2. Giao diện vẫn có thể hiển thị “yêu cầu hiện hiệu lực 6 U”, nhưng phải dẫn được về lịch sử 8 U ban đầu và 2 U đã rút.

Nếu cho phép khôi phục phần đã hủy, cần một quyết định khôi phục được dẫn chiếu rõ. Ví dụ ở trên không có khôi phục. Không tự cộng lại lượng vào A chỉ vì trạng thái công việc đổi từ hủy về chờ.

### 5.2. Phân biệt lượng thực hiện và lượng đáp ứng

Trong ca chính, mỗi U thực hiện hợp lệ đáp ứng đúng một U đang yêu cầu, do đó `Q_actual = F`. Tách hai đại lượng vẫn hữu ích cho các ngoại lệ:

- Một công việc làm lại **thật sự** đã diễn ra nhưng không mở rộng phạm vi yêu cầu. Cần lưu thực hiện đó để phản ánh công sức, nhưng không đếm cùng một vị trí yêu cầu hai lần. Lượng bổ sung có thể được phân loại không tính thêm phí theo quyết định có quyền.
- Một đơn vị ghi nhận công việc ngoài phạm vi đã được duyệt. Không xóa sự kiện thật để làm đẹp số liệu; giữ dữ kiện, đưa vào hàng đợi xác minh và chưa phân bổ vượt phạm vi.
- Một sự kiện bị gửi hai lần. Đây là bản tin lặp của cùng sự kiện, không phải công việc thực hiện thêm và không được tạo thêm Q_actual.
- Một khai báo 2 U thực tế chỉ đúng 1 U. Đây là sửa sai dữ liệu, không phải làm lại thật; sửa sổ bằng sự kiện liên kết để lượng ròng trở về 1 U.

Khi cùng đơn vị và phép ánh xạ 1:1, thông thường `0 ≤ F ≤ Q_actual`. Không áp đặt phép so sánh số thuần nếu có đơn vị hoặc hệ số quy đổi khác; phải chuẩn hóa theo hợp đồng đơn vị trước.

### 5.3. Bất biến trong trạng thái đã đối soát

Với ca cùng đơn vị, không cho vượt phạm vi và không có quyết định đang tranh chấp:

```text
Q_effective = A - C
R = A - C - F
A = C + F + R
A >= 0; C >= 0; F >= 0; R >= 0
0 <= W <= R
Lượng còn có thể giao mới = R - W
```

`Q_pending` không mặc nhiên là W. Một khai báo chờ có thể thuộc công việc đã được giữ chỗ; nếu cộng cả Q_pending và W để trừ lần nữa sẽ làm mất khối lượng. Phải quy định nguồn giữ chỗ duy nhất và giải phóng phần giữ chỗ cùng giao dịch khi xác nhận hoặc hủy công việc.

Một hệ thống tiếp nhận dữ liệu cũ có thể phát hiện `R < 0`. Phải hiển thị sai lệch và đưa vào đối soát, không cắt về 0 rồi tuyên bố hoàn thành. Ở đường đi bình thường, kiểm tra quyền, phiên bản và khối lượng cần ngăn chuyển trạng thái tạo số âm.

Không cần ép `Q_billable = Q_actual` trong mọi trường hợp. Có thể có công việc thật không tính phí, gói tài chính hoặc quy tắc đơn vị tính phí riêng. Trong ca chính, giả định mọi U đáp ứng hợp lệ đều đủ điều kiện tính phí và chưa có miễn giảm nên các lượng mới bằng nhau tại lúc chốt.

## 6. Sổ yêu cầu và sổ thực hiện không ghi đè cho nhau

### 6.1. Sổ quyết định yêu cầu

Mỗi quyết định có tối thiểu:

- `decision_id`, dòng yêu cầu và phiên bản nền.
- Loại quyết định: phát hành ban đầu, tăng phạm vi, rút phần chưa làm hoặc sửa một quyết định nhập sai.
- Lượng, đơn vị, phần khối lượng chịu tác động.
- Người đề nghị, người phê duyệt và phạm vi thẩm quyền.
- Lý do vận hành, thời điểm hiệu lực và thời điểm hệ thống nhận.
- Quyết định nguồn nếu thay thế/sửa sai, phiên bản sau và mã đối soát liên quan.

Phiên bản yêu cầu ban đầu không bị đổi từ 8 thành 6 chỉ để khớp số cuối kỳ. Một cách thiết kế là lưu chuỗi phiên bản bất biến; cách khác là lưu trạng thái hiện tại cùng lịch sử quyết định đầy đủ. Dù dùng cách nào, phải dựng lại được yêu cầu có hiệu lực trước mỗi lần thực hiện.

### 6.2. Sổ sự kiện thực hiện

| Nhóm trường | Nội dung cần có |
|---|---|
| Định danh | Mã sự kiện nghiệp vụ, hệ thống nguồn, mã chống lặp |
| Bối cảnh | Hồ sơ giả lập, lượt, dòng yêu cầu, phiên bản yêu cầu khi thực hiện, đơn vị thực hiện |
| Số lượng | Lượng khai báo gốc, đơn vị, lượng hợp lệ được xác nhận, lượng được phân bổ đáp ứng |
| Bằng chứng | Biên nhận/bằng chứng vận hành, thời điểm xảy ra, liên kết đầu ra nếu có |
| Xác nhận | Người khai báo, người xác nhận, thời điểm xác nhận, trạng thái chờ/chấp nhận/từ chối |
| Sửa sai | Sự kiện nguồn bị sửa, quyết định sửa, chuỗi thay thế/đảo lượng |
| Tích hợp | Thời điểm nhận, phiên bản sự kiện, mã đối soát và kết quả xử lý |

Một lần bấm “Báo hoàn thành” nên tạo khai báo có trạng thái, không tự đặt `F = A`. Chỉ lượng được xác nhận hợp lệ và phân bổ đúng yêu cầu mới đi vào F.

Ví dụ một bản ghi mô hình miền, **không phải JSON FHIR và không phải API chuẩn bắt buộc**:

```json
{
  "event_id": "EX-Q07-01",
  "source_system": "OPS-DEMO",
  "idempotency_key": "OPS-DEMO:EX-Q07-01:v1",
  "subject_ref": "HS-Q07",
  "encounter_ref": "LUOT-Q07",
  "request_line_id": "REQ-Q07-L1",
  "request_version_seen": 1,
  "service_code": "SV-Q07",
  "actual_quantity": { "value": 3, "unit": "U" },
  "fulfillment_quantity": { "value": 3, "unit": "U" },
  "logical_slots": ["U01", "U02", "U03"],
  "verification_status": "accepted",
  "evidence_ref": "BIEN-NHAN-Q07-01",
  "confirmed_by": "ROLE-VERIFY-Q07",
  "confirmed_at": "2030-04-15T09:15:00+07:00"
}
```

Mã vai trò minh họa không thay thế định danh tác nhân thực tế trong audit. Hệ thống triển khai cần lưu người hoặc dịch vụ thực hiện hành động cùng vai trò tại thời điểm đó, không chỉ lưu tên vai trò chung.

### 6.3. Thời điểm xảy ra khác thời điểm được nhận

Một đơn vị có thể báo chậm vì gián đoạn tích hợp. Vì thế phải tách:

- `occurred_at`: sự kiện vận hành xảy ra lúc nào.
- `recorded_at`: hệ thống nhận/lưu khai báo lúc nào.
- `confirmed_at`: người có quyền xác nhận lúc nào.
- `effective_at`: quyết định hủy/sửa có hiệu lực từ lúc nào.

Không dùng riêng thời điểm bản tin đến để kết luận công việc xảy ra sau lệnh hủy. Khi bản tin đến muộn xung đột với quyết định đã chốt, giữ hồ sơ sai lệch và yêu cầu đối soát; không tự xóa công việc hoặc tự hồi sinh phần đã hủy.

## 7. Luồng thực hiện từng phần và ranh giới đóng yêu cầu

```mermaid
flowchart TD
    A["Yêu cầu đã phát hành"] --> B["Giao một phần khối lượng còn mở"]
    B --> C["Đơn vị báo lượng đã thực hiện"]
    C --> D{"Đúng quyền, đơn vị, nguồn và bằng chứng?"}
    D -- "Chưa đủ" --> E["Chờ xác minh hoặc từ chối có lý do"]
    D -- "Đủ" --> F{"Khối lượng và phiên bản còn phù hợp?"}
    F -- "Xung đột" --> G["Giữ sai lệch, không tự tạo phí"]
    F -- "Phù hợp" --> H["Xác nhận sự kiện và phân bổ đáp ứng"]
    H --> I["Cập nhật F, R và giải phóng giữ chỗ tương ứng"]
    I --> J["Đánh giá phí theo quy tắc có phiên bản"]
    I --> K{"Còn phần mở hoặc sai lệch?"}
    K -- "Có" --> B
    K -- "Không" --> L["Đóng vận hành với lý do đủ lượng hoặc rút phần còn lại"]
```

Đường quay về giao việc chỉ áp dụng khi yêu cầu vẫn được phép tiếp tục; hàng đợi sai lệch không phải quyền tự giao tiếp. Cần chặn công việc mới nếu yêu cầu đang tạm dừng hoặc đã có quyết định rút phạm vi liên quan.

Phân biệt ít nhất ba chiều trạng thái:

| Chiều | Ví dụ nhãn nghiệp vụ nội bộ | Nội dung |
|---|---|---|
| Yêu cầu | Nháp, có hiệu lực, tạm dừng, đóng đủ lượng, đóng sau rút phần còn lại | Quyền được tiếp tục và lý do kết thúc |
| Thực hiện | Chưa bắt đầu, đang làm, khai báo chờ, đã xác nhận một phần, có sai lệch | Tiến độ và bằng chứng từng phần |
| Tài chính | Chờ đánh giá phí, đã lập phí, cần điều chỉnh, còn phải thu, đã quyết toán | Nghĩa vụ và dòng tiền |

Đây là bộ nhãn thiết kế trong bài, không phải bảng mã chuẩn HL7. Không tự gắn “Đã hoàn tất” vận hành với “Đã thanh toán” tài chính. Có thể đã làm đủ 6 U nhưng bên bảo hiểm giả lập vẫn còn khoản phải thu. Cũng có thể đã thu đủ tạm ứng nhưng mới thực hiện 3 U.

Một yêu cầu đóng sau hủy phần còn lại không được báo cáo như đã thực hiện toàn bộ A. Báo cáo phải còn chỉ ra “6 U đã thực hiện; 2 U rút; 0 U còn mở”.

## 8. Hủy, sửa và làm lại: bốn nghiệp vụ khác nhau

### 8.1. Hủy phần chưa thực hiện

Giả sử `A = 8, F = 5, C = 0, R = 3`. Người có quyền đồng ý rút 2 U chưa làm:

```text
C mới = 2
Q_effective mới = 8 - 2 = 6
F không đổi = 5
R mới = 8 - 2 - 5 = 1
```

Lệnh hủy cần chỉ ra phần 2 U nào, đã được đơn vị nhận việc xác nhận dừng chưa, có lượng đang làm/giữ chỗ không. Một **đề nghị hủy** chưa được chấp nhận không được cộng ngay vào C. Nếu W còn chiếm phần bị hủy, phải có bước dừng/giải phóng tương ứng trước khi xác nhận giảm phạm vi.

Hủy phần chưa làm không xóa thực hiện hợp lệ đã có. Nếu đã thu tiền, chuyển sang kiểm tra khoản thu và trách nhiệm phí. Có hay không phí phát sinh do hủy phải do chính sách đã xác minh quyết định; ca chính giả định không có phí hủy.

### 8.2. Sửa phạm vi yêu cầu

Tăng 2 U là quyết định làm A tăng thêm 2 sau phê duyệt; không phải sự kiện thực hiện. Giảm 2 U chưa làm được biểu diễn bằng quyết định rút lượng vào C, không ghi thêm một sự kiện thực hiện âm.

Nếu người dùng muốn giảm phạm vi hiệu lực xuống dưới F đang có, đường đi thông thường phải bị chặn. Họ cần chọn nghiệp vụ đúng:

- Dữ liệu thực hiện ghi sai: mở sửa sự kiện thực hiện với bằng chứng.
- Công việc đã làm đúng nhưng được miễn/giảm phí: giữ lượng thực hiện, điều chỉnh tài chính.
- Công việc có thật nhưng đang tranh chấp phạm vi: lưu vụ việc và xử lý thẩm quyền, không sửa mất dữ kiện.

### 8.3. Sửa khai báo thực hiện sai

Một sự kiện đã xác nhận 2 U nhưng bằng chứng sau đó chỉ xác nhận 1 U. Có thể dùng mô hình đảo toàn phần và tạo bản đúng:

```text
EX-02 đã chấp nhận:       +2 U
COR-02 đảo EX-02:         -2 U
EX-02-R1 thay thế:        +1 U
Lượng ròng của chuỗi:      1 U
```

Dấu âm ở đây thuộc **bút toán sửa sổ**, không phải người sử dụng dịch vụ “thực hiện âm”. Lượng nhập cho sự kiện gốc vẫn dương; loại sự kiện sửa sai và liên kết nguồn quyết định dấu tác động.

Tổng hợp phải chọn một trong hai cách nhất quán:

1. Cộng sổ bút toán `+2 -2 +1 = 1`; hoặc
2. Chỉ chọn sự kiện thay thế đang có hiệu lực `+1` và không cộng dòng cũ/đảo lần nữa.

Không vừa loại dòng `+2` khỏi tập cộng, vừa cộng bút toán `-2`; cách đó cho số âm sai. Trong bài dùng cách thứ nhất để người đọc thấy toàn bộ lịch sử.

Sự kiện đảo không tự giảm phí nếu dòng phí đã chốt. Nó tạo yêu cầu đánh giá ảnh hưởng và điều chỉnh có liên kết. Chỉ hoàn tất vụ sửa khi cả số lượng và tác động tài chính/kết quả liên quan đã có kết luận.

### 8.4. Công việc làm lại thật

Nếu 1 U được làm lại thực sự, việc tạo thêm sự kiện thực hiện là hợp lệ khi có bằng chứng và phân loại. Tuy nhiên, cần quyết định rõ:

- Có mở rộng yêu cầu hay chỉ khắc phục trong phạm vi cũ?
- Lượng làm lại có được tính thêm vào F không, hay chỉ vào Q_actual?
- Có thu thêm, không thu thêm hay tổ chức chịu chi phí?
- Có đầu ra mới hay chỉ phiên bản sửa của cùng đầu ra?

Một bản sửa lỗi chính tả trên tài liệu đầu ra không mặc định là 1 U làm lại. Một công việc thật không được biến thành “bản tin trùng” để giảm lượng. Việc phân loại phải có lý do và người chịu trách nhiệm.

## 9. Sản phẩm mẫu: 8 U yêu cầu, thực hiện từng phần, rút 2 U và sửa 1 U ghi thừa

### 9.1. Dữ kiện và giả định

- Hồ sơ `HS-Q07`, lịch `HEN-Q07` và lượt `LUOT-Q07` là ba đối tượng riêng.
- Dòng yêu cầu `REQ-Q07-L1`, ban đầu 8 U của `SV-Q07`, áp dụng `CAT-Q07-v1`.
- Vị trí khối lượng logic: `U01` đến `U08`.
- Không quy đổi đơn vị, không chia nhỏ U, không có làm lại thật hoặc vượt phạm vi trong ca này. Vì vậy `Q_actual = F`.
- Khi phát hành yêu cầu, chưa phát sinh U thực hiện và chưa phát sinh phí chốt.
- Đơn giá giả lập cố định `100.000 đồng/U`, không thuế/phụ phí/giảm giá trong mô hình; chỉ tính cho U đáp ứng đã được xác nhận hợp lệ.
- Thỏa thuận tài chính mô phỏng `PAYER-Q07-v1` đã được xác nhận cho ca này: bên bảo hiểm giả lập chịu 60%, người sử dụng dịch vụ chịu 40% của phí ròng đủ điều kiện. Đây không phải tỷ lệ pháp định hoặc lời khẳng định bảo hiểm thực tế chi trả.
- Người sử dụng dịch vụ đã tạm ứng 400.000 đồng. Bảo hiểm giả lập đã thanh toán 120.000 đồng cho nghĩa vụ của chính bên đó.
- Không có khoản thu của bên khác, không bù chéo khoản phải hoàn của người sử dụng dịch vụ sang công nợ bảo hiểm.
- Phần đang thực hiện của từng đợt có giữ chỗ riêng; bảng dưới chỉ ghi số dư sau khi giao dịch tương ứng đã được xử lý xong. Các phần rút U07–U08 chưa bắt đầu, không còn giữ chỗ xung đột khi được duyệt rút.

### 9.2. Sổ sự kiện và số dư

| Mốc | Quyết định/sự kiện | A | C | Q_actual = F | R | Diễn giải |
|---|---|---:|---:|---:|---:|---|
| T0 | Phát hành 8 U | 8 | 0 | 0 | 8 | Chưa có thực hiện |
| T1 | `EX-01` xác nhận U01–U03: +3 U | 8 | 0 | 3 | 5 | Đã thực hiện một phần |
| T2 | `EX-02` khai báo U04–U05: 2 U, còn chờ xác nhận | 8 | 0 | 3 | 5 | Q_pending = 2; không cộng vào F |
| T3 | Người có quyền chấp nhận `EX-02`: +2 U | 8 | 0 | 5 | 3 | Q_pending về 0; giữ chỗ của đợt được giải phóng |
| T4 | `CANCEL-01` duyệt rút U07–U08: 2 U | 8 | 2 | 5 | 1 | Còn U06 theo hiểu biết tại mốc này |
| T5 | Bằng chứng xác định EX-02 chỉ bàn giao U04; đảo -2 U, thay thế +1 U | 8 | 2 | 4 | 2 | U05 được mở lại cùng U06; U07–U08 vẫn đã rút |
| T6 | `EX-03` xác nhận U05–U06: +2 U | 8 | 2 | 6 | 0 | Đóng vận hành sau khi đã đối soát hết sai lệch |

Tại T2, một màn hình ghi “5 U đã thực hiện” là sai. Chỉ được ghi “3 U đã xác nhận; 2 U đang chờ xác nhận”. Nếu lượng chờ thuộc 2 U đang giữ chỗ, không giao 2 U ấy cho đơn vị khác chỉ vì F chưa tăng.

Tại T5, số còn mở tăng từ 1 lên 2 là hệ quả đúng của việc phát hiện ghi thừa. Không tự động tăng C từ 2 lên 3 để giữ R bằng 1. Việc rút U07–U08 vẫn giữ nguyên; U05 chưa thực hiện phải được xử lý đúng theo phạm vi còn hiệu lực.

Kiểm tra số lượng cuối:

```text
A = 8 U
C = 2 U
F = 3 + 2 - 2 + 1 + 2 = 6 U
R = 8 - 2 - 6 = 0 U
8 U yêu cầu ban đầu = 2 U đã rút + 6 U đã đáp ứng + 0 U còn mở
```

Tổng các dòng dương trong sổ thực hiện là 8 U, nhưng đó không phải lượng thực hiện ròng: dòng sửa phải được xử lý đúng. Đồng thời, không cộng riêng 2 U chờ ở T2 thêm lần nữa khi trạng thái chuyển sang chấp nhận tại T3.

### 9.3. Phí phải đi theo căn cứ của từng mốc

Giả sử hệ thống đã lập chứng từ cho 5 U tại T3:

| Mốc | Tác động lượng tính phí | Tác động tiền | Phí ròng lũy kế | Bảo hiểm chịu lũy kế | Người sử dụng chịu lũy kế |
|---|---:|---:|---:|---:|---:|
| T3 | +5 U | +500.000 | 500.000 | 300.000 | 200.000 |
| T4 | 0 U | 0 | 500.000 | 300.000 | 200.000 |
| T5 | -1 U do sửa sai | -100.000 | 400.000 | 240.000 | 160.000 |
| T6 | +2 U mới xác nhận | +200.000 | 600.000 | 360.000 | 240.000 |

Đơn vị tiền trong bảng là đồng. Tại T4, rút 2 U chưa làm không làm giảm 2 U trên chứng từ đã lập cho 5 U khác. Ca giả lập không có phí hủy nên cũng không sinh dòng phí hủy. Tại T5, dòng điều chỉnh -100.000 phải dẫn về dòng phí đã lấy căn cứ từ `EX-02`, không tùy tiện trừ một dịch vụ khác trong lượt.

Chứng từ gốc 500.000 vẫn được giữ. Dòng điều chỉnh giảm 100.000 và dòng bổ sung 200.000 cho phép dựng lại:

```text
Phí ròng = 500.000 - 100.000 + 200.000 = 600.000 đồng
Bảo hiểm chịu = 300.000 - 60.000 + 120.000 = 360.000 đồng
Người sử dụng chịu = 200.000 - 40.000 + 80.000 = 240.000 đồng
```

Việc sửa này là mô hình điều chỉnh nghiệp vụ, không thay thế quy định phát hành/điều chỉnh hóa đơn hoặc hạch toán của cơ sở. Nếu kỳ đã khóa hoặc chứng từ chịu quy tắc riêng, đưa vụ việc qua luồng điều chỉnh được phê duyệt tương ứng.

### 9.4. Thu, phải thu và hoàn tiền từng bên

Tại quyết toán sau T6, bảng dưới đối chiếu nghĩa vụ và tiền nhận trước hoàn với tiền ròng dự kiến sau khi giao dịch hoàn thành công. Trước khi hoàn thành giao dịch, tiền ròng đã nhận vẫn là 520.000 đồng và còn nghĩa vụ hoàn 160.000 đồng, không được trình bày như đã trả:

| Bên | Nghĩa vụ cuối | Tiền đã nhận trước hoàn | Khoản phải hoàn khi chốt | Tiền ròng sau hoàn thành công | Còn phải thu |
|---|---:|---:|---:|---:|---:|
| Người sử dụng dịch vụ | 240.000 | 400.000 | 160.000 | 240.000 | 0 |
| Bảo hiểm giả lập | 360.000 | 120.000 | 0 | 120.000 | 240.000 |
| Tổng | 600.000 | 520.000 | 160.000 | 360.000 | 240.000 |

Sau khi hoàn thành giao dịch hoàn 160.000 đồng cho đúng người nhận có quyền:

```text
Tiền ròng đã nhận = 400.000 + 120.000 - 160.000 = 360.000 đồng
Phí ròng = tiền ròng đã nhận + khoản phải thu còn lại
600.000 = 360.000 + 240.000 đồng
```

Trước khi hoàn được thực hiện, 160.000 chỉ là **khoản phải hoàn**, chưa phải tiền đã chi. Trạng thái “đã duyệt hoàn” phải khác “đã hoàn thành giao dịch hoàn”. Nếu hoàn thất bại, giữ công nợ phải hoàn và mã lỗi, không đánh dấu đã trả tiền.

Tại T5 vẫn còn 2 U chưa làm nên chưa dùng nghĩa vụ tạm tính 160.000 của người sử dụng để tự động hoàn ngay 240.000. Giả định ca này là quyết toán khoản dư sau T6. Trong hệ thống thật, thời điểm hoàn và quyền giữ/phân bổ tạm ứng phải được thỏa thuận và xác minh riêng.

Bảo hiểm chưa thanh toán đủ không phải lý do mặc nhiên giữ lại khoản tiền dư thuộc người sử dụng. Không được dùng tổng “đã thu 520.000” để kết luận chỉ còn thiếu 80.000 và bỏ qua đồng thời khoản phải hoàn 160.000 cùng khoản bảo hiểm còn phải thu 240.000.

### 9.5. Các nhánh ngoại lệ phải có kết luận

| Nhánh | Cách xử lý số lượng | Ảnh hưởng tài chính/đầu ra |
|---|---|---|
| `EX-01` gửi lại cùng mã và nội dung | Trả kết quả xử lý cũ; vẫn 3 U, không cộng thêm | Không lập lại phí |
| Cùng mã `EX-01` nhưng nội dung đổi thành 4 U | Báo xung đột nội dung, không coi là lần thực hiện mới | Chờ nghiệp vụ sửa có quyền |
| Đề nghị rút U07–U08 khi một phần còn đang làm | Chưa tăng C; lấy xác nhận dừng và lượng thực tế | Chưa quyết toán như đã hủy toàn bộ |
| Bản tin đến muộn cho U07 trong thời gian có tranh chấp lệnh rút | Giữ bằng chứng, xem thời điểm thực tế và phạm vi hiệu lực | Treo dòng ảnh hưởng cho đến kết luận, không tự thu thêm |
| Sửa phiên bản đầu ra nhưng không đổi lượng thực hiện | F không đổi; liên kết phiên bản cũ và mới | Đánh giá riêng có cần điều chỉnh phí hay không |
| Người chỉ được thu tiền yêu cầu sửa EX-02 | Từ chối thao tác sửa thực hiện | Ghi audit từ chối; có thể tạo yêu cầu hỗ trợ đúng quyền |
| Quy tắc bảo hiểm của ca chưa được xác nhận | Không sửa F | Chưa chốt 60/40; hiển thị trách nhiệm chờ xác nhận, không chuyển phần chưa rõ sang người sử dụng |

### 9.6. Bộ đầu ra và lý do chọn thiết kế

Sản phẩm mẫu hoàn chỉnh gồm sổ T0–T6, bảng điều chỉnh phí, bảng đối soát từng bên và bảng xử lý ngoại lệ ở trên. Khi bàn giao đặc tả, nối bộ này với quy tắc Q01–Q12, AC1–AC6 ở mục 14 và màn hình tổng hợp ở mục 13; người kiểm thử phải dựng lại được cùng một số dư từ dữ liệu nguồn, không chỉ so một con số tổng cuối.

| Điểm phân tích thiết kế | Lựa chọn trong ca | Vì sao cần và cách kiểm chứng |
|---|---|---|
| Phạm vi khác sản lượng | Giữ A = 8, ghi C = 2 thay vì thay yêu cầu gốc bằng 6 | Giải thích được tỷ lệ 6/8 và 6/6; tại T4 chỉ R giảm, F không đổi |
| Khai báo khác xác nhận | T2 giữ 2 U ở hàng chờ và giữ chỗ nguồn, T3 mới ghi tác động +2 | Không giao trùng khi công việc đang chờ xác nhận; đối chiếu T2 phải có F = 3 chứ không phải 5 |
| Sửa dữ liệu khác công việc mới | Liên kết EX-02, dòng đảo -2 và bản đúng +1 | Bảo toàn dấu vết nhưng ròng chỉ còn 1 U; gửi lại cùng lệnh sửa không được đảo thêm lần nữa |
| Lượng khác tiền | Phí 600.000 đi cùng trách nhiệm 240.000/360.000; thu và hoàn có giao dịch riêng | Một khoản phải hoàn và một khoản phải thu có thể tồn tại đồng thời, không biến thành số thiếu chung 80.000 |

Tiêu chí kết thúc đầu-cuối là A = 8, C = 2, F = 6, R = 0, W = 0, không còn sai lệch chưa quyết định; phí ròng và nghĩa vụ từng bên có căn cứ. Đóng vận hành không đòi khoản bảo hiểm phải thu 240.000 đã được trả. Chỉ ghi đã hoàn 160.000 khi có bằng chứng giao dịch hoàn thành công, không suy từ quyết định duyệt.

## 10. Số lượng tính phí và làm tròn phải có phạm vi riêng

### 10.1. Không biến làm tròn phí thành làm tròn thực hiện

Ca chính dùng U nguyên nên không làm tròn lượng. Ví dụ độc lập dưới đây chỉ minh họa **dịch vụ hỗ trợ hành chính giả lập theo thời gian**, không cộng với 8 U của ca chính:

- Yêu cầu 60 phút hỗ trợ hành chính.
- Hai đoạn công việc được xác nhận chính xác 18 và 19 phút, không chồng lấn.
- Quy tắc giá giả lập `TIME-PRICE-v1`: tính mỗi khối 15 phút đã bắt đầu, cộng toàn bộ thời gian hợp lệ của một dòng yêu cầu khi chốt rồi mới làm tròn lên một lần; 50.000 đồng/khối.
- Không có phí tối thiểu khác, miễn giảm hoặc khoản bên bảo hiểm trong ví dụ này.

Kết quả:

```text
Lượng thực hiện = 18 + 19 = 37 phút
Lượng còn mở = 60 - 37 = 23 phút, nếu chưa có quyết định rút
Lượng tính phí = ceil(37 / 15) = 3 khối
Phí = 3 × 50.000 = 150.000 đồng
```

Sai lầm là làm tròn từng sự kiện: `ceil(18/15) + ceil(19/15) = 2 + 2 = 4 khối`, thành 200.000 đồng. Sai lầm khác là ghi “đã thực hiện 45 phút” vì 3 khối tính phí tương ứng 45 phút quy ước. Thực tế vận hành vẫn là 37 phút; 45 phút chỉ là lượng quy đổi phục vụ giá.

23 phút còn lại không tự biến thành đã làm. Muốn đóng yêu cầu phải có quyết định kết thúc/rút phần còn lại theo quyền. Không tự áp dụng quy tắc 15 phút này cho dịch vụ khác hoặc cho tính tiền thực tế.

### 10.2. Quy tắc làm tròn cần đủ thông tin

Một đặc tả giá cần ghi:

1. Đơn vị gốc và đơn vị tính phí.
2. Hệ số quy đổi và phiên bản.
3. Làm tròn lượng hay làm tròn tiền; ở bước nào.
4. Hướng làm tròn: lên, xuống hay quy tắc gần nhất đã định nghĩa rõ.
5. Phạm vi gộp trước làm tròn: sự kiện, dòng yêu cầu, ngày, lượt hoặc kỳ.
6. Cách xử lý bút toán điều chỉnh, tránh làm tròn hai lần.
7. Cách phân bổ phần chênh tiền giữa các bên để tổng phần chịu phí bằng tổng phí ròng.

Ví dụ, nếu phí ròng có số lẻ khi chia 60/40, phải có quy tắc phần dư được thỏa thuận và lưu phiên bản. Không làm tròn độc lập cả hai phần rồi để tổng lớn hơn hoặc nhỏ hơn phí. Ca chính chọn số tròn để không có phần dư, không ngầm đưa ra quy tắc làm tròn tiền mặc định.

## 11. Xử lý đồng thời, gửi lặp và dữ liệu đến muộn

### 11.1. Hai đơn vị cùng nhận phần còn lại

Giả sử `A = 8, C = 0, F = 5, R = 3`. Hai người cùng mở màn hình thấy 3 U còn lại và mỗi người giao 2 U. Nếu kiểm tra chỉ ở giao diện, hệ thống có thể nhận tổng 4 U.

Đặc tả cần yêu cầu bước kiểm tra số dư tại lúc ghi, cùng cơ chế phiên bản/giữ chỗ nhất quán:

```text
Đầu vào: dòng yêu cầu, expected_version, lượng cần giao, đơn vị, mã lệnh
Trong cùng một lần cập nhật nhất quán:
  - Xác thực quyền và trạng thái yêu cầu.
  - Kiểm tra expected_version còn hiện hành.
  - Tính lại R và W từ dữ liệu có thẩm quyền.
  - Chỉ chấp nhận lượng giao mới <= R - W.
  - Tạo phân công/giữ chỗ và tăng phiên bản.
Nếu xung đột: không ghi một nửa; yêu cầu tải lại số dư.
```

Đây là yêu cầu nghiệp vụ về tính nhất quán, không quy định công nghệ lưu trữ duy nhất. Nếu công việc thật vẫn đã diễn ra ngoài quy trình, lưu tiếp nhận bằng chứng vào luồng sai lệch thay vì xóa mất thông tin vì không còn số dư.

### 11.2. Chống lặp phải dựa trên định danh sự kiện

Phân biệt:

- **Gửi lại cùng sự kiện:** cùng nguồn, định danh, phiên bản và nội dung; chỉ trả lại kết quả đã xử lý.
- **Sửa sự kiện:** có phiên bản hoặc lệnh sửa mới, liên kết sự kiện gốc, quyền và lý do.
- **Thực hiện mới:** định danh sự kiện mới và bằng chứng mới; vẫn cần kiểm tra không ghi nhận hai lần cùng phần khối lượng.

Không chống lặp chỉ theo hồ sơ, ngày và mã dịch vụ: một dòng có thể thực hiện hợp lệ nhiều lần trong ngày. Cũng không chỉ theo mã bản tin truyền thông nếu hệ thống nguồn cấp mã truyền mới mỗi lần gửi lại nhưng vẫn chỉ một sự kiện nghiệp vụ.

Ràng buộc chống lặp phải áp dụng cả cho sự kiện sửa, dòng phí và giao dịch hoàn. Gửi lại thông báo sửa không được đảo lượng hai lần; gửi lại yêu cầu hoàn không được hoàn tiền hai lần.

### 11.3. Không dùng “bản ghi cuối cùng thắng” cho số lượng

Một bản tin cũ báo tổng đã làm 3 U đến sau bản tin mới báo 5 U không được ghi đè tổng trở về 3. Tốt hơn là quản lý sự kiện có định danh và phiên bản; nếu chỉ nhận ảnh chụp tổng từ nguồn, hợp đồng tích hợp phải mô tả số thứ tự, mốc dữ liệu, cách đối soát và xử lý ảnh chụp lạc hậu.

Màn hình tổng hợp có thể cập nhật chậm hơn sổ nguồn. Khi xác nhận hủy hay hoàn tiền, dùng dữ liệu có thẩm quyền và kiểm tra phiên bản, không dựa duy nhất vào con số bộ nhớ đệm chưa có mốc cập nhật.

## 12. Quyền truy cập và audit theo từng loại thay đổi

Số lượng dẫn tới thay đổi công nợ, nên “được sửa hồ sơ” không đủ để cho phép sửa mọi lượng.

| Vai trò giả lập | Quyền phù hợp trong ca | Không mặc nhiên được làm |
|---|---|---|
| Người yêu cầu có thẩm quyền | Phát hành hoặc đề nghị sửa phạm vi theo phân quyền | Tự xác nhận công việc của đơn vị khác đã diễn ra |
| Đơn vị thực hiện | Xem phần được giao, khai báo lượng và bằng chứng trong phạm vi | Ghi đè lượng đã được người khác xác nhận hoặc sửa trách nhiệm phí |
| Người xác nhận vận hành | Chấp nhận/từ chối khai báo, duyệt sửa theo phân quyền | Thay giá hoặc tạo giao dịch hoàn nếu không có quyền tài chính |
| Bộ phận viện phí | Đánh giá lượng tính phí, lập dòng điều chỉnh từ căn cứ hợp lệ | Giảm Q_actual cho khớp số tiền khách muốn trả |
| Bộ phận bảo hiểm | Xác nhận phần trách nhiệm theo hồ sơ và quy tắc được phép | Chuyển trạng thái thực hiện thành hoàn tất chỉ vì đã duyệt chi trả |
| Thu ngân | Thu, phân bổ hoặc đề nghị hoàn theo chứng từ hợp lệ | Tự tạo sự kiện thực hiện hoặc tự đổi tỷ lệ chi trả |
| Người duyệt hoàn | Duyệt khoản hoàn, người nhận và căn cứ trong hạn mức | Xóa lịch sử thu/hoàn hoặc bỏ qua xung đột chưa giải quyết |
| Kiểm soát/kiểm toán | Đọc lịch sử trong phạm vi được giao, xuất báo cáo được phép | Chỉnh sửa audit để sửa số báo cáo |

Có thể áp dụng tách người lập và người duyệt cho sửa lượng đã lập phí, mở lại yêu cầu đã đóng hoặc hoàn tiền theo ngưỡng. Ngưỡng, vai trò và trường hợp thay thế phải do tổ chức quy định, không do bài này tự đặt.

Mỗi thao tác quan trọng cần lưu được:

- Ai thực hiện, vai trò và phạm vi được cấp ở thời điểm hành động.
- Đối tượng/dòng và phiên bản trước, phiên bản sau hoặc lệnh bị từ chối.
- Giá trị trước/sau hoặc lượng tác động, đơn vị, mã quy tắc đang dùng.
- Thời điểm xảy ra, tiếp nhận và quyết định; nguồn và mã liên kết.
- Lý do, bằng chứng, người phê duyệt và kết quả thành công/thất bại.
- Ảnh hưởng đến phân công, đầu ra, phí và khoản thu/hoàn liên quan.

Audit truy cập khác với sổ sự kiện vận hành. Một hành động sửa bị từ chối vẫn có thể cần audit nhưng không tạo thêm U. Một sự kiện thực hiện được chấp nhận phải tồn tại trong sổ nghiệp vụ ngay cả khi báo cáo audit có cách trình bày khác. Không dùng số dòng audit làm số lần thực hiện.

Chỉ người cần xử lý mới thấy bằng chứng tương ứng; bộ phận tài chính thường chỉ cần mã dịch vụ, lượng, căn cứ xác nhận và thông tin thanh toán phù hợp, không mặc nhiên xem toàn bộ nội dung đầu ra. Bản xuất đối soát nên giới hạn trường và phạm vi hồ sơ, tránh đưa dữ liệu nhận diện không cần thiết vào lý do sửa hoặc log tích hợp.

## 13. Thiết kế màn hình và báo cáo không gây hiểu nhầm

### 13.1. Màn hình dòng yêu cầu

Một dòng hiển thị cuối ca có thể là:

```text
REQ-Q07-L1 | SV-Q07 | Đơn vị U | Danh mục CAT-Q07-v1
Ban đầu: 8 U        Tăng đã duyệt: 0 U
Đã rút: 2 U         Phạm vi hiệu lực: 6 U
Đã xác nhận: 6 U    Đã đáp ứng: 6 U
Chờ xác nhận: 0 U   Còn mở: 0 U
Đang giữ chỗ: 0 U   Sai lệch chờ xử lý: 0
Vận hành: Đóng sau rút một phần
Phí ròng: 600.000 đồng
Người sử dụng: chịu 240.000, đã nhận ròng 240.000 đồng
Bảo hiểm giả lập: chịu 360.000, đã nhận 120.000, còn phải thu 240.000 đồng
Mốc dữ liệu: thời điểm và phiên bản tổng hợp hiển thị rõ
```

Các nút thao tác cần gọi đúng tên: “Báo thực hiện”, “Xác nhận lượng”, “Rút phần chưa làm”, “Đề nghị sửa số liệu”, “Đánh giá lại phí”. Nút chung “Sửa số lượng” khiến người dùng dễ chọn sai sổ.

Khi chọn một tổng lượng, cho phép xem các dòng tạo nên tổng theo quyền. Ví dụ F = 6 phải giải thích được bằng `3 + 2 - 2 + 1 + 2`, cùng liên kết chuỗi sửa EX-02. Người dùng thông thường có thể thấy bản trình bày ròng 3 + 1 + 2; màn hình lịch sử giải thích chi tiết, không bắt họ tự đoán.

### 13.2. Báo cáo phải ghi rõ mẫu số

Với ca cuối:

- Tỷ lệ đáp ứng trên phạm vi còn hiệu lực: `6/6 = 100%`.
- Tỷ lệ thực hiện so với lượng phê duyệt ban đầu: `6/8 = 75%`.
- Tỷ lệ rút trên lượng ban đầu: `2/8 = 25%`.

Cả ba phép tính có thể đúng nhưng phục vụ câu hỏi khác nhau. Chỉ ghi “Hoàn thành 100%” sẽ che mất 2 U đã rút. Nếu mẫu số bằng 0, hiển thị “không áp dụng/chưa có phạm vi” theo định nghĩa, không tự gán 100%.

Cần tách hai kiểu báo cáo thời gian:

- **Theo hiểu biết tại thời điểm đó:** T3 từng ghi nhận F = 5 U theo quyết định khi ấy.
- **Theo dữ liệu đã điều chỉnh hiện tại:** nhìn lại hoạt động của EX-01 và EX-02 sau T5 thì lượng đúng là 4 U.

Sửa sai không nên âm thầm làm mọi báo cáo quá khứ đổi nghĩa. Báo cáo cần nêu chế độ, kỳ ghi nhận điều chỉnh và mốc chốt dữ liệu. Ca này không áp đặt chính sách kế toán hồi tố.

## 14. Đặc tả quy tắc và tiêu chí chấp nhận cốt lõi

### 14.1. Bảng quy tắc

| Mã | Quy tắc | Kết quả khi không đạt |
|---|---|---|
| Q01 | Dòng yêu cầu lưu lượng và đơn vị có phiên bản riêng với sự kiện thực hiện | Không cho dùng một field chung để thay thế nhau |
| Q02 | Chỉ khai báo đã xác nhận hợp lệ mới vào Q_actual; chỉ phân bổ hợp lệ mới vào F | Giữ lượng ở hàng chờ có lý do |
| Q03 | Chuyển từ chờ sang chấp nhận chỉ ghi tác động một lần | Gửi lặp trả kết quả đã có |
| Q04 | Rút phần chưa làm chỉ tăng C khi đã được duyệt và xử lý xung đột phân công | Không tự hủy phần đã thực hiện |
| Q05 | Sửa lượng đã xác nhận cần chuỗi nguồn và quyền, không ghi đè mất bản cũ | Từ chối hoặc mở yêu cầu sửa đúng vai trò |
| Q06 | Trước cập nhật phải kiểm tra phiên bản, phần còn mở và giữ chỗ | Không chấp nhận giao vượt phần còn khả dụng |
| Q07 | Dữ kiện công việc có thật nhưng ngoài phạm vi được giữ để đối soát | Không xóa dữ liệu để cân bằng số |
| Q08 | Phí dùng căn cứ hợp lệ và phiên bản quy tắc, tách trạng thái khỏi thực hiện | Chưa đủ căn cứ thì chưa chốt phí |
| Q09 | Mọi điều chỉnh đã lập phí dẫn tới dòng phí/chứng từ nguồn | Không giảm một dòng tùy ý để khớp tổng |
| Q10 | Thu/hoàn và trách nhiệm từng bên đối soát riêng | Không bù chéo tự động giữa các bên |
| Q11 | Sửa đầu ra hoặc tăng phiên bản không tự tăng U thực hiện | Mở đánh giá ảnh hưởng khi cần |
| Q12 | Mọi tổng lượng nêu phạm vi, đơn vị, trạng thái và mốc dữ liệu | Không công bố chỉ số mơ hồ “số lượng” |

### 14.2. Tiêu chí chấp nhận có dữ liệu

**AC1. Khai báo một phần chưa được xác nhận**

- Cho yêu cầu 8 U đang hiệu lực, F = 3 U, chưa rút.
- Khi đơn vị khai báo thêm 2 U ở trạng thái chờ.
- Thì F vẫn là 3 U, R vẫn là 5 U, Q_pending = 2 U; không tạo thêm phí chốt chỉ từ khai báo chờ.
- Nếu 2 U thuộc giữ chỗ, màn hình khả dụng phản ánh W tương ứng, không giao trùng.

**AC2. Rút đúng phần chưa làm**

- Cho A = 8, F = 5, C = 0; U07–U08 chưa bắt đầu và không còn giữ chỗ xung đột.
- Khi quyết định rút 2 U này được phê duyệt.
- Thì A vẫn là 8, C = 2, F vẫn là 5, R = 1; phí đã lập cho 5 U không tự bị giảm 2 U.

**AC3. Sửa sự kiện đã lập phí**

- Cho EX-02 = 2 U đã xác nhận và đã tính 200.000 đồng theo giá ca chính.
- Khi hồ sơ sửa được duyệt xác định đúng 1 U, ghi đảo -2 và thay thế +1.
- Thì lượng ròng chuỗi EX-02 là 1 U; toàn dòng tại T5 có F = 4, R = 2.
- Có dòng điều chỉnh giảm 100.000 đồng dẫn về căn cứ cũ; nghĩa vụ bảo hiểm giảm 60.000, người sử dụng giảm 40.000. Nếu điều chỉnh tài chính chưa hoàn tất, vụ sửa còn hiện trạng thái chờ xử lý tài chính.

**AC4. Bản tin gửi lại**

- Cho EX-01 = 3 U đã xử lý thành công.
- Khi nhận lại cùng nguồn, định danh, phiên bản và nội dung.
- Thì không tạo sự kiện đáp ứng hoặc dòng phí thứ hai, trả mã xử lý trước; nếu cùng định danh nhưng đổi nội dung thì báo xung đột và không ghi đè.

**AC5. Không đủ quyền**

- Cho tài khoản chỉ có quyền thu tiền.
- Khi yêu cầu giảm lượng EX-02 từ 2 U xuống 1 U.
- Thì F, R và phí không bị thay đổi; hành động bị từ chối có audit phù hợp và có thể chuyển yêu cầu sửa tới vai trò được phép.

**AC6. Quyết toán đúng bên**

- Cho cuối ca phí 600.000, người sử dụng chịu 240.000 và đã tạm ứng 400.000; bảo hiểm chịu 360.000 và đã trả 120.000.
- Khi quyết toán và hoàn đúng quy trình.
- Thì khoản phải hoàn người sử dụng là 160.000, khoản bảo hiểm còn phải thu là 240.000; sau hoàn thành giao dịch, tiền ròng đã nhận là 360.000. Không thay hai khoản bằng một số thiếu chung 80.000.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Hậu quả | Cách sửa cụ thể |
|---|---|---|
| Ghi lượng đã thực hiện đè lượng yêu cầu | Mất lịch sử phạm vi, không giải thích được phần chưa làm | Tách sổ quyết định và sự kiện: yêu cầu vẫn A = 8, xác nhận 3 U chỉ làm F = 3, không sửa A thành 3 |
| Lấy trạng thái hoàn tất để gán thực hiện bằng yêu cầu | Phóng đại sản lượng và phí | Tính từ sự kiện hợp lệ; cuối ca ghi đóng sau rút với F = 6, C = 2 thay vì gán F = 8 |
| Cộng lượng ở cả lúc báo và lúc xác nhận | Đếm hai lần cùng công việc | 2 U báo chờ không làm F tăng; chấp nhận cùng sự kiện chỉ ghi +2 đúng một lần, gửi lặp trả kết quả cũ |
| Đếm dòng sự kiện thay vì cộng U | Một lần bàn giao nhiều U bị đếm thành một | Cộng lượng có đơn vị và trạng thái hợp lệ: một EX-01 chứa 3 U phải đóng góp 3 U, không phải 1 U |
| Hủy yêu cầu là xóa mọi thực hiện | Mất bằng chứng công việc và nghĩa vụ đã phát sinh | Chỉ duyệt rút phần chưa làm: từ A = 8/F = 5, rút 2 U làm C = 2/R = 1, giữ F = 5 và đánh giá tiền riêng |
| Giảm phạm vi và tăng C cho cùng một lần rút | Trừ hai lần, làm số còn mở âm | Chốt mô hình A/C và nguồn sự thật duy nhất |
| Sửa số lượng bằng update không lịch sử | Không truy được ai làm thay đổi công nợ | Sửa có nguồn, lý do, quyền và liên kết |
| Vừa loại bản cũ vừa cộng dòng đảo | Tổng lượng ròng bị giảm sai | Chọn nhất quán cộng sổ hoặc chọn phiên bản hiệu lực |
| Giả định lượng tính phí luôn bằng thực hiện | Thu sai khi có gói, không thu phí hoặc quy đổi | Tách kết quả đánh giá phí và phiên bản quy tắc |
| Làm tròn từng đợt trái quy tắc | Chia nhỏ công việc làm tăng phí | Ghi phạm vi gộp trước làm tròn |
| Lấy tổng đã thu bù tổng phí, bỏ từng bên | Vừa giữ tiền dư người nộp vừa che công nợ bên khác | Đối soát nghĩa vụ, thu, hoàn theo từng bên |
| Dùng phiên bản kết quả làm số lần thực hiện | Sửa tài liệu làm tăng sản lượng | Liên kết đầu ra với sự kiện, phân loại sửa/làm lại |
| Màn hình luôn cắt phần còn lại về 0 | Che vượt lượng hoặc sai dữ liệu | Hiển thị sai lệch và hàng đợi xử lý |
| Từ chối ghi nhận bằng chứng thật vì vượt phạm vi | Báo cáo công sức thiếu và mất khả năng điều tra | Tiếp nhận vào luồng ngoại lệ, chưa phân bổ/thu phí tự động |

## Bài thực hành

Các tình huống sau độc lập với nhau và độc lập với sổ ca chính. Chỉ dùng đơn vị U nguyên, không đưa thêm giả định chuyên môn.

### Bài tập A: Còn mở không bằng chưa gửi kết quả

Một dòng yêu cầu ban đầu 10 U. Đã xác nhận 4 U, có 2 U khai báo chờ xác nhận, và đã duyệt rút 3 U khác chưa làm. Hai U chờ thuộc công việc đang giữ chỗ 2 U. Không có làm lại, vượt lượng hoặc sửa sai.

1. Tính A, C, F, Q_effective, R và lượng có thể giao mới.
2. Nếu có ba tài liệu đầu ra cho 4 U đã xác nhận, F có đổi thành 3 không? Giải thích theo đối tượng.
3. Nếu 2 U chờ được chấp nhận hợp lệ, phải giải phóng giữ chỗ thế nào để tránh trừ hai lần?
4. Nêu thông tin còn thiếu trước khi kết luận phí và phần bảo hiểm.

### Bài tập B: Sửa sai hay miễn phí?

Một sự kiện đã xác nhận đúng 3 U, bằng chứng không sai. Bộ phận phụ trách đề nghị không thu phí 1 U vì chính sách chăm sóc khách hàng giả lập. Một nhân viên đề xuất sửa lượng thực hiện từ 3 xuống 2 để giảm phí.

Hãy xác định sổ nào cần giữ nguyên, sổ nào cần quyết định điều chỉnh, vai trò phê duyệt nào phải được xác minh và dấu vết nào cần lưu. Không tự coi đề nghị miễn phí là quyết định đã được duyệt.

### Bài tập C: Tích hợp đến muộn

Lúc đối soát, hệ thống đã duyệt rút 2 U chưa làm. Sau đó nhận một bản tin khai báo 1 U thuộc phần bị rút, có thời điểm xảy ra trước thời điểm hiệu lực rút nhưng thời điểm nhận sau đó. Bản tin chưa được người có quyền xác nhận.

Lập danh sách dữ liệu cần đối chiếu và trạng thái tạm thời của khai báo, quyết định rút, F, C và dòng phí. Không tự cộng thực hiện hoặc tự xóa lệnh rút chỉ dựa vào thứ tự nhận bản tin.

### Bài tập D: Sửa lượng đã lập phí, giữ chỗ và quyết toán

Dòng `REQ-D07` yêu cầu 9 U hành chính nguyên; đã xác nhận 6 U gồm sự kiện `EV-D1` là 3 U và `EV-D2` là 3 U, đã lập phí toàn bộ 6 U. Một quyết định đã duyệt rút 1 U khác chưa làm. Có 1 U còn mở đang được giữ chỗ cho công việc chưa bắt đầu. Nay hồ sơ sửa đã được duyệt xác định `EV-D2` chỉ đúng 2 U, không có làm lại thật và không ảnh hưởng phần đã rút hoặc đang giữ chỗ.

Quy tắc phí độc lập của bài này là 80.000 đồng/U hợp lệ; bảo hiểm giả lập chịu 75%, người sử dụng chịu 25%, không có khoản phí khác hoặc miễn giảm. Người sử dụng đã tạm ứng 200.000 đồng; bảo hiểm đã trả 120.000 đồng. Sau sửa, tổ chức quyết định hợp lệ rút toàn bộ phần còn mở chưa làm, dừng/giải phóng giữ chỗ trước khi chốt. Khi quyết toán không còn sai lệch; khoản dư sẽ được hoàn đúng bên.

1. Lập chuỗi sửa `EV-D2` theo phương pháp đảo toàn phần và tính A, C, F, R, W ngay sau sửa, trước quyết định rút cuối. Có chấp nhận ngay lệnh giao mới 3 U tại mốc này không? Nêu kiểm tra cần có khi ghi.
2. Tính số lượng cuối và phí ròng sau rút phần còn mở. Chỉ rõ dòng điều chỉnh giảm phải liên kết về đâu và tại sao rút phần chưa làm không giảm thêm phí đã lập cho phần đúng.
3. Lập bảng nghĩa vụ, đã nhận, phải hoàn, tiền ròng sau hoàn thành công và còn phải thu của từng bên. Phân biệt số tiền khi mới duyệt hoàn với số sau giao dịch hoàn thành công.
4. Viết ba tiêu chí Cho–Khi–Thì: gửi lại lệnh sửa, giao vượt khả dụng và khoản hoàn thất bại. Mỗi tiêu chí cần nêu cả số dư được giữ nguyên hoặc thay đổi và dấu vết cần lưu.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài tập A–D sau khi tự làm</summary>

**Bài tập A**

1. A = 10, C = 3, F = 4, Q_effective = 7, R = 3 U. W = 2 U nên có thể giao mới `3 - 2 = 1 U`; 2 U chờ không cộng thêm vào F hoặc trừ thêm ngoài W.
2. F vẫn là 4 U vì số tài liệu đầu ra không phải số U đã thực hiện; ba tài liệu phải dẫn được về bằng chứng của 4 U thay vì thay thế lượng đó.
3. Khi chấp nhận 2 U hợp lệ, trong cùng cập nhật nhất quán F lên 6, R về 1, W từ 2 về 0, Q_pending về 0. Khả dụng vẫn 1 U; không vừa giữ W = 2 vừa trừ 2 U chờ một lần nữa.
4. Cần quy tắc đủ điều kiện tính phí, giá/đơn vị/phiên bản và phạm vi làm tròn nếu có; cần trách nhiệm chi trả đã xác minh và khoản thu/phân bổ của từng bên trước khi kết luận phải thu hay hoàn. Không lấy F = 4 để tự suy ra tiền hoặc tỷ lệ bảo hiểm.

**Bài tập B**

Giữ nguyên lượng thực hiện đúng 3 U cùng bằng chứng, lượng đáp ứng và lịch sử yêu cầu nếu phạm vi không đổi. Đề nghị không thu phí 1 U phải vào hàng chờ quyết định tài chính; chỉ khi người có quyền phê duyệt mới đánh giá lại lượng/giá trị tính phí theo chính sách đã xác minh. Nếu đã lập phí, tạo điều chỉnh liên kết dòng phí gốc thay vì sửa thực hiện xuống 2 U. Kiểm tra vai trò đề nghị, người duyệt miễn/giảm và hạn mức; thu ngân không tự có quyền này. Lưu căn cứ chính sách, lý do, người quyết định, giá trị trước/sau, dòng phí và tác động từng bên. Không tự kết luận phải hoàn khi chưa biết tiền đã thu và phân bổ.

**Bài tập C**

Đối chiếu mã dòng và vị trí khối lượng, định danh/phiên bản/chữ ký hay bằng chứng nguồn của khai báo, `occurred_at`, `recorded_at`, `confirmed_at`, `effective_at` của quyết định rút, tình trạng giữ chỗ và quyền người xác nhận. Bản tin ở trạng thái chờ xác minh/xung đột; F chưa tăng, C giữ theo quyết định rút đang có hiệu lực và R theo sổ hiện tại. Đánh dấu quyết định rút có vụ việc đối soát liên quan, không âm thầm xóa hoặc sửa quyết định. Dòng phí tác động từ khai báo mới chưa chốt. Nếu kết luận công việc có thật và hợp lệ, người có quyền phải xử lý lại phần phạm vi/xung đột, rồi mới phân bổ đáp ứng và đánh giá phí có liên kết; thời điểm nhận muộn tự nó không đủ để quyết định.

**Bài tập D**

1. Chuỗi `EV-D2`: `+3 -3 +2 = 2 U`. Sau sửa A = 9, C = 1, F = 5, R = 3, W = 1 U; khả dụng 2 U nên không nhận lệnh giao mới 3 U. Kiểm tra quyền, trạng thái, phiên bản hiện hành, R/W có thẩm quyền trong cùng cập nhật; lệnh bị từ chối không tạo thêm giữ chỗ.
2. Dừng công việc còn mở, giải phóng W và duyệt rút thêm 3 U thì C = 4, F = 5, R = 0, W = 0; `9 = 4 + 5 + 0`. Phí ban đầu `6 × 80.000 = 480.000`, giảm `1 × 80.000 = 80.000`, ròng 400.000 đồng. Dòng giảm dẫn về dòng phí lấy căn cứ từ `EV-D2`, kèm hồ sơ sửa; 3 U rút cuối chưa tính phí nên không tạo thêm khoản giảm trên phí 5 U đã làm đúng.

| Bên | Nghĩa vụ cuối | Đã nhận trước hoàn | Phải hoàn khi chốt | Ròng sau hoàn thành công | Còn phải thu |
|---|---:|---:|---:|---:|---:|
| Người sử dụng | 100.000 | 200.000 | 100.000 | 100.000 | 0 |
| Bảo hiểm giả lập | 300.000 | 120.000 | 0 | 120.000 | 180.000 |
| Tổng | 400.000 | 320.000 | 100.000 | 220.000 | 180.000 |

3. Bảng dùng đơn vị đồng. Sau hoàn thành công, `400.000 = 220.000 + 180.000`; khi mới duyệt hoàn, tiền đang nhận vẫn là 320.000, khoản phải hoàn 100.000 vẫn mở. Kiểm tra khi đó là `400.000 = 320.000 - 100.000 + 180.000`. Không lấy 320.000 so 400.000 rồi báo chỉ thiếu 80.000 cho một bên chung.
4. **Gửi lặp:** Cho hồ sơ sửa `EV-D2` đã áp dụng; khi nhận lại cùng mã lệnh và nội dung; thì trả kết quả cũ, không thêm dòng -3/+2 hoặc giảm phí lần nữa, lưu dấu tiếp nhận/đối soát lệnh lặp. **Giao vượt:** Cho mốc sau sửa R = 3 và W = 1; khi lệnh giao 3 U được ghi; thì từ chối, R = 3/W = 1 giữ nguyên, lưu lý do và phiên bản để tải lại. **Hoàn lỗi:** Cho khoản hoàn 100.000 đã duyệt; khi giao dịch hoàn thất bại; thì tiền nhận vẫn 320.000 và nghĩa vụ hoàn vẫn 100.000, chưa ghi đã hoàn; lưu mã giao dịch, lỗi và luồng kiểm tra/thử lại chống chi hai lần.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao dòng yêu cầu đã có tạm ứng đủ tiền vẫn không được đặt `Q_actual = A`?
2. Trong ánh xạ cùng đơn vị 1:1, khi nào `Q_actual` có thể lớn hơn F mà không phải do bản tin lặp?
3. Vì sao `Q_pending` không thể mặc nhiên cộng với W để trừ khỏi R khi tính khả dụng?
4. Khi đã chọn cách cộng sổ sửa `+2 -2 +1`, điều gì sai nếu bộ lọc tổng hợp còn loại dòng gốc +2?
5. Quy tắc tính mỗi khối 15 phút đã bắt đầu, gộp theo dòng yêu cầu khi chốt: hai đoạn hành chính 14 và 1 phút có bao nhiêu phút thực hiện và bao nhiêu khối tính phí? Vì sao không dùng hai khối?
6. “Đã duyệt hoàn” và “đã hoàn thành giao dịch hoàn” khác nhau thế nào trong báo cáo tiền?
7. Có thể lấy số dòng AuditEvent làm số U thực hiện không? Cần giữ loại liên kết nào để giải thích ai sửa lượng?

### Đáp án gợi ý tự kiểm tra

<details>
<summary>Mở đáp án Câu hỏi 1–7</summary>

1. Tạm ứng chỉ chứng minh đã nhận tiền đúng giao dịch, không chứng minh công việc diễn ra. Q_actual phải dựa vào sự kiện thực hiện được xác nhận hợp lệ; tiền còn phải đối soát nghĩa vụ cuối theo từng bên.
2. Có thể có công việc làm lại thật đã được xác nhận nhưng không đáp ứng thêm vị trí yêu cầu, hoặc công việc thật ngoài phạm vi đang chờ phân bổ theo quyền. Chỉ phần được phân bổ hợp lệ vào dòng mới tăng F; bản tin lặp không được làm tăng cả hai.
3. Một khai báo chờ có thể thuộc chính công việc đang giữ chỗ. Trừ cả hai sẽ trừ hai lần cùng lượng; khả dụng dùng R - W từ một sổ giữ chỗ có thẩm quyền, cùng liên kết khai báo/phân công để xác nhận và giải phóng đúng phần.
4. Tổng sai thành `-2 +1 = -1 U` thay vì 1 U. Phải cộng đủ cả chuỗi hoặc chỉ chọn bản hiệu lực +1 và bỏ cả bản cũ lẫn dòng đảo, không pha hai phương pháp.
5. Thực hiện là `14 +1 = 15 phút`, tính phí `ceil(15/15) = 1 khối`. Làm tròn riêng hai đoạn cho hai khối trái phạm vi gộp đã chốt; số khối là đơn vị giá, không được ghi đè phút thực tế.
6. Phê duyệt cho phép tiến hành nhưng tiền chưa rời tài khoản theo bằng chứng giao dịch. Chỉ sau khi giao dịch hoàn thành công mới giảm tiền ròng đã nhận và tất toán khoản phải hoàn tương ứng; lỗi hoặc trạng thái chưa rõ cần đối soát trước khi chi lại.
7. Không: một thao tác có thể được nhiều thành phần ghi audit và cả thao tác bị từ chối cũng có log. Giữ sổ sự kiện có lượng/đơn vị, liên kết sự kiện gốc–hồ sơ sửa–bản thay thế, tác nhân/quyền và bằng chứng; audit cho biết hành động và kết quả chứ không thay sổ sản lượng.

</details>

## Checklist nghiệm thu

- [ ] Dòng yêu cầu, sự kiện thực hiện, đầu ra, dòng phí và giao dịch tiền có định danh/liên kết riêng, không dùng một quantity cho tất cả.
- [ ] Mọi lượng có đơn vị, phiên bản định nghĩa, phạm vi tổng hợp và mốc dữ liệu; `null` không bị đổi ngầm thành 0.
- [ ] Số dư dựng lại được `A = C + F + R`, khả dụng là `R - W`; sai lệch âm được báo thay vì cắt về 0.
- [ ] Khai báo chờ không tăng F; xác nhận giải phóng đúng giữ chỗ trong cùng cập nhật, không đếm hai lần.
- [ ] Kiểm thử hai lệnh đồng thời cùng phần mở: chỉ lượng phù hợp phiên bản và khả dụng mới được nhận.
- [ ] Rút lượng chỉ tác động phần chưa làm đã duyệt; sửa sai có chuỗi nguồn, làm lại thật và sửa đầu ra được phân loại riêng.
- [ ] Gửi lại sự kiện, lệnh sửa, dòng phí hoặc yêu cầu hoàn không tạo tác động lặp; cùng mã đổi nội dung bị báo xung đột.
- [ ] Quy tắc giá chỉ rõ đơn vị tính phí, phạm vi gộp/làm tròn và điều chỉnh; không ghi đè lượng thực hiện bằng lượng quy đổi tính giá.
- [ ] Ca chính khớp 8 U = 6 U đáp ứng + 2 U rút, phí 600.000 và phần chịu phí 240.000/360.000 đồng có căn cứ.
- [ ] Đối soát riêng từng bên: khoản phải hoàn không bù chéo công nợ bên khác; phân biệt duyệt hoàn, hoàn thành công, thất bại và chưa rõ.
- [ ] Kiểm thử quyền sửa/thẩm quyền duyệt, lưu audit từ chối và truy nguồn phiên bản; giới hạn bằng chứng hiển thị theo nhiệm vụ.
- [ ] Mọi ca và bài thực hành dùng dữ liệu hành chính giả lập, không có định lượng liều hoặc hướng dẫn quyết định chuyên môn; đáp án khớp từng đề.

## Kết luận

Để trả lời đúng “yêu cầu bao nhiêu và đã thực hiện bao nhiêu”, hệ thống cần giữ riêng phạm vi đã phê duyệt, phần đã rút, sự kiện thực hiện hợp lệ và phần lượng đã phân bổ đáp ứng. Đếm theo dữ kiện có đơn vị và trạng thái, không suy ngược từ lịch, số tài liệu kết quả, trạng thái thanh toán hoặc một con số tổng không rõ nguồn.

Ca 8 U kết thúc với **6 U đã thực hiện, 2 U đã rút, 0 U còn mở**, phí ròng 600.000 đồng. Người sử dụng chịu 240.000 đồng và được hoàn phần tạm ứng dư 160.000 đồng sau quyết toán; bảo hiểm giả lập chịu 360.000 đồng và còn phải trả 240.000 đồng. Các con số chỉ khớp khi sửa số liệu không xóa lịch sử, phí dẫn được về căn cứ và tiền của từng bên được đối soát riêng.

## Tài liệu tham khảo

Các tên trường và bảng quy tắc nội bộ trong bài là thiết kế minh họa của miền nghiệp vụ, không phải yêu cầu phải triển khai một mô hình FHIR nguyên trạng. Khi trao đổi theo chuẩn, cần chốt phiên bản, hồ sơ triển khai và ngữ nghĩa ánh xạ giữa hai bên.

- **Yêu cầu và hoạt động thực hiện:** FHIR R4 định nghĩa `ServiceRequest.quantity[x]` là lượng dịch vụ được yêu cầu. Tài liệu cũng tách trạng thái của yêu cầu khỏi trạng thái hoạt động của bên thực hiện, vốn được thể hiện bằng sự kiện tương ứng hoặc Task. Điều này hỗ trợ nguyên tắc không dùng lượng yêu cầu làm bằng chứng đã thực hiện. [HL7 FHIR R4: ServiceRequest, Detailed Descriptions](https://hl7.org/fhir/R4/servicerequest-definitions.html).
- **Theo dõi công việc:** Task theo dõi hoạt động và tiến độ hoàn thành. Không suy ra số U chỉ từ trạng thái `completed` nếu hợp đồng dữ liệu chưa chỉ ra khối lượng và bằng chứng. Phần suy luận về U là cách áp dụng cho tình huống của bài. [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html).
- **Căn cứ tính phí:** ChargeItem là dữ liệu hành chính phục vụ tính phí/phân bổ chi phí, có thể được tạo khi sản phẩm/dịch vụ còn được lên kế hoạch. Nó không tự là giao dịch tiền; quy tắc tài chính cần được đánh giá để tạo tác động tài chính phù hợp. Vì vậy, sự tồn tại một ChargeItem không đủ chứng minh đã thu tiền hoặc đã thực hiện đủ lượng. [HL7 FHIR R4: ChargeItem, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/chargeitem.html).
- **Nguồn gốc phiên bản:** Provenance mô tả hoạt động cùng tác nhân và thực thể liên quan tới việc tạo, sửa hoặc ký một phiên bản dữ liệu. Bài áp dụng tư duy truy nguồn để nối khai báo cũ, quyết định sửa và bản thay thế; không khẳng định mọi trường minh họa đều là trường chuẩn Provenance. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html).
- **Audit:** AuditEvent hỗ trợ nhật ký an ninh và các hoạt động kiểm tra sử dụng dữ liệu. Bài giữ ranh giới giữa nhật ký ai truy cập/thay đổi và sổ số lượng nghiệp vụ; không dùng audit như sổ sản lượng. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Các công thức A/C/F/R, cơ chế giữ chỗ, đơn giá 100.000 đồng/U, tỷ lệ 60/40, quy tắc làm tròn 15 phút và quy trình hoàn tiền là giả định thiết kế của bài học. Chúng không phải quy tắc thu phí, chi trả hoặc phân quyền do HL7 quy định.

