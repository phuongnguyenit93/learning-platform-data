# Mô hình hóa decision, input data, business knowledge model và knowledge source

Một mô hình quyết định cần phân biệt điều phải kết luận, dữ liệu được cung cấp, logic có thể tái sử dụng và căn cứ của logic. Nếu mọi thứ đều được vẽ thành decision, người đọc khó biết đâu là dữ liệu thực tế và đâu là kết quả suy ra. Nếu chỉ có các hộp tên quy tắc, mô hình lại chưa cho biết quyết định nào sử dụng chúng và lấy đầu vào ở đâu.

Bài học tập trung vào bốn phần tử của mô hình yêu cầu quyết định: decision, input data, business knowledge model — BKM — và knowledge source. Ví dụ xuyên suốt là kiểm tra và phân luồng phiếu giả lập. Tên, mã và cách tách logic được thêm để học mô hình hóa, không phải cấu trúc của một hệ thống thực tế.

## 1. Bốn phần tử trả lời bốn câu hỏi

| Phần tử | Câu hỏi | Vai trò ngắn gọn |
|---|---|---|
| Decision | Cần kết luận gì? | Tạo đầu ra từ đầu vào bằng logic quyết định |
| Input data | Thông tin nào được cung cấp? | Dữ liệu đầu vào cho decision |
| Business knowledge model | Logic nào được gọi để sử dụng lại? | Hàm đóng gói tri thức nghiệp vụ |
| Knowledge source | Căn cứ nào hướng dẫn/quản lý logic? | Nguồn tri thức hoặc thẩm quyền của decision/BKM |

Các vai trò cơ bản này được mô tả trong [đặc tả DMN của OMG](https://www.omg.org/spec/DMN/1.3/PDF#page=36).

Cần phân biệt phần tử trên sơ đồ với nội dung bên trong. Một decision có thể có logic chi tiết; một BKM có thể đóng gói bảng quyết định hoặc dạng logic phù hợp. Một hộp trên sơ đồ chưa tự là công thức/bảng đã hoàn chỉnh.

Trong phạm vi bài này, sơ đồ giúp người đọc trả lời: kết quả nào được tạo, dựa vào thông tin nào, dùng logic nào và theo căn cứ nào. Cách triển khai, nguồn dữ liệu thực tế và quyền thao tác vẫn cần được đặc tả riêng.

## 2. Decision: kết quả cần tạo trong một ngữ cảnh

Decision nên được đặt tên theo kết luận nghiệp vụ, chẳng hạn “Tiền hợp lệ?” hoặc “Cấp duyệt yêu cầu”. Tên “Gửi phiếu” là hành động; tên “Số tiền” thường là dữ kiện; tên “Quy định phân cấp” thường là căn cứ hoặc tài liệu, không tự là kết quả quyết định.

Một decision cần có:

- Câu hỏi nghiệp vụ và mục đích sử dụng đầu ra.
- Đầu vào, ý nghĩa và phiên bản/thời điểm cần dùng.
- Loại kết quả và nghĩa từng giá trị.
- Miền áp dụng, điều kiện trước và phần chưa có căn cứ.
- Logic hoặc nơi gọi logic, cùng ví dụ kiểm chứng.

Ví dụ “Cấp duyệt yêu cầu” chỉ kết luận cấp phù hợp. Nó không đồng nghĩa “người dùng nào được phân công”, “người này có quyền thao tác lúc này không” hoặc “phiếu đã được chấp thuận”. Các câu hỏi đó có thể cần decision hoặc dữ liệu khác.

Không tạo decision cho mọi trường dữ liệu. Nếu trong phạm vi hiện tại số tiền đã được cung cấp, nó là input. Nếu cần tính một giá trị tiền từ các thành phần theo logic nghiệp vụ, giá trị tính đó có thể là đầu ra của một decision. Vai trò phụ thuộc câu hỏi và phạm vi, không chỉ tên danh từ.

## 3. Input data: thông tin được cung cấp cho mô hình

Input data biểu diễn thông tin dùng để đánh giá decision. Nó có thể đến từ biểu mẫu, công việc trước đó, một hệ thống hoặc dữ liệu đã được xác minh theo thiết kế thực tế.

Cần ghi:

| Nội dung | Ví dụ trong bài |
|---|---|
| Khái niệm và kiểu giá trị | Số tiền là giá trị số, đơn vị đồng |
| Nguồn tạo/xác minh | Cần được xác định khi triển khai thực tế |
| Phiên bản hoặc thời điểm | Giá trị tại lúc áp dụng quyết định |
| Miền giá trị | Đủ, thiếu, chưa xác minh với kết quả chứng từ |
| Dữ liệu không có/không đọc được | Cách xử lý cần được đặc tả, không tự coi là giá trị hợp lệ |
| Định danh liên kết | Thuộc phiếu/lượt hoặc lần phân công nào khi cần |

Không vẽ input data như một bước “nhập dữ liệu” trong quy trình. Nó mô tả thông tin, không mô tả người dùng đã thao tác lúc nào.

Một kết quả do công việc kiểm tra chứng từ ở ngoài mô hình này tạo ra có thể được đưa vào như input data. Nhưng cần biết nó nghĩa gì và ai xác nhận. Việc coi là input không chứng minh dữ liệu đã đầy đủ hoặc đúng.

Nếu một giá trị thực sự được tính bên trong mô hình, nên làm rõ decision tạo nó thay vì đưa cả kết quả vào như dữ liệu ngoài rồi giấu logic. Ngược lại, không dựng một decision rỗng chỉ để sao chép một giá trị đã có mà không có mục đích.

## 4. BKM: logic có tham số và cách gọi rõ ràng

BKM phù hợp khi cần đóng gói một hàm logic có thể được sử dụng trong các decision hoặc BKM khác. Nó cần có tham số, kết quả và logic đủ rõ để được gọi.

Ví dụ học tập: hàm “Chọn cấp theo ngưỡng” nhận một số tiền thuộc miền hợp lệ và trả trưởng bộ phận/giám đốc. Decision “Cấp duyệt yêu cầu” sử dụng hàm này sau khi điều kiện tiền và chứng từ đã được bảo đảm.

Điều cần đặc tả:

| Nội dung | Câu hỏi |
|---|---|
| Tên và mục đích | Logic được đóng gói để làm gì? |
| Tham số | Giá trị nào được truyền, có kiểu/đơn vị gì? |
| Điều kiện sử dụng | Miền đầu vào nào hợp lệ và điều kiện nào do bên gọi bảo đảm? |
| Kết quả | Giá trị trả về có nghĩa gì? |
| Lời gọi | Decision nào gọi, truyền tham số từ dữ liệu nào? |
| Căn cứ/phiên bản | Logic tuân theo nguồn nào và bản nào? |

Với một knowledge requirement tới BKM, logic của phần gọi phải có lời gọi và biểu thức cho các tham số; chỉ vẽ đường nối chưa thay thế việc đặc tả lời gọi. Quan hệ này được nêu trong [đặc tả DMN về knowledge requirement](https://www.omg.org/spec/DMN/1.5/PDF#page=30).

BKM không tự lấy số tiền hiện tại từ một cơ sở dữ liệu chỉ vì có tham số tên “số tiền”. Cần ánh xạ tham số từ đầu vào hoặc kết quả được cung cấp cho decision gọi.

Cũng không bắt buộc tách BKM cho mọi bảng nhỏ. Ví dụ hai dòng ngưỡng có thể đặt trực tiếp trong decision nếu chưa có nhu cầu tái sử dụng. Bài này tách BKM để thấy vai trò bốn phần tử; lựa chọn thiết kế thực tế cần có lý do.

## 5. Knowledge source: căn cứ của logic

Knowledge source có thể dùng để biểu diễn nguồn hướng dẫn hoặc thẩm quyền liên quan, chẳng hạn tài liệu quy tắc, chuyên gia/nhóm có trách nhiệm xác định logic hoặc nguồn tri thức phù hợp với phạm vi.

Nó cần được mô tả đủ để truy vết:

- Nguồn cụ thể và phạm vi nội dung.
- Phiên bản, hiệu lực hoặc phần chưa được cung cấp.
- Decision/BKM nào phụ thuộc vào nguồn đó.
- Người có thể xác nhận cách hiểu trong thực tế.
- Mâu thuẫn, giả định và điều còn mở.

Một knowledge source không phải input data của từng phiếu. Tài liệu nói ngưỡng là 20 triệu khác giá trị 25 triệu của một lượt cụ thể. Một log cho biết đã phân sai cũng không tự trở thành căn cứ cho phép phân sai.

Knowledge source và authority requirement ghi nhận căn cứ; chúng không tự thực hiện một bước đọc tài liệu hay cấp quyền cho tài khoản. Các quan hệ nguồn này mang ý nghĩa tài liệu hóa trong mô hình, như được giải thích trong [hướng dẫn về quan hệ DMN](https://www.modernanalyst.com/Resources/Articles/tabid/115/ID/3189/categoryId/4/Integrating-BPMN-and-DMN.aspx).

Trong bài tập, knowledge source là tập quy tắc giả lập được cung cấp. Không tự gán nó thành chính sách đã được một tổ chức ban hành, không tự đặt ngày hiệu lực hoặc người có quyền thay ngưỡng.

## 6. Phân biệt ba loại quan hệ

| Quan hệ | Ví dụ trong bài | Cách đọc |
|---|---|---|
| Information requirement | Số tiền → Tiền hợp lệ? | Decision cần thông tin này |
| Information requirement | Kết quả tiền hợp lệ → Cấp duyệt yêu cầu | Kết quả decision trước là thông tin cho decision sau |
| Knowledge requirement | BKM chọn cấp → Decision cấp yêu cầu | Decision gọi logic của BKM |
| Authority requirement | Nguồn quy tắc → BKM hoặc decision | Logic có căn cứ/phụ thuộc tri thức từ nguồn này |

Về ký pháp, information requirement dùng nét liền với đầu mũi tên đặc; knowledge requirement dùng nét đứt với đầu mũi tên mở; authority requirement dùng nét đứt với đầu tròn đặc. Các đường hướng về phần tử cần thông tin/tri thức/căn cứ. [OMG DMN, phần DRD requirements](https://www.omg.org/spec/DMN/1.5/PDF#page=31).

Không dùng cả ba như các mũi tên “đi bước tiếp theo”. Chúng có ý nghĩa khác nhau. Trong ví dụ phổ biến, dữ liệu đi vào decision; giá trị tham số cho BKM được ánh xạ trong lời gọi, không vẽ một information requirement từ input data vào BKM để thay ánh xạ tham số.

Bài chỉ dùng các quan hệ điển hình cần cho ví dụ; không liệt kê toàn bộ khả năng mô hình hóa nâng cao của DMN.

## 7. Ví dụ phân luồng phiếu: căn cứ và giới hạn

Quy tắc giả lập:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu hợp lệ, đủ chứng từ dưới 20.000.000 đồng tới trưởng bộ phận; từ 20.000.000 đồng tới giám đốc.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, người dùng cụ thể, quyền duyệt thay hoặc tiêu chí chấp thuận cuối cùng.

Chọn các phần tử:

| Mã | Loại | Tên và ý nghĩa |
|---|---|---|
| I1 | Input data | Số tiền, đơn vị đồng tại phiên bản áp dụng |
| I2 | Input data | Kết quả kiểm tra chứng từ từ công việc có căn cứ: đủ/thiếu/chưa xác minh |
| D1 | Decision | Tiền có đạt điều kiện số nguyên dương không? |
| D2 | Decision | Cấp duyệt yêu cầu cho lượt đã hợp lệ và đủ chứng từ |
| B1 | BKM | Chọn cấp theo ngưỡng, nhận tham số số tiền thuộc miền được phép sử dụng |
| K1 | Knowledge source | Tập quy tắc giả lập của bài; không tự là chính sách tổ chức thực tế |

D1 dùng I1. D2 cần số tiền, kết quả D1 và trạng thái I2 để xác định/kiểm soát miền sử dụng của nó. Trong ví dụ, quy trình chỉ gọi D2 sau khi tiền hợp lệ và chứng từ đủ; khi đó D2 gọi B1 với số tiền đúng phiên bản.

I2 là kết quả kiểm tra được cung cấp, không phải một danh mục chứng từ do bài tự tạo. Muốn mô hình hóa toàn bộ cách đánh giá đủ/thiếu, cần danh mục và quy tắc xác minh thực tế.

## 8. Sơ đồ DRD minh họa

Sơ đồ SVG dưới đây thể hiện cấu trúc thông tin, lời gọi logic và căn cứ. Hình không phải file DMN thực thi; cần đọc cùng miền áp dụng và logic ở phần sau.

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 980 470" role="img" aria-label="DRD minh họa decision, input data, BKM và knowledge source cho phân luồng phiếu">
  <defs>
    <marker id="dmnInfo" markerWidth="10" markerHeight="10" refX="9" refY="5" orient="auto"><path d="M0,0 L10,5 L0,10 Z" fill="#263238"/></marker>
    <marker id="dmnKnowledge" markerWidth="11" markerHeight="11" refX="10" refY="5.5" orient="auto"><path d="M1,1 L10,5.5 L1,10" fill="none" stroke="#263238" stroke-width="1.5"/></marker>
    <marker id="dmnAuthority" markerWidth="9" markerHeight="9" refX="4.5" refY="4.5" orient="auto"><circle cx="4.5" cy="4.5" r="3" fill="#263238"/></marker>
  </defs>
  <rect width="980" height="470" fill="white"/>
  <g font-family="Arial, sans-serif" font-size="15" fill="#17252a" stroke="#263238" stroke-width="1.6">
    <path d="M650,20 H860 V73 C825,57 790,89 755,73 C720,57 685,89 650,73 Z" fill="#fff4df"/>
    <text x="755" y="43" text-anchor="middle" stroke="none"><tspan x="755">K1 — Quy tắc bài tập</tspan><tspan x="755" dy="20">Knowledge source</tspan></text>
    <rect x="40" y="170" width="180" height="75" fill="#e6f2ff"/>
    <text x="130" y="199" text-anchor="middle" stroke="none"><tspan x="130">D1 — Tiền hợp lệ?</tspan><tspan x="130" dy="23">Decision</tspan></text>
    <rect x="330" y="170" width="210" height="75" fill="#e6f2ff"/>
    <text x="435" y="199" text-anchor="middle" stroke="none"><tspan x="435">D2 — Cấp duyệt yêu cầu</tspan><tspan x="435" dy="23">Decision</tspan></text>
    <path d="M670,170 H860 V225 L840,245 H650 V190 Z" fill="#eaf7ed"/>
    <text x="755" y="197" text-anchor="middle" stroke="none"><tspan x="755">B1 — Chọn cấp theo ngưỡng</tspan><tspan x="755" dy="23">Business knowledge model</tspan></text>
    <rect x="40" y="340" width="180" height="65" rx="32" fill="#f4f6f8"/>
    <text x="130" y="365" text-anchor="middle" stroke="none"><tspan x="130">I1 — Số tiền (đồng)</tspan><tspan x="130" dy="21">Input data</tspan></text>
    <rect x="330" y="340" width="210" height="65" rx="32" fill="#f4f6f8"/>
    <text x="435" y="365" text-anchor="middle" stroke="none"><tspan x="435">I2 — Kết quả chứng từ</tspan><tspan x="435" dy="21">Input data</tspan></text>
    <path d="M130,340 V245 M220,207 H330 M220,372 H275 V230 H330 M435,340 V245" fill="none" marker-end="url(#dmnInfo)"/>
    <path d="M650,207 H540" fill="none" stroke-dasharray="7 5" marker-end="url(#dmnKnowledge)"/>
    <path d="M755,82 V170 M650,48 H130 V170" fill="none" stroke-dasharray="7 5" marker-end="url(#dmnAuthority)"/>
    <text x="555" y="192" stroke="none" font-size="13">Gọi logic B1</text>
    <text x="780" y="127" stroke="none" font-size="13">Căn cứ</text>
    <text x="300" y="35" stroke="none" font-size="13">Căn cứ cho điều kiện tiền</text>
    <text x="40" y="448" stroke="none" font-size="14">Nét liền: thông tin · Nét đứt, đầu mở: lời gọi logic · Nét đứt, đầu tròn: căn cứ</text>
  </g>
</svg>

Cách đọc ví dụ:

1. I1 là giá trị của lượt cụ thể; D1 tạo kết quả hợp lệ từ giá trị đó.
2. D2 sử dụng thông tin số tiền, kết quả D1 và kết quả chứng từ I2 trong miền đã xác định.
3. D2 gọi B1; số tiền được truyền qua ánh xạ tham số trong logic của D2.
4. K1 ghi căn cứ cho D1 và B1. Đường authority không phải dữ liệu tiền hoặc một lệnh thực hiện.

D2 không phải bước “chọn trước rồi giữ kết quả”. Trên nhánh tiền sai hoặc chứng từ thiếu/chưa xác minh, quy trình không gọi D2 để tạo cấp; xử lý trước theo điều kiện đã có/còn cần xác nhận.

## 9. Logic và lời gọi cần được đặc tả bên cạnh sơ đồ

### D1: kiểm tra điều kiện tiền

D1 xác định giá trị có phải số nguyên và lớn hơn 0 không. Số 0, số âm và số dương không nguyên đều không đạt. Ví dụ 1,5 đồng là số thập phân trong bài, không phải quy định cách hệ thống phân tích một chuỗi có dấu phẩy.

Khi đầu vào không đọc được hoặc thiếu, cần hành vi/kiểu dữ liệu được xác nhận. Không tự chuyển thành tiền hợp lệ hoặc dùng nó để đi tới chọn cấp.

### B1: hàm ngưỡng dùng trong miền phù hợp

| Tham số tiền, đơn vị đồng | Giá trị trả về |
|---|---|
| <20.000.000 | Trưởng bộ phận |
| ≥20.000.000 | Giám đốc |

B1 được dùng cho giá trị thuộc miền tiền hợp lệ, trong ngữ cảnh D2 chỉ được gọi sau khi chứng từ đủ. Nếu B1 không nhận trạng thái chứng từ làm tham số, nó không thể tự xác minh chứng từ; điều kiện này phải được bảo vệ ở bên gọi và quy trình.

Không gọi B1 cho phiếu thiếu để tính sẵn cấp. Việc tách hàm không được làm mất quy tắc trả bổ sung trước chọn cấp.

### D2: kết luận cụ thể sử dụng B1

Trong miền D1 đạt và I2 = đủ, D2 truyền I1 đúng phiên bản vào tham số số tiền của B1 rồi sử dụng kết quả làm cấp yêu cầu. Đây là mô tả ý nghĩa lời gọi, chưa phải cú pháp FEEL hoặc mã thực thi của một engine cụ thể.

Dữ liệu dùng tại D1/D2 cần nhất quán. Nếu tiền thay từ 19 lên 20 triệu, kết quả dựa trên giá trị cũ không tự là căn cứ cho giá trị mới. Cách cập nhật/kiểm tra lại và xử lý phân công cũ phải được đặc tả theo quy định được xác nhận.

## 10. DMN không thay thế thứ tự công việc

Sơ đồ DRD cho thấy phụ thuộc thông tin và logic, không phải token flow BPMN. Quy tắc “kiểm tra tiền trước” cần được bảo đảm bằng cách tổ chức thực hiện, không chỉ bằng vị trí D1 bên trái D2.

Một mô tả process cho bài có thể là:

```text
Nhận lượt gửi
  → Đánh giá điều kiện tiền
      Không đạt: không đi tới chọn cấp; hành vi cụ thể cần xác nhận
      Đạt: kiểm tra chứng từ theo căn cứ đã xác nhận
          Thiếu: trả bổ sung trước chọn cấp
          Chưa xác minh: chưa có căn cứ chọn cấp
          Đủ: gọi D2, D2 dùng B1
              → phân công theo cấp và cách ánh xạ đã xác nhận
```

Đây là mô tả logic bằng văn bản. Hành vi cuối của nhánh tiền sai/chưa xác minh, nguồn danh mục và người thực hiện chưa được cung cấp đầy đủ.

Dù các quan hệ thông tin đúng, nếu thực thi gọi chọn cấp trước kiểm tra chứng từ thì quy trình vẫn sai. Dù K1 được gắn đầy đủ, không có lời gọi/tham số đúng thì B1 chưa được sử dụng đúng. Cần kiểm chứng cả cấu trúc và hành vi.

## 11. Những cách mô hình hóa dễ gây nhầm

| Cách làm | Vấn đề | Cách sửa/làm rõ |
|---|---|---|
| Vẽ số tiền thành decision nhưng chỉ đọc nguyên giá trị có sẵn | Giấu vai trò dữ kiện, có thể không có logic cần đánh giá | Xác định input hoặc decision tính giá trị nếu thật sự có logic |
| Vẽ tài liệu quy tắc thành input của từng phiếu | Nhầm căn cứ với dữ liệu trường hợp | Dùng knowledge source và mô tả phiên bản/căn cứ |
| Vẽ BKM nhưng không có tham số/lời gọi | Chưa đặc tả cách logic được sử dụng | Ghi chữ ký hàm và ánh xạ tại decision gọi |
| Nối input trực tiếp tới BKM để thay truyền tham số | Nhầm loại quan hệ trong DRD đang xét | Đưa thông tin vào decision và ánh xạ tham số trong lời gọi |
| Gắn knowledge source rồi cho rằng nó tự đọc/cập nhật chính sách | Nhầm tài liệu hóa với thực thi | Xác định quy trình quản lý/thực hiện ngoài mô hình tương ứng |
| Cho D2 trả “đã duyệt” | Vượt phạm vi chọn cấp | Giữ kết quả cấp; quyết định cuối cần dữ liệu/quy tắc khác |
| Coi mọi đường nét đứt là cùng ý nghĩa | Không phân biệt gọi logic với căn cứ | Dùng đúng loại requirement và đọc đúng hướng |
| Chỉ kiểm tra bảng B1, bỏ điểm gọi | Có thể chọn cấp quá sớm dù ngưỡng đúng | Kiểm chứng process và điều kiện trước |

Một tài liệu/người có thể là nguồn tri thức trong mô hình nhưng quyền xác nhận thực tế phải được xác định. Không tự cấp quyền sửa ngưỡng hoặc duyệt thay chỉ vì đặt tên người/nhóm trong knowledge source.

## 12. Bài thực hành phần A: dựng cấu trúc

### Đề bài

Giữ quy tắc của bài. Hãy:

1. Liệt kê I1/I2, D1/D2, B1 và K1 với loại, tên, đầu vào/đầu ra hoặc căn cứ.
2. Vẽ DRD bằng công cụ hoặc giấy, dùng đúng ba loại quan hệ như ví dụ.
3. Viết ánh xạ tham số của D2 tới B1 bằng lời; không cần cú pháp engine.
4. Nêu điều kiện khi D2/B1 không được dùng để chọn cấp.
5. Giải thích vì sao I2 không đủ để mô hình hóa toàn bộ cách xác minh chứng từ khi chưa có danh mục.
6. Giải thích knowledge source khác input và khác người có quyền thao tác cuối cùng thế nào.
7. Nếu logic chỉ dùng ở một decision và chưa cần tái sử dụng, có bắt buộc tách BKM không?
8. Nêu phần process cần kiểm chứng để giữ yêu cầu kiểm tra tiền trước.

### Gợi ý tự đối chiếu

I1/I2 là thông tin trường hợp; D1/D2 là kết luận; B1 đóng gói logic có tham số; K1 ghi căn cứ. D2 nhận thông tin cần thiết, gọi B1 bằng số tiền đúng phiên bản khi miền hợp lệ/đủ chứng từ đã được bảo đảm. Không thay ánh xạ bằng một đường input vào BKM.

Tiền không hợp lệ hoặc thiếu/chưa xác minh chứng từ không được đi tới chọn cấp như lượt đủ điều kiện. I2 chỉ là kết quả kiểm tra; danh mục/nguồn tạo kết quả còn cần xác nhận. K1 không tự thực thi hoặc cấp quyền. Tách BKM là lựa chọn có lý do, không bắt buộc để một bảng nhỏ trông đủ bốn loại phần tử. Process phải bảo đảm kiểm tra tiền, rồi chứng từ, rồi mới chọn cấp.

## 13. Bài thực hành phần B: kiểm chứng và đo

### Đề bài

Tập giả lập có sáu lượt khác nhau, cùng ngày và múi giờ, mốc chốt 10:00. Số tiền có đơn vị đồng. Dữ liệu điều kiện và lần phân công đầu tiên được giả định đầy đủ trong phạm vi; dấu “—” không phải 0.

| Lượt | Số tiền | Chứng từ/diễn biến | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| M01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| M02 | 20.000.000 | Đủ; sau sai cấp có chuyển lại | Trưởng bộ phận | 09:05 | 09:25 |
| M03 | 0 | Dừng trước chứng từ/chọn cấp | Chưa chọn | — | — |
| M04 | 25.000.000 | Thiếu; trả trước chọn cấp | Chưa chọn | — | — |
| M05 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| M06 | 18.000.000 | Đủ; còn chưa bắt đầu tại 10:00 | Trưởng bộ phận | 09:20 | — |

Không có thời điểm đúng cấp bắt đầu sau chuyển lại của M02. Bảng chưa cung cấp ai đã duyệt cuối cùng.

Thực hiện:

1. Nêu I1/I2 và kết quả D1 của các lượt; xác định lượt nào thuộc miền gọi D2.
2. Tính cấp yêu cầu theo D2/B1, so với cấp thực tế và chỉ ra sai lệch.
3. Dùng mẫu số lượt hợp lệ, đủ chứng từ có phân công đầu tiên để tính tỷ lệ sai cấp lần đầu.
4. Tính chờ hoàn tất của nhóm đủ điều kiện đã bắt đầu, trung bình và tuổi chờ mở M06.
5. Nêu dữ liệu nào nằm trong kết quả DMN và dữ liệu nào phải lấy từ thực thi để tính chỉ số.
6. Có được suy ra người đã duyệt hoặc thời gian tới đúng cấp bắt đầu của M02 từ đầu ra D2 không?

### Gợi ý tự đối chiếu

**Miền.** M01/M02/M05/M06 tiền hợp lệ, chứng từ đủ; cấp yêu cầu lần lượt trưởng bộ phận, giám đốc, giám đốc, trưởng bộ phận. M03 không đạt D1, không đi tới chọn cấp. M04 tiền đạt nhưng thiếu, trả trước chọn cấp. Không dùng B1 để tính sẵn giám đốc cho M04.

**Sai cấp.** M02 sai ở mốc 20 triệu. Có một sai trên bốn lượt đủ điều kiện đã phân công, tỷ lệ 1/4 = 25%. M03/M04 không thuộc mẫu số này; sửa sau không xóa sai lần đầu. Mô hình đúng không làm dữ liệu thực tế tự trở thành đúng.

**Chờ.** Chờ bằng mốc người nhận cùng lần phân công bắt đầu trừ lúc phân công. M01 10 phút, M02 20 phút ở người nhận lần đầu, M05 30 phút; trung bình 20 phút. M06 còn chờ, tuổi chờ mở 40 phút tại 10:00, báo riêng; không điền 0 hoặc đưa 40 vào trung bình như đã bắt đầu. Chưa có SLA để kết luận vi phạm thời hạn.

**Nguồn dữ liệu.** D2 cho cấp yêu cầu; cấp thực tế, lần phân công và thời điểm đến từ thực thi. K1 là căn cứ, không phải log. B1 không tự cho biết người nào đã thao tác. Thiếu mốc đúng cấp bắt đầu sau chuyển nên chưa đo chỉ số đó cho M02; không lấy mốc người sai cấp bắt đầu để thay.

## 14. Giữ mô hình gắn với nguồn và phiên bản

Trước khi dùng mô hình để đặc tả hoặc nghiệm thu, cần kiểm tra:

- Mỗi decision có câu hỏi và kết quả rõ, đúng phạm vi.
- Input có nghĩa, đơn vị, nguồn và thời điểm/phiên bản phù hợp.
- BKM có logic, tham số, miền sử dụng và lời gọi đúng.
- Knowledge source có căn cứ truy vết và giới hạn, không bị dùng thay thực thi/quyền thao tác.
- Loại/hướng requirement đúng vai trò thông tin, lời gọi hoặc căn cứ.
- Quy trình bảo vệ điều kiện trước, không chỉ dựa vào vị trí trên DRD.
- Ca biên, thiếu chứng từ, tiền sai và việc còn mở được kiểm chứng.
- Dữ liệu thực tế cho chỉ số được phân biệt với kết quả mong đợi của mô hình.

Bốn phần tử giúp tách điều cần kết luận, dữ liệu để kết luận, logic tái sử dụng và nguồn tri thức. Khi các vai trò đó rõ và gắn với cách gọi/thứ tự thực hiện phù hợp, BA có thể xây mô hình quyết định dễ giải thích và có căn cứ để kiểm chứng.