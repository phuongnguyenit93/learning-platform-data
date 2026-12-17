# Nghiệm thu một lần học có nhiều lần thi nhưng một kết quả được chọn

> **Trọng tâm bài học:** Nghiệm thu cách chọn kết quả chính thức của một lần đăng ký học phần khi có thi lại, thi bù hoặc phúc khảo, đồng thời truy được lần thi và phiên bản điểm nguồn. **Nguyên tắc cốt lõi:** Giữ đủ lịch sử nhưng chỉ chọn tối đa một kết quả hiện hành từ các ứng viên hợp lệ theo chính sách của đúng cơ sở, chương trình và khóa; không ép có điểm khi chưa đủ căn cứ.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi khi xác định phạm vi kết quả cần nghiệm thu.
- Tính độc lập điểm học phần, điều kiện đạt và số lượt tiêu hao theo bộ chính sách giả định `HV-MH / DG-2026.1`.
- Lập tiêu chí nghiệm thu cho việc công bố, chọn lại, phân xử đồng điểm và thu hồi toàn bộ ứng viên.
- Kiểm chứng phúc khảo làm thay phiên bản điểm mà không tăng lần thi, không giữ lại ứng viên đã hết hiệu lực.
- Thiết kế bằng chứng đối soát ảnh hưởng đến tiên quyết, danh sách chờ, tích lũy tín chỉ và xét tốt nghiệp theo chương trình của khóa.
- Phát hiện cấp trùng quyền thi cuối hoặc kết quả bị ghi đè khi nhiều thay đổi được xử lý đồng thời.

## 1. Mục tiêu nghiệp vụ của việc nghiệm thu

Một sinh viên có thể dự thi lần đầu, thi lại, thi bù hoặc thi cải thiện trong cùng một lần đăng ký học phần. Hệ thống cần giữ đủ lịch sử đó nhưng không được biến ba lần thi thành ba học phần đã hoàn thành, ba dòng tín chỉ tích lũy hoặc ba kết quả chính thức cùng hiệu lực.

Bài này tập trung vào câu hỏi nghiệm thu: **với một lần học xác định, hệ thống có chọn đúng một kết quả học phần đang có hiệu lực từ nhiều lần thi, giải thích được vì sao chọn và phản ánh nhất quán sang các nghiệp vụ liên quan hay không?**

“Một kết quả được chọn” không có nghĩa mọi thời điểm đều phải có kết quả. Khi chưa thi, đang chờ chấm, đang chờ phê duyệt hoặc toàn bộ kết quả bị thu hồi, lần học có thể chưa có kết quả chính thức. Điều cần bảo đảm là:

- Trong trạng thái chưa đủ điều kiện công bố: không tự tạo kết quả chính thức để lấp chỗ trống.
- Với lần học đã hoàn tất và đủ căn cứ chốt điểm: có đúng một kết quả học phần hiện hành.
- Khi thay đổi kết quả: giữ lịch sử kết quả từng được chọn, nhưng không để hai kết quả cùng hiệu lực cho một lần học tại cùng thời điểm nghiệp vụ.

Đây là nội dung phân tích nghiệp vụ giáo dục trong `BUSINESS_DOMAIN_EDUCATION`, không phải hướng dẫn tổng quát về viết kịch bản kiểm thử. Trọng tâm là cấu trúc học vụ, căn cứ chính sách, điểm thi, kết quả học phần và ảnh hưởng đến quyền lợi sinh viên.

## 2. Xác định đúng đơn vị cần nghiệm thu

### 2.1. Năm đối tượng không được gộp

| Đối tượng | Ý nghĩa trong bài | Ví dụ |
|---|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, có mã và số tín chỉ | `HP-CSDL`, Cơ sở dữ liệu, 3 tín chỉ |
| Lớp học phần | Một đợt tổ chức giảng dạy học phần với giảng viên, lịch và danh sách riêng | `LHP-CSDL-01` |
| Kỳ học | Khoảng thời gian tổ chức đào tạo theo lịch học vụ | `HK1-2026` |
| Lần đăng ký học phần, gọi ngắn là lần học trong bài | Quan hệ học một học phần của một sinh viên sau khi đăng ký được chấp nhận; có định danh riêng | `DK-001` của sinh viên `SV-001` |
| Lần thi | Một lượt dự thi hoặc được bố trí dự thi của sinh viên, gắn với một lần học và một thành phần đánh giá xác định | `THI-001`, `THI-002`, `THI-003` thuộc `DK-001` |

Một ca thi dùng chung cho cả lớp không đồng nhất với lần thi của từng sinh viên. Trong cùng ca, sinh viên này có kết quả hợp lệ, sinh viên khác vắng có phép, sinh viên khác đang chờ xử lý biên bản. Vì vậy, không thể chỉ gắn điểm và trạng thái vào ca thi rồi áp dụng chung cho mọi sinh viên.

Trong bài, mỗi lần thi là lượt đánh giá **thành phần cuối kỳ**. Từ điểm cuối kỳ của lượt đó và điểm quá trình được phép sử dụng, hệ thống tính một kết quả học phần ứng viên. Nếu cơ sở đào tạo tổ chức nhiều bài thi thành phần độc lập, cần chốt quy tắc tổng hợp thành phần trước; không được mặc nhiên coi từng bài thi thành phần là một kết quả học phần hoàn chỉnh.

### 2.2. Ranh giới với học lại và công nhận tín chỉ

- **Thi lại trong cùng lần học:** vẫn thuộc `DK-001`, nếu chính sách cho phép giữ điểm quá trình và thi lại thành phần cuối kỳ.
- **Học lại học phần:** sinh viên có một lần đăng ký mới, chẳng hạn `DK-002` ở kỳ sau; điểm quá trình và các lần thi của `DK-002` không nhập vào `DK-001`.
- **Cải thiện điểm:** có thể là thi thêm trong cùng lần học hoặc đăng ký học lại, tùy quy định. Phải xác nhận mô hình áp dụng trước khi nghiệm thu.
- **Công nhận tín chỉ:** là một quyết định công nhận kết quả học tập, không phải một lần thi giả. Nếu học phần được công nhận từ nguồn ngoài, xử lý theo nghiệp vụ công nhận và quy tắc chọn kết quả ở cấp chương trình, không chèn một lượt thi có điểm tự tạo.

Chọn một kết quả trong `DK-001` khác với chọn kết quả giữa `DK-001` và `DK-002` để xét tích lũy toàn khóa. Bài này nghiệm thu tầng thứ nhất; tầng thứ hai là một hợp đồng học vụ liên quan phải kiểm tra riêng.

## 3. Chốt căn cứ chính sách trước khi chốt kỳ vọng

Không có quy tắc phổ quát rằng luôn lấy điểm cao nhất, luôn lấy lần thi cuối hoặc luôn lấy điểm sau phúc khảo. Cần gắn kỳ vọng với cơ sở đào tạo, phạm vi áp dụng và phiên bản chính sách cụ thể.

Một bộ căn cứ nghiệm thu nên trả lời được các câu hỏi sau:

1. Cơ sở đào tạo nào ra quy định? Áp dụng cho hệ, bậc, ngành, chương trình và khóa nào?
2. Phiên bản chính sách nào điều chỉnh lần học? Hiệu lực theo ngày nhập học, ngày đăng ký, kỳ học hay ngày thi?
3. Có điều khoản chuyển tiếp giữa các phiên bản không? Thi lại sau ngày đổi chính sách có tiếp tục áp dụng quy định cũ không?
4. Thi lại, thi bù và cải thiện có cùng điều kiện, số lượt tối đa và cách tính điểm không?
5. Vắng có phép, vắng không phép, đình chỉ, hủy kết quả và chờ xử lý được tính vào hạn mức thế nào?
6. Chọn theo điểm thi cuối kỳ, điểm học phần tổng hợp, kết quả đạt hay một thứ tự ưu tiên khác?
7. Có điểm sàn thành phần, giới hạn điểm thi lại, quy tắc làm tròn hoặc cách quy đổi điểm chữ không?
8. Khi nào kết quả trở thành chính thức? Ai được phê duyệt, công bố, mở khóa và sửa kết quả?

Nếu các bên chưa thống nhất các câu trả lời này, nghiệm thu nên ghi nhận thiếu căn cứ thay vì tự suy ra chính sách từ màn hình đang có.

### 3.1. Bộ chính sách giả định dùng xuyên suốt ví dụ

Các dữ kiện dưới đây là **quy ước học tập của một cơ sở hư cấu**, không phải quy định của bất kỳ trường thật nào.

| Thuộc tính | Giá trị giả định |
|---|---|
| Cơ sở đào tạo | Học viện Minh Hải, mã `HV-MH` |
| Chương trình áp dụng | `CT-CNTT-2026-v1`, khóa `K2026` |
| Chính sách đánh giá | `DG-2026.1`, hiệu lực từ 01/08/2026 |
| Phạm vi fixture | Đào tạo đại học theo tín chỉ, học phần `HP-CSDL`, kỳ `HK1-2026` |
| Căn cứ gắn chính sách | Lần đăng ký học phần được chấp nhận trong phạm vi trên |
| Chuyển tiếp | Các lần thi của cùng lần học tiếp tục theo `DG-2026.1`, kể cả khi tổ chức thi sau ngày có phiên bản mới, trừ quyết định chuyển tiếp riêng |
| Thành phần điểm | Điểm quá trình 40%, điểm cuối kỳ 60%; thang điểm 10 |
| Điều kiện đạt học phần | Điểm học phần sau làm tròn từ 5,0 và điểm cuối kỳ từ 4,0 |
| Làm tròn | Tính từ điểm thành phần gốc, làm tròn điểm học phần một lần đến một chữ số thập phân; chữ số tiếp theo từ 5 thì làm tròn lên |
| Hạn mức | Tối đa 3 lượt thi cuối kỳ có tính vào hạn mức trong một lần học; phải được duyệt đủ điều kiện trước mỗi lượt |
| Cải thiện trong cùng lần học | Được phép khi chưa đóng đợt xử lý của lần học và còn hạn mức; không tự phát sinh quyền dự thi chỉ vì có chỗ trống |
| Vắng có phép đã được duyệt | Không tạo điểm số, không tính vào hạn mức; thi bù là bản ghi lần thi khác có liên kết thay thế |
| Vắng không phép đã kết luận | Ghi điểm cuối kỳ 0,0, tính vào hạn mức, có thể tạo kết quả ứng viên nếu các điều kiện công bố khác đầy đủ |
| Kết quả bị hủy | Không được chọn; việc tính lượt đã sử dụng căn cứ quyết định xử lý, không suy ra từ việc xóa khỏi tập ứng viên |
| Quy tắc chọn | Chọn kết quả học phần có điểm cao nhất trong các ứng viên chính thức, không bị hủy; nếu bằng điểm đã làm tròn, ưu tiên thời điểm dự thi sớm hơn, sau đó thứ tự lần thi do cơ sở cấp |
| Phúc khảo | Điểm sau phúc khảo được duyệt thay thế phiên bản điểm trước của chính lần thi đó; không tạo thêm lần thi |
| Khiếu nại đang xử lý | Kết quả đã công bố tiếp tục có hiệu lực và được gắn cờ đang xem xét; chỉ thay đổi khi có quyết định chính thức |

Các thành phần điểm đầu vào có tối đa hai chữ số thập phân. Thứ tự lần thi do cơ sở cấp là duy nhất trong cùng lần học, dùng để phân xử trường hợp thời điểm dự thi giống nhau; không dùng thời gian nhập dữ liệu làm tiêu chí ngầm.

Trong fixture này, điểm quá trình của `DK-001` là 7,0 và đã được duyệt. Không có trần điểm riêng cho thi lại hoặc cải thiện. Điều kiện đạt được tính lại theo chính kết quả được chọn. Một quy định khác có thể ưu tiên kết quả đạt trước rồi mới so điểm; nếu vậy phải thay cả quy tắc và dữ liệu nghiệm thu, không trộn hai cách chọn trong một kỳ vọng.

## 4. Hợp đồng kết quả: nhiều ứng viên, một lựa chọn hiện hành

### 4.1. Tập ứng viên hợp lệ

Tại một thời điểm đối chiếu, một lần thi chỉ tạo ứng viên để chọn khi thỏa mãn toàn bộ điều kiện đã chốt:

- Thuộc đúng `DK-001`, đúng học phần và đúng thành phần cuối kỳ cần đánh giá.
- Là lượt thi được phê duyệt dự thi hoặc được hợp thức hóa bằng quyết định có thẩm quyền theo chính sách.
- Có điểm cuối kỳ hợp lệ, có đủ điểm quá trình được phép dùng và có kết quả tổng hợp tính được.
- Phiên bản điểm hiện hành đã được duyệt, công bố theo quy trình của `HV-MH`.
- Không bị hủy, thu hồi hoặc thay thế bởi phiên bản điểm mới hơn trong cùng lần thi.
- Không chỉ là điểm nháp, dữ liệu nhập lỗi, hồ sơ thi bù chưa tổ chức hoặc yêu cầu phúc khảo chưa có quyết định.

Kết quả **không đạt** vẫn có thể là ứng viên chính thức. Không đạt khác với không đủ căn cứ công bố. Nếu sinh viên chỉ có một kết quả chính thức là 4,6 thì kết quả được chọn là 4,6 và trạng thái học phần là không đạt, chứ không để trống như chưa thi.

### 4.2. Kết quả cần quan sát được

Tối thiểu, người nghiệm thu phải đối chiếu được:

| Thông tin | Câu hỏi cần trả lời |
|---|---|
| Mã lần học | Kết quả thuộc lần đăng ký nào, không chỉ thuộc sinh viên nào? |
| Lần thi nguồn | Điểm hiện hành đến từ lượt thi nào? |
| Phiên bản điểm nguồn | Đang dùng điểm trước hay sau điều chỉnh? |
| Điểm tổng hợp và trạng thái đạt | Tính theo thành phần và ngưỡng nào? |
| Chính sách đã áp dụng | Cơ sở, phiên bản và phạm vi chương trình nào? |
| Lý do chọn | Cao nhất, phân xử đồng điểm hay quyết định ngoại lệ nào? |
| Hiệu lực | Đang tạm tính, chính thức, đang xem xét hay đã bị thay thế? |
| Lịch sử | Trước đây chọn gì, ai phê duyệt thay đổi và từ khi nào? |

Chỉ hiển thị con số cuối cùng mà không truy được nguồn là chưa đủ để nghiệm thu. Ngược lại, một danh sách đầy đủ mọi điểm thi nhưng không xác định được điểm nào đang được sử dụng cũng chưa đáp ứng nghiệp vụ.

### 4.3. Luồng chọn lại kết quả và đối soát

```mermaid
flowchart TD
    A["Tiếp nhận công bố hoặc quyết định điều chỉnh"] --> B["Kiểm tra đúng lần đăng ký, thẩm quyền và chính sách"]
    B --> C{"Hồ sơ hợp lệ?"}
    C -->|Không| D["Từ chối hoặc chuyển đối soát, giữ kết quả có hiệu lực"]
    C -->|Có| E["Cập nhật phiên bản điểm và quyết định có hiệu lực"]
    E --> F["Lọc ứng viên chính thức của đúng lần đăng ký"]
    F --> G{"Còn ứng viên?"}
    G -->|Không| H["Gỡ lựa chọn đã hết hiệu lực, ghi trạng thái chờ xử lý"]
    G -->|Có| I["Tính điểm, điểm sàn và phân xử đồng điểm"]
    I --> J["Chọn một nguồn hiện hành theo chính sách"]
    H --> K["Ghi lịch sử trước và sau, không xóa lần thi"]
    J --> K
    K --> L["Đối soát bảng điểm, tiên quyết và tích lũy"]
    L --> M{"Đủ bằng chứng và nơi dùng điểm đã nhất quán?"}
    M -->|Có| N["Kết luận đạt phạm vi nghiệm thu"]
    M -->|Không| O["Ghi nơi còn chờ và hạn xử lý đã thỏa thuận"]
```

Nhánh không còn ứng viên chỉ được dùng sau một thay đổi có căn cứ làm hết hiệu lực toàn bộ ứng viên, không phải vì một lần nhập mới bị lỗi. Luồng cấp quyền dự thi và tính hạn mức là kiểm tra riêng trước tổ chức thi; sơ đồ này không biến thao tác công bố điểm thành việc tự cấp quyền thi.

## Sản phẩm mẫu: nghiệm thu DK-001 đầu-cuối

### 5.1. Dữ liệu nền

- Sinh viên: `SV-001`, thuộc khóa `K2026`, chương trình `CT-CNTT-2026-v1`.
- Học phần: `HP-CSDL`, 3 tín chỉ.
- Lớp học phần: `LHP-CSDL-01`, kỳ `HK1-2026`.
- Lần học: `DK-001`, đăng ký đã được chấp nhận, không bị hủy.
- Chính sách: `HV-MH / DG-2026.1`.
- Điểm quá trình hiện hành đã duyệt: 7,0, trọng số 40%.
- Ba lượt thi đã được duyệt đúng điều kiện, có tính vào hạn mức; mọi điểm ở bảng sau đều đã công bố, chưa phúc khảo và chưa bị hủy.

### 5.2. Ba kết quả ứng viên

Công thức của fixture:

```text
Điểm học phần gốc = 7,0 × 0,4 + Điểm cuối kỳ × 0,6
Điểm học phần = làm tròn một lần đến 1 chữ số thập phân
Đạt = Điểm học phần >= 5,0 VÀ Điểm cuối kỳ >= 4,0
```

| Lần thi | Ngày dự thi | Điểm cuối kỳ | Điểm học phần gốc | Điểm sau làm tròn | Đạt? |
|---|---|---:|---:|---:|---|
| `THI-001` | 10/12/2026 | 3,0 | 4,60 | 4,6 | Không |
| `THI-002` | 20/12/2026 | 6,0 | 6,40 | 6,4 | Có |
| `THI-003` | 28/12/2026 | 5,0 | 5,80 | 5,8 | Có |

Kết quả kỳ vọng:

```text
Lần học: DK-001
Kết quả hiện hành: 6,4 — Đạt
Lần thi nguồn: THI-002
Phiên bản điểm nguồn: THI-002-v1
Lý do chọn: điểm học phần cao nhất trong các ứng viên hợp lệ
Số kết quả chính thức hiện hành của DK-001: 1
Số lần thi lưu trong lịch sử: 3
Số lượt đã tính vào hạn mức: 3
Tín chỉ của lần học đủ điều kiện chuyển sang xét tích lũy: 3, không phải 9
```

Ca này phân biệt rõ “lấy điểm cao nhất” với “lấy lần thi cuối”: `THI-003` là lượt cuối nhưng không được chọn. Đồng thời, `THI-001` vẫn được giữ nguyên trong lịch sử, không bị xóa vì đã có lần thi đạt.

“Đủ điều kiện chuyển sang xét tích lũy” chưa đồng nghĩa đã có thêm 3 tín chỉ mới ở toàn khóa. Nếu học phần đã được công nhận hoặc đã đạt ở một lần học khác, tầng xét tích lũy còn phải chống tính trùng theo chương trình áp dụng.

### 5.3. Bộ tiêu chí chấp nhận hoàn chỉnh

Đây là sản phẩm bàn giao cho ca nghiệm thu: dữ liệu nền tại mục 5.1, phép tính tại mục 5.2 và các tiêu chí dưới đây phải được đối chiếu cùng nhau. Các dòng SP-01 đến SP-03 là một diễn biến liên tiếp; SP-04 và SP-05 là hai nhánh độc lập khởi tạo lại từ trạng thái ba lượt chuẩn đã công bố.

| Mã | Given — Điều kiện đầu vào | When — Sự kiện | Then — Kết quả phải quan sát được |
|---|---|---|---|
| SP-01 | `DK-001`, quá trình 7,0 đã duyệt, chưa có ứng viên | Công bố `THI-001-v1`, cuối kỳ 3,0 | Chọn 4,6, không đạt; một lượt đã dùng; chưa thỏa tiên quyết `HP-CSDLNC` |
| SP-02 | SP-01 đã đạt; `THI-002-v1` cuối kỳ 6,0 đã duyệt dự thi | Nhập nháp, sau đó duyệt và công bố `THI-002-v1` | Trước công bố giữ 4,6; sau công bố chọn 6,4, đạt, nguồn `THI-002-v1`; hai lượt đã dùng; giữ lịch sử 4,6 |
| SP-03 | SP-02 đã đạt; lượt cải thiện thứ ba được duyệt đúng hạn mức | Công bố `THI-003-v1`, cuối kỳ 5,0; đối soát và đóng đợt | Vẫn chọn 6,4; lịch sử có ba lần thi và ba lượt đã dùng; chỉ một lựa chọn hiện hành; bảng điểm dùng 6,4; xét tiên quyết được chuyển sang kiểm tra các điều kiện đăng ký còn lại |
| SP-04 | Bộ ba chuẩn có hiệu lực; hồ sơ phúc khảo `THI-003` chưa kết luận | Duyệt và công bố quyết định sửa cuối kỳ thành 7,0 | Trước quyết định vẫn 6,4; sau đó chọn 7,0 từ `THI-003-v2`; `v1` hết hiệu lực, vẫn ba lượt; đối soát lại nơi đang dùng 6,4 |
| SP-05 | Bộ ba chuẩn có hiệu lực, sau đó cả ba ứng viên bị thu hồi bằng quyết định có thẩm quyền | Ghi nhận đầy đủ hiệu lực thu hồi và chọn lại | Không còn nguồn hiện hành; không giữ 6,4 và không tạo điểm 0 giả; giữ lịch sử, quyết định và danh sách nghiệp vụ cần xử lý lại |

Đầu ra nghiệm thu SP-03 phải kèm bộ giá trị hoàn chỉnh tại mục 5.2 và các bằng chứng: ba phiên bản nguồn đã công bố, một lựa chọn hiện hành, lịch sử thay đổi, kết quả kiểm tra tiên quyết theo `CT-CNTT-2026-v1`, và trạng thái đối soát bảng điểm/tích lũy. Không kết luận đã cộng thêm tín chỉ toàn khóa hoặc đã nhận vào lớp tiếp theo nếu chưa có căn cứ riêng.

### 5.4. Vì sao thiết kế như vậy?

1. **Dùng lần đăng ký làm ranh giới chọn:** `DK-001` khóa tập ứng viên, tránh kéo điểm cao của lần học lại `DK-002` vào lịch sử sai. Cấp chương trình có quy tắc tích lũy riêng, không được giả lập bằng sửa nguồn của lần học cũ.
2. **Tách lần thi và phiên bản điểm:** phúc khảo đổi giá trị của một lần thi; lưu `THI-003-v2` cùng căn cứ giúp giải thích điểm mới mà không tiêu hao thêm lượt hoặc cho hai phiên bản cạnh tranh lấy điểm cao nhất.
3. **Tách đủ điều kiện công bố, cách chọn và điều kiện đạt:** kết quả 4,6 có thể là chính thức nhưng không đạt; điểm nháp 8,2 không được chọn dù cao hơn. Ba bước riêng giúp phát hiện lỗi mà một ô điểm tổng hợp dễ che khuất.
4. **Đối soát tới nghiệp vụ tiêu thụ:** một nguồn đúng ở màn hình chấm điểm chưa đủ khi tiên quyết hoặc bảng điểm còn giữ phiên bản cũ. Việc chọn lại phải đi cùng bằng chứng nơi dùng điểm đã cập nhật hoặc đang chờ trong giới hạn được duyệt.

SP-05 là nhánh ngoại lệ quan trọng: yêu cầu “một kết quả được chọn” không được lấn át tính hợp lệ. Nếu không còn ứng viên, đầu ra đúng là trạng thái chưa có kết quả hiện hành có lý do, không phải một con số để đủ trường bắt buộc.

## 6. Các bất biến dùng làm tiêu chí nghiệm thu

### 6.1. Bất biến về định danh và số lượng

1. Mọi lần thi nguồn của kết quả `DK-001` phải thuộc chính `DK-001`.
2. Một kết quả hiện hành không được tham chiếu đồng thời hai phiên bản điểm trái ngược của cùng lần thi.
3. Một lần học có tối đa một lựa chọn chính thức hiện hành tại cùng thời điểm hiệu lực.
4. Khi đã chốt hoàn tất và còn ít nhất một ứng viên hợp lệ, phải xác định được đúng một lựa chọn theo chính sách.
5. Khi không còn ứng viên hợp lệ, không giữ một con trỏ đến kết quả đã bị hủy chỉ để thỏa điều kiện “có một kết quả”.
6. Một yêu cầu nhập hoặc công bố bị gửi lại không được tạo thêm lần thi, thêm lượt đã sử dụng hay thêm lịch sử thay đổi giả.

### 6.2. Bất biến về học vụ

- Điểm thấp không đồng nghĩa với thiếu dữ liệu; điểm 0 không đồng nghĩa với chưa nhập điểm.
- Thêm lần thi không tự động làm thay đổi học phần, lớp học phần, kỳ học hoặc lần đăng ký.
- Phúc khảo sửa điểm của lượt thi nguồn, không tăng số lượt thi.
- Học lại ở kỳ khác có lần đăng ký mới, không mở rộng hạn mức của lần học cũ.
- Điểm quá trình không được lấy từ lần học khác chỉ vì cùng mã học phần.
- Điểm học phần phải tuân thủ điểm sàn thành phần, không chỉ dựa vào tổng có trọng số.
- Một kết quả bị hủy không được dùng để xét đạt tiên quyết, mở quyền tốt nghiệp hoặc in như kết quả hiện hành.
- Đổi kết quả được chọn không được làm tích lũy tín chỉ lặp lại hoặc tự phát sinh thêm học phí học phần.

### 6.3. Bất biến về hiệu lực và lịch sử

Mỗi thay đổi lựa chọn cần có dấu vết về trạng thái trước, trạng thái sau, nguyên nhân, người hoặc quyết định phê duyệt, phiên bản chính sách và thời điểm hiệu lực. Quyền xem lịch sử không đồng nghĩa với quyền sửa lịch sử.

Nếu hệ thống lưu nhiều bản kết quả theo thời gian, điều đó không vi phạm yêu cầu một kết quả hiện hành. Vi phạm xảy ra khi các khoảng hiệu lực chồng lấn trái phép hoặc các màn hình tại cùng thời điểm lại coi những bản khác nhau là kết quả chính thức.

## 7. Nghiệm thu theo diễn biến, không chỉ theo ảnh chụp cuối cùng

### 7.1. Công bố lần thi đầu tiên

**Đầu vào:** chỉ có `THI-001-v1`, điểm cuối kỳ 3,0, đã duyệt và công bố.

**Kỳ vọng:** chọn 4,6, trạng thái không đạt. Sinh viên thấy kết quả không đạt cùng lần thi nguồn. Không ghi “chưa có điểm”. Chưa ghi nhận học phần đã đạt khi kiểm tra điều kiện tiên quyết.

### 7.2. Nhập điểm thi lại nhưng chưa công bố

**Đầu vào:** thêm điểm nháp `THI-002-v1` là 6,0.

**Kỳ vọng:** điểm chính thức của `DK-001` vẫn là 4,6. Màn hình của cán bộ có thể hiển thị điểm dự kiến 6,4 nhưng phải phân biệt với kết quả đã công bố. Sinh viên và các nghiệp vụ tiêu thụ kết quả chính thức không được chuyển sang trạng thái đạt sớm.

### 7.3. Công bố điểm thi lại

**Đầu vào:** `THI-002-v1` được phê duyệt và công bố hợp lệ.

**Kỳ vọng:** kết quả hiện hành chuyển từ 4,6 sang 6,4, nguồn `THI-002-v1`. Lịch sử ghi rõ kết quả 4,6 từng có hiệu lực nhưng đã bị thay thế. Lượt thi thứ nhất không biến mất.

### 7.4. Công bố lượt cải thiện có điểm thấp hơn

**Đầu vào:** `THI-003-v1` được công bố với điểm cuối kỳ 5,0.

**Kỳ vọng:** vẫn chọn 6,4 từ `THI-002-v1`. Lịch sử tiếp nhận lần thi thứ ba được ghi lại, nhưng không được phát sinh một sự kiện “đổi điểm hiện hành thành 5,8”. Phiếu điểm thi của `THI-003` vẫn ghi đúng 5,0; điểm học phần hiện hành vẫn là 6,4.

### 7.5. Đóng đợt xử lý

**Đầu vào:** cơ sở đào tạo đóng đợt xử lý điểm của `DK-001`.

**Kỳ vọng:** khóa các đường nhập điểm hoặc đăng ký cải thiện thông thường theo chính sách. Nếu sau đó có quyết định phúc khảo hay quyết định hủy kết quả, chỉ luồng có thẩm quyền tương ứng được mở lại việc xử lý. Không chấp nhận sửa lén bằng cách nhập thêm một bản ghi thi mang ngày quá khứ.

## 8. Ma trận tình huống trọng yếu

Các ca dưới đây **độc lập**, khởi tạo lại từ bộ dữ liệu chuẩn trừ khi mô tả nói khác. Không cộng dồn các lần thi phát sinh ở ca này sang ca khác để rồi kết luận vượt hạn mức.

| Mã | Tình huống | Kỳ vọng chính |
|---|---|---|
| NT-01 | Chưa có lần thi, điểm quá trình đã có | Không có kết quả học phần chính thức; không tự cho điểm 0 |
| NT-02 | Chỉ có `THI-001` chính thức 4,6 | Có một kết quả hiện hành không đạt |
| NT-03 | Ba lần thi chuẩn đều chính thức | Chọn `THI-002-v1`, 6,4; giữ đủ ba lượt |
| NT-04 | `THI-003` có điểm nháp cuối kỳ 9,0 | Không dùng 8,2 dự kiến để thay 6,4 chính thức |
| NT-05 | Hai lượt thi có cùng điểm học phần sau làm tròn | Dùng tiêu chí phân xử đã chốt, không chọn ngẫu nhiên theo thứ tự truy xuất |
| NT-06 | Chỉ có một lượt với cuối kỳ 3,9 và quá trình 7,0 | Tổng 5,14 làm tròn 5,1 nhưng không đạt do cuối kỳ dưới 4,0 |
| NT-07 | Chỉ có một lượt với cuối kỳ 4,0 và quá trình 7,0 | Tổng 5,2, đạt đúng biên điểm cuối kỳ |
| NT-08 | Thiếu điểm quá trình được duyệt | Chưa tạo ứng viên học phần hoàn chỉnh; không thay thiếu dữ liệu bằng 0 |
| NT-09 | Nhập điểm cuối kỳ ngoài 0 đến 10 hoặc sai định dạng | Không công bố; báo rõ dữ liệu không hợp lệ, không cắt ngầm về giới hạn |
| NT-10 | Thêm lượt tính hạn mức thứ tư khi đã dùng ba lượt | Không duyệt theo quy trình thường; yêu cầu quyết định ngoại lệ nếu chính sách cho phép |
| NT-11 | Gửi lại cùng hồ sơ công bố | Không nhân đôi lần thi, kết quả hiện hành hoặc lượt đã sử dụng |
| NT-12 | `DK-002` cùng sinh viên, cùng học phần, có điểm cao hơn | Không đưa điểm của `DK-002` vào tập ứng viên `DK-001` |
| NT-13 | Dữ liệu thi có sinh viên đúng nhưng lần đăng ký sai | Chặn hoặc đưa vào đối soát; không tự ghép theo mã học phần |
| NT-14 | Phiên bản chính sách mới có hiệu lực trước lần thi lại | Theo điều khoản chuyển tiếp của `DG-2026.1`, không tự chuyển sang phiên bản mới |
| NT-15 | Kết quả tốt nhất bị hủy bằng quyết định có hiệu lực | Loại ứng viên bị hủy, tính lại lựa chọn và đồng bộ ảnh hưởng |
| NT-16 | Mọi ứng viên đều bị hủy | Không còn lựa chọn hiện hành; trạng thái chờ xử lý lại, không giữ điểm giả |

### 8.1. Ca đồng điểm phải đủ khả năng phân xử

Tạo hai lượt thi đã công bố, cùng điểm học phần 6,4; một lượt dự thi ngày 20/12 và một lượt ngày 28/12. Theo `DG-2026.1`, lượt ngày 20/12 được chọn. Đảo thứ tự nhập dữ liệu và chạy lại: kết quả phải không đổi.

Nếu hai lượt có cùng thời điểm dự thi, dùng thứ tự lần thi do cơ sở cấp. Trường hợp dữ liệu thiếu cả căn cứ phân xử cần được báo lỗi dữ liệu hoặc chuyển xử lý theo quy trình đã chốt; không ngầm dùng mã cơ sở dữ liệu hay người vừa lưu cuối cùng để giải quyết quyền lợi học vụ.

### 8.2. Ca biên làm tròn

Giữ điểm quá trình 7,0, dùng cuối kỳ 4,25:

```text
7,0 × 0,4 + 4,25 × 0,6 = 5,35
Điểm học phần theo DG-2026.1 = 5,4
Điểm cuối kỳ 4,25 >= 4,0 nên kết quả đạt
```

Cần đối chiếu cả dữ liệu gốc lẫn số hiển thị. Không làm tròn điểm cuối kỳ 4,25 xuống 4,2 trước rồi mới tổng hợp; cách đó có thể đổi điểm học phần. Không coi số thập phân được định dạng bằng dấu phẩy hay dấu chấm là một quy định học vụ khác nhau.

## 9. Ngoại lệ vắng thi, thi bù và hủy kết quả

### 9.1. Vắng có phép không phải một điểm 0

Trong một ca độc lập, sinh viên được xếp `THI-B01` nhưng vắng có phép đã duyệt. Hệ thống cần thể hiện:

- Có hồ sơ đã bố trí dự thi, lý do vắng và quyết định chấp nhận.
- Không có điểm cuối kỳ để tạo ứng viên học phần từ `THI-B01`.
- Lượt tính hạn mức của bản ghi này bằng 0 theo `DG-2026.1`.
- Lượt thi bù `THI-B02` là bản ghi mới, có liên kết thay thế `THI-B01`; nếu thực sự dự thi thì tính hạn mức theo quy định.

Vì vậy, số bản ghi lịch sử lần thi có thể lớn hơn số lượt tính hạn mức. Phải nghiệm thu hai con số riêng. Đổi số thứ tự hiển thị không được làm mất hồ sơ vắng có phép, cũng không được tự tạo quyền thi không giới hạn.

Vắng có phép đang chờ duyệt chưa được coi là đã duyệt. Với fixture này, trường hợp chưa kết luận phải được giữ ở trạng thái chờ, không tự cho 0 hoặc tự miễn tính lượt.

### 9.2. Vắng không phép là một kết luận học vụ

Theo fixture, vắng không phép đã được kết luận tạo cuối kỳ 0,0 và tiêu hao một lượt. Với quá trình 7,0, điểm học phần là 2,8, không đạt. Hệ thống phải truy được căn cứ vắng không phép; không cho phép người nhập điểm dùng ô trống thay cho quyết định này.

Không lấy quy tắc 0 điểm của fixture áp vào cơ sở đào tạo khác mà chưa có chính sách tương ứng.

### 9.3. Hủy kết quả không đồng nghĩa xóa lần thi

Khởi tạo từ bộ chuẩn, có quyết định hủy `THI-002-v1`. Khi quyết định có hiệu lực:

1. Kết quả `THI-002-v1` không còn trong tập ứng viên.
2. `THI-003-v1` trở thành nguồn của kết quả hiện hành 5,8.
3. Lịch sử vẫn thể hiện `THI-002`, điểm đã từng công bố và quyết định hủy, theo quyền truy cập phù hợp.
4. Số lượt đã sử dụng chỉ thay đổi nếu quyết định hoặc chính sách quy định như vậy. Không suy ra “bỏ ứng viên thì trả lại một lượt”.
5. Các nơi đang dùng 6,4 phải nhận được thay đổi hoặc xuất hiện trong danh sách cần đối soát.

Nếu quyết định yêu cầu ghi nhận chế tài theo mô hình khác, chẳng hạn một kết quả không đạt có hiệu lực, cần một ca nghiệm thu riêng theo quyết định đó. Không được tự diễn giải mọi lệnh hủy thành điểm 0.

## 10. Phúc khảo và sửa điểm: thay phiên bản, không tăng lần thi

### 10.1. Trước khi có quyết định

Từ bộ chuẩn, sinh viên đề nghị phúc khảo `THI-003`. Trong thời gian chờ xử lý, `THI-003-v1` vẫn có cuối kỳ 5,0 và điểm học phần 5,8. Theo chính sách giả định, kết quả hiện hành vẫn là 6,4 từ `THI-002-v1`, có thể kèm thông tin hồ sơ phúc khảo đang xử lý.

Không cho yêu cầu phúc khảo tự nó làm tăng điểm, hủy kết quả đang dùng hoặc tạo một lần thi mới.

### 10.2. Sau quyết định tăng điểm

Quyết định đã duyệt sửa điểm cuối kỳ của `THI-003` từ 5,0 lên 7,0:

```text
THI-003-v1: cuối kỳ 5,0 -> học phần 5,8 -> phiên bản bị thay thế
THI-003-v2: cuối kỳ 7,0 -> học phần 7,0 -> phiên bản hiện hành của THI-003
```

Kết quả `DK-001` chuyển sang 7,0 từ `THI-003-v2`. Tổng số lần thi vẫn là 3 và tổng số lượt tính hạn mức vẫn là 3. Không tồn tại đồng thời hai ứng viên độc lập `THI-003-v1` và `THI-003-v2` để lấy điểm lớn hơn; phiên bản cũ đã hết hiệu lực theo quyết định.

### 10.3. Sau quyết định giảm điểm

Ở một ca độc lập khác, phúc khảo sửa `THI-002` từ cuối kỳ 6,0 xuống 4,0. Phiên bản mới tạo điểm học phần 5,2. Khi đó, kết quả tốt nhất còn hiệu lực là 5,8 từ `THI-003-v1`.

Không giữ điểm 6,4 với lý do “đó từng là điểm cao nhất”. Quy tắc cao nhất chỉ áp dụng giữa các phiên bản **hiện còn hiệu lực**, không bảo lưu một điểm đã bị thay thế.

### 10.4. Sửa điểm quá trình có thể ảnh hưởng nhiều ứng viên

Nếu có quyết định sửa điểm quá trình của chính `DK-001`, cần xác định quyết định áp dụng cho những lượt thi nào. Trong fixture, các lượt đều sử dụng điểm quá trình hiện hành của lần học; sửa điểm quá trình phải tính lại toàn bộ ứng viên liên quan rồi chọn lại.

Nếu cơ sở đào tạo quy định mỗi lượt thi giữ một bản điểm quá trình tại thời điểm riêng, bộ dữ liệu phải lưu được căn cứ đó và nghiệm thu theo quy định ấy. Không được vừa giữ điểm quá trình cũ ở lượt này, vừa dùng điểm mới ở lượt khác chỉ vì các màn hình tính vào những ngày khác nhau.

## 11. Xử lý đồng thời và công bố theo đợt

### 11.1. Hai thay đổi cùng tác động một lần học

Ví dụ hai cán bộ gần như cùng lúc:

- Công bố quyết định phúc khảo `THI-003-v2`, tạo ứng viên 7,0.
- Công bố quyết định hủy `THI-002-v1`.

Kết quả cuối phải phản ánh cả hai quyết định: `THI-003-v2` là nguồn hiện hành, `THI-002-v1` đã bị loại. Không để việc lưu sau ghi đè lựa chọn dựa trên ảnh dữ liệu cũ, làm sống lại điểm đã hủy hoặc bỏ qua điểm phúc khảo.

Tiêu chí nghiệp vụ không bắt buộc một công nghệ khóa cụ thể. Cần quan sát được rằng:

- Mỗi quyết định được tiếp nhận đúng một lần.
- Việc chọn lại dùng tập dữ liệu có hiệu lực nhất quán.
- Nếu phát hiện xung đột, hệ thống yêu cầu nạp lại hoặc xử lý lại rõ ràng, không báo thành công với kết quả sai.
- Sau khi hoàn tất xử lý, chỉ có một kết quả hiện hành và có thể giải thích được bằng hai quyết định đã duyệt.

### 11.2. Hai hồ sơ tranh lượt thi cuối cùng

Khi `DK-001` đã dùng hai lượt, có hai yêu cầu dự thi khác nhau cùng xin lượt thứ ba. Không được duyệt cả hai rồi mới phát hiện đã vượt hạn mức khi nhập điểm. Hệ thống phải kiểm tra cả lượt đã sử dụng và quyền dự thi đang được giữ chỗ theo quy trình của cơ sở, để chỉ duyệt một quyền sử dụng lượt cuối hoặc đưa xung đột vào xử lý.

Phân biệt xung đột này với **tranh suất lớp hoặc ca thi cuối**: có quyền thi còn hạn mức không đồng nghĩa ca thi còn chỗ; có chỗ trong ca thi không đồng nghĩa sinh viên còn quyền thi.

### 11.3. Nhập điểm hàng loạt và gửi lại hồ sơ

Một tệp nhập có thể chứa nhiều dòng cho cùng một lần học. Trước khi công bố, cần phát hiện các dòng trùng lần thi, sai lần đăng ký, sai phiên bản điểm hoặc thiếu quyết định xử lý. Đặc biệt:

- Không lấy dòng đứng cuối tệp làm kết quả được chọn.
- Không chọn theo thứ tự xử lý tệp nếu chính sách quy định theo điểm và ngày dự thi.
- Nếu một phần hồ sơ thất bại, phải nêu rõ dòng nào chưa tiếp nhận, dòng nào đã được công bố; không báo toàn đợt thành công.
- Chạy lại cùng hồ sơ không sinh bản ghi thi hoặc khoản thu mới.
- Sau khi sửa dòng lỗi, phải có cách đối soát kết quả cuối của từng lần học, không chỉ đối soát số dòng đã nhập.

## 12. Kiểm chứng các nghiệp vụ liên quan theo đúng chương trình của khóa

### 12.1. Tiên quyết và đăng ký học phần tiếp theo

Giả định `CT-CNTT-2026-v1` quy định `HP-CSDL` phải đạt trước khi đăng ký `HP-CSDLNC`. Với `DK-001`:

- Khi mới có 4,6 chính thức: chưa thỏa điều kiện đạt tiên quyết.
- Khi 6,4 chính thức được công bố: kết quả đạt có thể được dùng để xét tiên quyết, cùng các điều kiện đăng ký khác.
- Khi điểm đạt bị thu hồi và không còn kết quả đạt hợp lệ: phải tính lại trạng thái điều kiện, không tiếp tục dùng dữ liệu cũ mà không cảnh báo.

Nếu sinh viên đã được nhận vào lớp học phần tiếp theo trước khi thu hồi điểm, không mặc nhiên xóa đăng ký đó. Cần thực hiện quy trình của cơ sở: cảnh báo, tạm giữ, xin quyết định ngoại lệ hoặc hủy theo thẩm quyền. Hệ thống phải cung cấp danh sách bị ảnh hưởng và căn cứ để xử lý.

### 12.2. Trùng lịch, suất cuối và danh sách chờ

Để nghiệm thu đầu-cuối, chuẩn bị thêm bối cảnh độc lập: `LHP-CSDLNC-01` còn một suất, có danh sách chờ và có lịch học xác định.

| Thay đổi kết quả | Điều phải kiểm chứng |
|---|---|
| `DK-001` chuyển từ không đạt sang đạt | Sinh viên đủ điều kiện học vụ để được xét, nhưng vẫn phải kiểm tra lịch, hạn đăng ký và chỗ trống |
| Hai sinh viên cùng đủ điều kiện nhờ công bố điểm | Không nhận cả hai vào suất cuối; áp dụng quy tắc cấp suất của cơ sở |
| Sinh viên đang trong danh sách chờ | Điểm đạt không tự vượt thứ tự chờ hoặc tạo đăng ký đã chấp nhận |
| Chỗ được nhả khi kết quả đã thay đổi | Kiểm tra lại điều kiện hiện hành trước khi nâng từ chờ lên nhận lớp |
| Lịch thi bù trùng lịch học hoặc lịch thi khác | Giải quyết theo chính sách lịch thi; không đánh dấu hợp lệ chỉ vì hệ thống đang cần một điểm để chốt |

Các điều kiện này không làm thay đổi công thức chọn điểm của `DK-001`. Chúng kiểm tra rằng kết quả được chọn được sử dụng đúng phạm vi, không biến một thay đổi điểm thành quyền đăng ký vô điều kiện.

### 12.3. Học phí và lệ phí thi

Học phí của lần đăng ký và lệ phí thi lại có thể là các nghĩa vụ khác nhau. Trong nghiệm thu:

- Ba lượt thi của `DK-001` không tự tạo ba lần thu học phí học phần.
- Chỉ phát sinh lệ phí thi lại hoặc phúc khảo khi có chính sách tài chính và sự kiện đủ căn cứ tương ứng.
- Việc đổi lần thi được chọn không tự thu lại phí đã ghi nhận cho một lượt thi.
- Nếu học phí hoặc nghĩa vụ tài chính là điều kiện dự thi, cần kiểm tra đúng thời điểm và đúng loại nợ theo quy định; không tự biến một khoản nợ phát sinh sau này thành lý do hủy điểm đã công bố.

Fixture `DG-2026.1` không quy định số tiền lệ phí. Vì vậy bài không đưa ra một mức thu giả rồi coi đó là tiêu chí nghiệm thu tài chính.

### 12.4. Bảng điểm, tích lũy và xét tốt nghiệp

Bảng điểm tổng hợp hiển thị một kết quả hiện hành của `DK-001`, có thể mở chi tiết để xem mọi lượt thi theo quyền. Màn hình lịch sử thi được phép có ba dòng; báo cáo kết quả học phần không được cộng thành ba học phần.

Khi kết quả được chọn thay đổi, cần đối chiếu các nơi tiêu thụ có liên quan:

- Điểm và trạng thái đạt của lần học.
- Danh sách học phần đã đạt theo chương trình áp dụng cho khóa.
- Số tín chỉ tích lũy sau khi giải quyết học lại và công nhận tín chỉ.
- Điểm trung bình theo công thức, thang quy đổi và phạm vi của cơ sở.
- Điều kiện xét tốt nghiệp và các hồ sơ đang chờ duyệt.

Không lấy trực tiếp trung bình các điểm 4,6; 6,4; 5,8 để tính điểm trung bình toàn khóa. Nguồn đầu vào phải là kết quả chính thức được phép sử dụng theo chính sách tích lũy. Với hồ sơ tốt nghiệp đã duyệt, thay đổi hồi tố cần quy trình xử lý riêng; không chỉ sửa con số trên màn hình rồi coi hồ sơ đã được điều chỉnh đầy đủ.

## 13. Quyền hạn, ngoại lệ được duyệt và khả năng giải trình

Cần tách quyền nhập điểm, kiểm tra điểm, phê duyệt, công bố, xử lý phúc khảo và mở khóa kết quả. Tên vai trò có thể khác giữa các cơ sở, nhưng nghiệm thu phải kiểm chứng được giới hạn quyền, không chỉ kiểm tra người có đầy đủ quyền làm được mọi bước.

Các ca cần có:

1. Người chỉ nhập điểm không thể biến điểm nháp thành kết quả chính thức.
2. Người xem bảng điểm không thể đổi lần thi nguồn.
3. Người sửa điểm sau khóa phải có quyết định hoặc căn cứ mở lại, không chỉ có quyền sửa chung.
4. Nếu có chọn kết quả bằng quyết định ngoại lệ, phải ghi rõ phạm vi, lý do, người duyệt và thời hạn hoặc hiệu lực. Không cung cấp một nút “chọn điểm này” bỏ qua mọi điều kiện.
5. Quyết định ngoại lệ về hạn mức thi không mặc nhiên cho phép sửa công thức điểm, vượt điểm sàn hoặc bỏ qua việc công bố.

Quyền xem của sinh viên cần đủ để hiểu kết quả của mình và tình trạng phúc khảo, nhưng không để lộ biên bản, hồ sơ kỷ luật hoặc thông tin sinh viên khác vượt phạm vi được phép. Bằng chứng nghiệm thu dùng dữ liệu giả hoặc được che thông tin khi chia sẻ ra ngoài nhóm có thẩm quyền.

## 14. Hồ sơ bằng chứng nghiệm thu

Một kết luận đạt nên kèm bằng chứng liên kết được từ dữ liệu đầu vào tới nơi sử dụng kết quả, thay vì chỉ có ảnh số 6,4 trên giao diện.

| Nhóm bằng chứng | Nội dung tối thiểu |
|---|---|
| Căn cứ | Cơ sở `HV-MH`, chương trình `CT-CNTT-2026-v1`, khóa `K2026`, chính sách `DG-2026.1` và phạm vi áp dụng |
| Dữ liệu gốc | `DK-001`, các lượt thi, điểm thành phần, trạng thái và quyết định liên quan |
| Phép tính đối chiếu | Các điểm 4,6; 6,4; 5,8 được tính độc lập từ công thức của fixture |
| Lựa chọn hiện hành | Một nguồn `THI-002-v1`, điểm 6,4, trạng thái đạt, lý do chọn |
| Lịch sử thay đổi | Trước và sau công bố, phúc khảo hoặc hủy kết quả; người duyệt và hiệu lực |
| Giới hạn | Số bản ghi thi khác số lượt tính hạn mức trong ca vắng có phép |
| Đầu-cuối | Bảng điểm, tiên quyết, tích lũy và đối soát nơi sử dụng điểm |
| Phục hồi | Kết quả sau thử gửi lại hồ sơ, xử lý xung đột và tiếp tục đợt nhập lỗi |

Nếu các nơi dùng kết quả cập nhật theo đợt chứ không tức thời, cần chốt trước thời hạn cập nhật chấp nhận được, cách thấy trạng thái đang xử lý và cách đối soát các nơi chưa cập nhật. Không dùng câu “rồi sẽ đồng bộ” làm bằng chứng đạt. Tại thời điểm kết luận, phải biết nơi nào đã phản ánh phiên bản mới và nơi nào còn chờ xử lý.

### Điều kiện kết thúc nghiệm thu cho bộ fixture

- Các ca định danh sai, thiếu dữ liệu, chưa công bố và dữ liệu không hợp lệ đều không tạo lựa chọn chính thức sai.
- Ca chuẩn chọn 6,4 từ `THI-002-v1`, không phải 5,8 chỉ vì đó là lượt cuối.
- Phúc khảo làm thay đổi phiên bản và có thể thay lựa chọn, nhưng không tăng số lần thi.
- Hủy ứng viên tốt nhất dẫn tới chọn lại đúng; hủy mọi ứng viên dẫn tới trạng thái chưa có kết quả hiện hành có căn cứ.
- Hạn mức được kiểm tra trước khi cấp quyền thi, kể cả tình huống đồng thời.
- Không có hai lựa chọn hiện hành, không có tín chỉ bị nhân đôi và không có lịch sử bị xóa để che kết quả cũ.
- Các bên sử dụng kết quả nhận đúng phiên bản hoặc có trạng thái chờ đối soát trong giới hạn đã thỏa thuận.
- Vấn đề còn tồn tại được phân loại theo ảnh hưởng học vụ và có người chịu trách nhiệm; lỗi ảnh hưởng điểm chính thức, quyền dự thi, tiên quyết hoặc tốt nghiệp không bị bỏ qua chỉ vì màn hình cuối trông hợp lý.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả học vụ | Cách sửa cụ thể |
|---|---|---|
| Chọn 5,8 vì `THI-003` được nhập cuối | Nhầm thời điểm nhập với quy tắc chọn; làm mất kết quả tốt hơn mà `DG-2026.1` cho phép giữ | Lọc ứng viên có hiệu lực rồi so điểm đã làm tròn và tiêu chí phân xử; với bộ chuẩn phải chọn `THI-002-v1`, 6,4, dù đảo thứ tự nhập |
| Gộp điểm 8,0 của `DK-002` vào `DK-001` | Ghép theo sinh viên + học phần, bỏ ranh giới lần đăng ký; sai cả hạn mức lẫn nguồn trên bảng điểm | Từ chối nguồn khác mã lần đăng ký; giữ `DK-001` và `DK-002` riêng rồi xét tích lũy theo chính sách chương trình |
| Dùng cả `THI-003-v1` và `THI-003-v2` làm hai ứng viên sau phúc khảo | Coi sửa điểm là thi thêm; có thể giữ điểm cũ đã bị giảm hoặc tăng sai số lượt | Đánh dấu phiên bản cũ bị thay thế, chỉ dùng phiên bản hiện hành đã công bố; ba lần thi vẫn là ba, kể cả phúc khảo giảm điểm |
| Đổi vắng có phép thành điểm 0 hoặc thay điểm thiếu bằng 0 | Gộp trạng thái học vụ với điểm số; làm sinh viên bị tính trượt và tiêu hao lượt sai | Lưu quyết định vắng riêng; ca đã duyệt có phép không tạo ứng viên, không tính lượt trong fixture; chỉ ghi 0 khi có kết luận vắng không phép đúng chính sách |
| Hủy `THI-002` rồi xóa lịch sử hoặc tự trả một lượt | Nhầm loại khỏi tập ứng viên với khôi phục quyền thi; mất căn cứ và có thể cấp lượt thứ tư trái phép | Giữ hồ sơ hủy và lịch sử, chọn lại 5,8 từ `THI-003-v1`; chỉ thay số lượt khi quyết định có điều khoản tương ứng |
| Công bố hai quyền dùng lượt cuối vì hai ca thi đều còn chỗ | Kiểm tra chỗ ca thi nhưng bỏ quyền đang giữ ở cấp lần học; sinh viên vượt hạn mức trước lúc nhập điểm | Kiểm tra thống nhất lượt đã dùng và quyền dự thi đang được giữ của `DK-001`; chỉ cấp một quyền cuối, xử lý yêu cầu còn lại theo quy trình, độc lập với sức chứa ca |
| Báo đạt vì tổng 5,1 dù cuối kỳ 3,9 | Chỉ nhìn điểm tổng hợp, bỏ điểm sàn thành phần; cấp sai tiên quyết hoặc điều kiện tốt nghiệp | Tính trạng thái đạt bằng cả tổng đã làm tròn và cuối kỳ gốc; với `DG-2026.1`, 3,9 dưới sàn 4,0 nên không đạt |

## Bài thực hành

### Đề bài

Dùng đúng dữ liệu nền `HV-MH / DG-2026.1 / DK-001` ở trên. Xét từng tình huống độc lập:

1. `THI-001` đã công bố. `THI-002` đã dự thi hợp lệ và tính lượt, có điểm cuối kỳ 8,0 nhưng điểm chưa duyệt; `THI-003` chưa tổ chức. Kết quả nào chính thức? Con số nào chỉ được gọi là dự kiến? Nêu số lượt đã dùng, tách khỏi số kết quả đã công bố.
2. Chỉ có `THI-001-v1` chính thức trong một ca độc lập, với cuối kỳ 3,9, quá trình 7,0. Tính tổng gốc, tổng sau làm tròn và trạng thái đạt; nêu ảnh hưởng đến tiên quyết `HP-CSDLNC`. Có được xem học phần là đạt vì tổng điểm làm tròn trên 5,0 không?
3. Bộ ba chuẩn đã công bố. Một lần đăng ký mới `DK-002` ở kỳ sau có điểm học phần 8,0. Có được thay lựa chọn trong `DK-001` bằng điểm đó không? Xuất bảng hai phạm vi “chọn trong lần học” và “xét toàn khóa”, nêu căn cứ cần bổ sung để xét điểm toàn khóa, học lại và công nhận tín chỉ.
4. Cả ba lượt chuẩn đã công bố. Phúc khảo `THI-003` đã duyệt và công bố cuối kỳ 7,0. Chọn nguồn nào? Bao nhiêu lượt được tính vào hạn mức? Lập đối chiếu trước/sau về phiên bản nguồn, điểm hiện hành và nơi cần cập nhật.
5. Cả ba lượt chuẩn đã công bố. Có quyết định hủy `THI-002`, không hoàn lại lượt đã sử dụng. Kết quả mới là gì? Sinh viên có tự được thêm lượt thi thứ tư không? Viết ba tiêu chí nghiệm thu cho chọn lại, giữ lịch sử và quyền thi sau hủy.
6. `DK-001` chỉ đã hoàn tất `THI-001` và `THI-002` theo điểm chuẩn, chưa có `THI-003`. Hai yêu cầu cùng xin quyền thi cuối khi đã sử dụng hai lượt. Một yêu cầu chọn ca còn suất cuối, yêu cầu kia chọn ca khác còn nhiều chỗ. Những kiểm tra nào phải độc lập với số chỗ của ca thi? Đầu ra gồm hai tiêu chí Given–When–Then chứng minh không cấp trùng quyền cuối và không bỏ qua xung đột lịch; nêu cách xử lý yêu cầu không được cấp, không tự giả định được duyệt thêm lượt.

Trước khi xem phần tự đối chiếu, hãy ghi rõ kết quả hiện hành, lần thi và phiên bản nguồn, trạng thái đạt, số lượt tính hạn mức, căn cứ chính sách và tác động cần đối soát cho từng tình huống.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. Chính thức vẫn là 4,6 từ `THI-001-v1`, không đạt. Điểm dự kiến từ `THI-002` là `2,8 + 4,8 = 7,6`, chưa được dùng như kết quả đã công bố nên tiên quyết vẫn chưa đạt. Đã dùng hai lượt vì `THI-002` đã dự thi hợp lệ dù điểm chưa duyệt; chỉ có một kết quả ứng viên chính thức, không được đếm số điểm đã công bố để suy ra hạn mức còn lại.
2. Không đạt. Tổng là 5,14, làm tròn 5,1 nhưng cuối kỳ 3,9 dưới điểm sàn 4,0 của `DG-2026.1`. Nguồn vẫn là `THI-001-v1`, một lượt đã dùng; có điểm chính thức không đồng nghĩa đã đạt tiên quyết `HP-CSDLNC`.
3. Không thay nguồn trong `DK-001`. Bảng phạm vi cần có dòng “trong lần học: chỉ ba ứng viên của `DK-001`, chọn 6,4 từ `THI-002-v1`” và dòng “toàn khóa: xét riêng `DK-002` 8,0 cùng các nguồn hợp lệ khác theo chính sách tích lũy”. Cần chương trình áp dụng cho khóa, quy tắc chọn giữa các lần học, thay thế điểm và công nhận tín chỉ để tránh cộng trùng; dữ kiện chưa đủ để chốt điểm toàn khóa.
4. Trước phúc khảo chọn 6,4 từ `THI-002-v1`; sau quyết định chọn 7,0 từ `THI-003-v2`, đạt. Vẫn có ba lượt tính hạn mức; `THI-003-v1` bị thay thế chứ không là lượt thứ tư. Cần đối soát bảng điểm, tiên quyết, tích lũy và hồ sơ tốt nghiệp liên quan vì các nơi đó có thể còn giữ nguồn 6,4.
5. Chọn 5,8 từ `THI-003-v1`, đạt; vẫn đã dùng ba lượt. Ba tiêu chí: khi hủy có hiệu lực thì nguồn 6,4 bị loại và mọi nơi dùng điểm được đối soát; khi xem lịch sử vẫn truy được `THI-002` và quyết định hủy; khi xin lượt thứ tư theo luồng thường thì bị chặn vì quyết định không trả lượt. Muốn thêm lượt phải có căn cứ ngoại lệ hợp lệ, không được cấp tự động vì một kết quả bị hủy.
6. Kết quả vẫn là 6,4, đạt, từ `THI-002-v1`; đã dùng hai lượt, việc giữ quyền thứ ba chưa tự tạo thêm điểm. Tiêu chí A: **Given** đã dùng hai lượt, hai yêu cầu đều đủ điều kiện khác và chưa giữ quyền cuối, **When** cùng xin quyền thứ ba, **Then** chỉ một quyền được cấp theo quy tắc duyệt của cơ sở, yêu cầu còn lại bị chặn hoặc chuyển đối soát; không tính riêng hạn mức theo từng ca. Tiêu chí B: **Given** ca dự kiến trùng một lịch bắt buộc của sinh viên, **When** xét cấp quyền hoặc chuyển ca, **Then** không đánh dấu sẵn sàng dự thi chỉ vì còn chỗ; chuyển xử lý theo chính sách lịch trước khi xác nhận. Phải kiểm tra hạn mức, quyền đang giữ, điều kiện dự thi, lịch cá nhân và quy tắc duyệt độc lập với sức chứa. Đề không cho thứ tự ưu tiên và chính sách giải quyết trùng lịch cụ thể nên không thể chỉ định yêu cầu thắng hoặc tự bỏ qua lịch.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bất biến là “tối đa một kết quả hiện hành” thay vì “mọi lúc phải có đúng một điểm”?
2. Một ca thi dùng chung có thể thay định danh lần thi của từng sinh viên không? Vì sao?
3. Vì sao số bản ghi lần thi có thể khác số lượt tính hạn mức mà không phải lỗi đếm?
4. Khi hai điểm học phần bằng nhau sau làm tròn, dùng ngày nhập dữ liệu để chọn có bảo đảm đúng `DG-2026.1` không?
5. Chính sách mới có hiệu lực trước ngày thi lại có tự thay thế chính sách đang gắn với lần đăng ký không?
6. Bảng điểm đã đổi nguồn nhưng xét tiên quyết còn giữ nguồn cũ: có thể kết luận ca đầu-cuối đạt chỉ bằng ảnh bảng điểm không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Khi chưa có điểm chính thức hoặc mọi ứng viên đã bị thu hồi, ép một điểm sẽ tạo dữ liệu học vụ giả. Chỉ khi đủ căn cứ chốt và còn ứng viên hợp lệ mới yêu cầu đúng một lựa chọn, còn lịch sử có thể chứa nhiều kết quả từng có hiệu lực.
2. Không. Ca thi mô tả đợt tổ chức chung, còn mỗi sinh viên có lần đăng ký, trạng thái dự thi và quyết định xử lý khác nhau. Dùng ca thi thay định danh cá nhân sẽ gộp nhầm vắng có phép, điểm thi và hạn mức.
3. Trong fixture, vắng có phép đã duyệt vẫn có hồ sơ lần thi nhưng không tiêu hao lượt, rồi lượt thi bù được lưu riêng có liên kết. Vì hai số đo trả lời hai câu hỏi khác nhau, phải đối chiếu quyết định từng hồ sơ chứ không lấy số dòng làm số lượt đã dùng.
4. Không. `DG-2026.1` dùng thời điểm dự thi sớm hơn, sau đó thứ tự lần thi do cơ sở cấp. Ngày nhập có thể đổi khi nhập lại hoặc nhập theo đợt, nên dùng nó sẽ làm kết quả phụ thuộc thao tác thay vì chính sách.
5. Không tự động. Điều khoản chuyển tiếp của fixture giữ `DG-2026.1` cho các lượt của cùng lần học trừ quyết định chuyển tiếp riêng. Ở cơ sở thật phải kiểm tra phạm vi và căn cứ hiệu lực, không chọn chính sách theo ngày hiện tại một cách máy móc.
6. Không. Phạm vi đầu-cuối còn bao gồm nơi sử dụng kết quả. Cần bằng chứng tiên quyết đã nhận đúng phiên bản hoặc trạng thái chờ đối soát trong thời hạn được thỏa thuận; hết thời hạn mà vẫn sai thì không đạt dù ảnh bảng điểm đúng.

</details>

## Checklist nghiệm thu

- [ ] Mọi dữ liệu và kỳ vọng ghi rõ `HV-MH`, `CT-CNTT-2026-v1`, `K2026`, `DG-2026.1` và phạm vi lần đăng ký; không lẫn quy định của cơ sở khác.
- [ ] Tập ứng viên của `DK-001` không chứa lần thi của `DK-002`, điểm nháp, phiên bản bị thay thế hoặc kết quả đã hủy.
- [ ] Tự tính lại 4,6; 6,4; 5,8 từ điểm thành phần gốc và kiểm tra điểm sàn 3,9/4,0, biên làm tròn 5,35 thành 5,4.
- [ ] Ca chuẩn chọn duy nhất `THI-002-v1`, 6,4; ca đồng điểm vẫn cùng nguồn khi đảo thứ tự nhập; ca hết ứng viên không giữ nguồn đã thu hồi.
- [ ] Phúc khảo tăng và giảm điểm đều thay đúng phiên bản, chọn lại đúng tập có hiệu lực và không tăng số lần thi hay lượt đã dùng.
- [ ] Vắng có phép, vắng chưa kết luận và vắng không phép có trạng thái, điểm và cách tính lượt đúng từng quyết định.
- [ ] Hai yêu cầu đồng thời không cùng chiếm quyền thi cuối; kiểm tra riêng sức chứa, điều kiện dự thi và xung đột lịch trước xác nhận.
- [ ] Gửi lại hồ sơ công bố không nhân đôi lần thi, khoản thu hoặc kết quả; đợt nhập lỗi chỉ rõ hồ sơ nào chưa được công bố.
- [ ] Bảng điểm, tiên quyết, danh sách chờ và tích lũy dùng đúng phiên bản hoặc có trạng thái đối soát trong hạn; không tự cấp suất cuối hay cộng trùng tín chỉ khi điểm đổi.
- [ ] Học lại và công nhận tín chỉ được xét ở cấp chương trình theo đúng khóa, không chèn lần thi giả hoặc thay lịch sử `DK-001`.
- [ ] Hồ sơ sau khóa chỉ sửa theo thẩm quyền, có lịch sử trước/sau và quyết định; tài liệu chia sẻ không lộ dữ liệu sinh viên ngoài phạm vi.
- [ ] Kết luận cuối kèm bằng chứng nguồn, phép tính, hạn mức và tác động học vụ; lỗi ảnh hưởng điểm chính thức, tiên quyết hoặc tốt nghiệp chưa xử lý không bị bỏ qua.

## 16. Tóm tắt

Nghiệm thu nhiều lần thi trong một lần học không dừng ở việc tìm số lớn nhất. Phải chứng minh đúng ranh giới lần đăng ký, đúng tập ứng viên có hiệu lực, đúng phiên bản chính sách của cơ sở đào tạo và đúng cách chọn, kể cả khi có phúc khảo, vắng thi, hủy kết quả hoặc xử lý đồng thời.

Kết quả đạt yêu cầu là **giữ đủ lịch sử, chọn tối đa một kết quả chính thức hiện hành và dùng đúng kết quả đó ở các nghiệp vụ liên quan**. Khi lần học đủ điều kiện chốt, lựa chọn phải là duy nhất và giải thích được; khi chưa đủ căn cứ, hệ thống phải thể hiện trạng thái chờ thay vì tạo một điểm tưởng như hợp lệ.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học**, tra cứu tại [cổng Bộ GDĐT](https://moet.gov.vn/).
   Dùng Điều 9 về đánh giá và tính điểm học phần, cùng quy chế đào tạo cụ thể của cơ sở, để đối chiếu căn cứ đánh giá, thi lại và học lại; cần kiểm tra văn bản sửa đổi và phạm vi áp dụng trước khi lập kỳ vọng thực tế.
2. **European Commission — ECTS Users’ Guide 2015**, tra cứu tại [cổng European Education Area](https://education.ec.europa.eu/).
   Dùng các phần assessment, credit accumulation và recognition để phân biệt kết quả đánh giá, tín chỉ được tích lũy và công nhận kết quả; không lấy số lần thi làm số tín chỉ đã đạt.
3. **Quality Assurance Agency for Higher Education — UK Quality Code, Advice and Guidance: Assessment**, tra cứu tại [QAA](https://www.qaa.ac.uk/).
   Dùng để tham chiếu nguyên tắc đánh giá nhất quán, minh bạch, xử lý kết quả và quyền lợi người học khi xây dựng bằng chứng nghiệm thu; không coi hướng dẫn này là chính sách bắt buộc của cơ sở Việt Nam.

Các nguồn trên là căn cứ tra cứu chuyên ngành, không xác nhận công thức 40%/60%, điểm sàn 4,0 hoặc hạn mức ba lượt của ví dụ. Những giá trị đó chỉ thuộc bộ dữ liệu học tập hư cấu `HV-MH / DG-2026.1`; khi nghiệm thu cơ sở thật phải có quy chế, quyết định và phiên bản hiệu lực tương ứng.
