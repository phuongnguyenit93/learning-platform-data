# Kết quả thi chuẩn đầu ra nội bộ và lần thi lại

> **Trọng tâm bài học:** xác định kết quả thi nội bộ nào được dùng để kết luận đáp ứng chuẩn đầu ra, đồng thời kiểm soát quyền đăng ký thi lại của từng sinh viên. **Nguyên tắc cốt lõi:** giữ riêng lần đăng ký, lần thi và bản sửa kết quả; mọi kết luận phải truy được chương trình của khóa, chính sách của cơ sở đào tạo, nguồn minh chứng và mốc xét.

## Mục tiêu học tập

- Phân biệt lần đăng ký thi, hồ sơ lần thi, lượt bị tính và bản sửa kết quả sau phúc khảo.
- Xác định minh chứng đạt từng kỹ năng theo chương trình, phiên bản chuẩn và hiệu lực tại mốc xét.
- Tính số lượt đã dùng, lượt còn lại và phạm vi kỹ năng được thi lại trong chính sách minh họa.
- Kiểm chứng điều kiện tiên quyết, trùng lịch, tranh suất cuối và việc gọi người từ danh sách chờ.
- Thiết kế đầu ra kết luận có truy vết, bao gồm tác động khi kết quả bị sửa, hủy hoặc được công nhận từ nguồn khác.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một sinh viên có thể đã thi nhiều lần, đạt từng kỹ năng ở những lần khác nhau, có kết quả đang phúc khảo và vẫn còn một đợt thi chưa công bố điểm. Câu hỏi của hệ thống không chỉ là “điểm lần gần nhất bao nhiêu?” mà là:

- Kết quả nào đã có hiệu lực, thuộc đúng chuẩn và được phép dùng cho sinh viên này?
- Sinh viên đã đáp ứng chuẩn đầu ra tại mốc xét nào, bằng những minh chứng nào?
- Sinh viên được thi lại phần nào, còn bao nhiêu lượt và có đủ điều kiện đăng ký không?
- Nếu một kết quả bị sửa hoặc hủy, những kết luận và hồ sơ xét tốt nghiệp nào cần xem xét lại?

Trong phạm vi **BUSINESS_DOMAIN_EDUCATION**, bài học tập trung vào kết quả kỳ thi chuẩn đầu ra do cơ sở đào tạo tổ chức và cách quản lý thi lại. Tuyển sinh, nhập học và chương trình áp dụng cho khóa cung cấp ngữ cảnh của người học; đăng ký, lịch thi, điểm và xét tốt nghiệp là các nghiệp vụ liên quan. Không trình bày lại kỹ thuật BA cơ bản.

**Không có một ngưỡng đạt, số lần thi lại hay thời hạn bảo lưu dùng chung cho mọi trường.** Các quy tắc dưới đây là tình huống học tập giả định, phải thay bằng quy định đã được phê duyệt của cơ sở đào tạo khi áp dụng thực tế.

## 2. Phân biệt các đối tượng dễ bị nhập làm một

| Khái niệm | Ý nghĩa trong nghiệp vụ | Không được đồng nhất với |
|---|---|---|
| Chuẩn đầu ra | Yêu cầu người học cần đáp ứng, có mã chuẩn, phiên bản và thành phần đánh giá | Một học phần hoặc một điểm thi |
| Học phần | Đơn vị kiến thức trong chương trình, có thể là điều kiện được dự thi | Bằng chứng tự động đạt chuẩn đầu ra |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ học | Phòng thi hoặc đợt thi chuẩn đầu ra |
| Kỳ học | Đơn vị thời gian tổ chức đào tạo | Một lần thi hoặc một lần đăng ký |
| Đợt thi, ca thi | Đơn vị tổ chức đánh giá có lịch, địa điểm, sức chứa và danh sách dự thi | Lần thi của từng sinh viên |
| Lần đăng ký thi | Yêu cầu giữ chỗ/dự thi, có thể bị hủy hoặc nằm trong danh sách chờ | Một lượt thi đã bị tính |
| Lần thi | Hồ sơ một người dự một đợt thi, gắn tập kỹ năng, tình trạng dự thi và kết quả | Bản sửa điểm sau phúc khảo |
| Kết quả một lần thi | Kết quả của đúng lần thi và những kỹ năng đã dự | Kết luận đáp ứng toàn bộ chuẩn |
| Kết luận đáp ứng chuẩn | Quyết định được suy ra từ các minh chứng hợp lệ tại mốc xét | Điểm tổng hoặc điểm của lần thi gần nhất |
| Học lại | Đăng ký học lại học phần theo chính sách học vụ | Thi lại chuẩn đầu ra nội bộ |
| Công nhận kết quả/tín chỉ | Một quyết định nghiệp vụ riêng theo hồ sơ và thẩm quyền | Tự chép điểm ngoài hệ thống thành điểm thi nội bộ |

Một người có thể học lại học phần ngoại ngữ nhưng chưa đăng ký thi chuẩn đầu ra. Ngược lại, người đã hoàn thành học phần có thể chỉ cần thi lại một kỹ năng. Không tạo đăng ký học lại chỉ vì một lần thi chuẩn đầu ra chưa đạt.

## 3. Tình huống quy định của một cơ sở đào tạo

### 3.1. Nền tảng chương trình và phiên bản chính sách

Giả định cơ sở đào tạo **Hải Minh**, dùng các quy định sau để minh họa. Đây không phải quy định thật hay diễn giải văn bản pháp luật.

| Phạm vi | Chương trình | Chính sách thi nội bộ áp dụng |
|---|---|---|
| Khóa tuyển sinh K2025, ngành QTKD | CT-QTKD-2025.1 | HM-CDR-2026.2, hiệu lực từ 01/09/2026 |
| Khóa tuyển sinh K2024, ngành QTKD | CT-QTKD-2024.2 | HM-CDR-2025.1, tiếp tục áp dụng cho khóa này |

Chuẩn cần xét cho K2025 là **NN-NB-01 phiên bản 2**, gồm Nghe, Đọc, Viết, Nói. Chương trình CT-QTKD-2025.1 yêu cầu hoàn thành học phần NN102 trước khi đăng ký thi nội bộ lần đầu. Việc hoàn thành NN102 chỉ mở quyền dự thi, không thay thế kết quả đạt chuẩn.

Để thấy sự khác biệt giữa các khóa, giả định HM-CDR-2025.1 của K2024 yêu cầu hoàn thành NN101 và chỉ cho thi lại trọn bộ bốn kỹ năng. Không áp dụng cơ chế thi lại từng kỹ năng của K2025 cho K2024 chỉ vì hai sinh viên thi cùng ngày.

Khi chuyển ngành, chuyển chương trình hoặc có quyết định chuyển tiếp, hệ thống phải có căn cứ xác định chương trình và chính sách áp dụng. Không tự chọn chính sách mới nhất theo ngày hiện tại, cũng không ghi đè căn cứ của các quyết định cũ.

### 3.2. Bộ quy tắc minh họa cho K2025

Trong phần còn lại của bài, nếu không nói khác, mọi tình huống đều thuộc Hải Minh, CT-QTKD-2025.1 và HM-CDR-2026.2:

1. Mỗi kỹ năng dùng điểm nguyên từ 0 đến 100; đạt khi điểm từ 50 trở lên. Không lấy điểm trung bình để bù một kỹ năng dưới ngưỡng.
2. Lần đầu thi cả bốn kỹ năng. Thi lại chỉ đăng ký các kỹ năng chưa có minh chứng đạt còn hiệu lực.
3. Được tính tối đa **ba lượt thi**, gồm lượt đầu. Một lần dự một đợt thi được tính một lượt, dù thi lại một hay nhiều kỹ năng.
4. Có mặt dự thi hợp lệ thì tính lượt. Vắng không có lý do được chấp thuận cũng tính lượt nhưng không phát sinh điểm. Hủy trước hạn, hoãn được duyệt hoặc lần thi bị hủy kết quả do lỗi tổ chức thì không tính lượt.
5. Minh chứng đạt từng kỹ năng trong năm đánh giá 01/09/2026–31/08/2027 được sử dụng đến hết ngày 31/08/2027, theo ngày địa phương của cơ sở đào tạo. Không ghép với kết quả ngoài năm hoặc ngoài phiên bản chuẩn nếu chưa có quyết định tương đương.
6. Điểm chỉ dùng làm minh chứng khi bản kết quả đã được duyệt và công bố chính thức. Bản nháp, điểm đang nhập hoặc bản đã bị thay thế/hủy không được sử dụng.
7. Phúc khảo tiếp nhận trong bảy ngày lịch sau ngày công bố, bắt đầu từ ngày kế tiếp ngày công bố. Theo chính sách giả định này, điểm có thể tăng, giảm hoặc giữ nguyên. Việc nộp đơn không tự đổi điểm đang có hiệu lực.
8. Phúc khảo tạo bản sửa của kết quả cùng lần thi, không tạo lần thi mới và không cộng hoặc hoàn lại lượt.
9. Kết luận đáp ứng chuẩn được lập tại một mốc xét xác định, dựa trên minh chứng còn hiệu lực. Đây không phải chứng nhận vĩnh viễn và không tự động đồng nghĩa đủ điều kiện tốt nghiệp.
10. Khi đã hết ba lượt mà vẫn thiếu minh chứng, hồ sơ chuyển sang xử lý theo thẩm quyền. Nhân viên không được tự mở lượt thứ tư; mọi ngoại lệ phải có quyết định và phạm vi áp dụng được lưu riêng.

Điểm vắng thi không được mặc định thành 0. “Không có điểm vì vắng” và “dự thi được 0 điểm” khác nhau về dữ kiện, thống kê và khả năng khiếu nại.

## 4. Hồ sơ cần quản lý và quan hệ giữa chúng

| Hồ sơ | Dữ liệu nghiệp vụ cốt lõi | Mục đích |
|---|---|---|
| Yêu cầu chuẩn của sinh viên | Sinh viên, khóa, ngành, chương trình áp dụng, mã/phiên bản chuẩn, căn cứ chính sách | Xác định đang cần đáp ứng điều gì |
| Đợt/ca thi | Mã đợt, kỹ năng tổ chức, thời gian, địa điểm, sức chứa, hạn đăng ký/hủy, chính sách áp dụng | Tổ chức thi và kiểm tra điều kiện giữ chỗ |
| Đăng ký thi | Mã đăng ký, sinh viên, ca, kỹ năng, trạng thái, thời điểm, kết quả kiểm tra điều kiện | Quản lý chỗ thi và danh sách chờ |
| Hồ sơ lần thi | Mã lần thi, đăng ký nguồn, đợt thi, kỹ năng thực dự, tình trạng hiện diện/xử lý, có tính lượt hay không, lý do | Theo dõi lịch sử và giới hạn số lượt |
| Bản kết quả | Mã lần thi, kỹ năng, điểm, kết luận kỹ năng, số bản sửa, trạng thái duyệt/công bố, người duyệt, thời điểm hiệu lực | Lưu điểm chính thức và lịch sử thay đổi |
| Đơn phúc khảo | Kết quả được yêu cầu xem lại, thời điểm nộp, tình trạng xử lý, quyết định và bản kết quả thay thế | Chứng minh vì sao điểm thay đổi |
| Minh chứng đạt | Kỹ năng, bản kết quả nguồn, chuẩn/phiên bản tương ứng, khoảng hiệu lực, tình trạng bị thu hồi | Ghép kết quả giữa các lần thi theo quy định |
| Kết luận đáp ứng chuẩn | Mốc xét, từng minh chứng đã dùng, chính sách, kết luận, bản sửa và quan hệ thay thế | Giải thích được vì sao đạt/chưa đạt tại một thời điểm |

Không dùng “lần thi số 2” làm định danh duy nhất. Mã lần thi phải ổn định; việc hủy một lần thi không được làm đổi mã các lần sau. **Số hồ sơ lần thi** và **số lượt bị tính** là hai đại lượng khác nhau.

Ví dụ có bốn hồ sơ, trong đó một hồ sơ hoãn được duyệt và ba hồ sơ tính lượt, thì tổng lượt đã dùng là ba, không phải bốn. Cờ tính lượt phải có căn cứ và dấu vết phê duyệt, không phải ô cho phép nhân viên tùy ý bật/tắt.

### 4.1. Giữ lịch sử thay vì ghi đè

Khi điểm Nghe được sửa từ 53 thành 49:

- Bản r1 giữ nguyên nội dung và chuyển sang tình trạng đã bị thay thế.
- Bản r2 liên kết đến r1, có căn cứ phúc khảo, người duyệt và thời điểm công bố mới.
- Lần thi vẫn là cùng một hồ sơ; tổng lượt đã dùng không tăng.
- Minh chứng đạt dựa trên r1 không được tiếp tục dùng sau khi r2 có hiệu lực.
- Kết luận đã dùng r1 phải được truy ra để đánh giá tác động.

Cần tách thời điểm thi, thời điểm nhập, thời điểm duyệt, thời điểm công bố và thời điểm hiệu lực. Nhập điểm ngày 20 không có nghĩa kết quả đã chính thức từ ngày 20.

## 5. Vòng đời từ dự thi đến kết luận đáp ứng chuẩn

### 5.1. Ba vòng đời độc lập

**Đăng ký:** yêu cầu đăng ký → được giữ chỗ hoặc chờ → xác nhận dự thi; có thể hủy hoặc bị từ chối.

**Lần thi:** chờ diễn ra → đã dự/vắng/hoãn → xác định có tính lượt hay không; có thể bị hủy theo quyết định.

**Kết quả:** nháp → đã kiểm tra → đã duyệt → đã công bố; sau đó có thể được giữ nguyên, thay thế bằng bản sửa hoặc thu hồi.

Không tạo một trường “trạng thái” chung rồi dùng nó cho cả ba vòng đời. Một đăng ký đã xác nhận vẫn có thể dẫn đến vắng thi; một lần thi đã tính lượt vẫn có thể chưa có kết quả chính thức.

### 5.2. Luồng xử lý chính

1. **Chốt danh sách và xác nhận hiện diện.** Đối chiếu đăng ký, kỹ năng thực dự và tình huống vắng/hoãn; chốt số lượt theo đúng chính sách.
2. **Tiếp nhận điểm.** Gắn đúng sinh viên, lần thi, kỹ năng và thang điểm. Không nối dữ liệu chỉ bằng họ tên.
3. **Kiểm tra nghiệp vụ.** Phát hiện thiếu điểm của kỹ năng đã dự, điểm ngoài thang, điểm của người không thuộc danh sách hoặc kết quả trùng.
4. **Duyệt và công bố.** Chỉ người có thẩm quyền công bố bản đã kiểm tra. Ghi rõ phạm vi công bố nếu còn một phần đang bị giữ lại.
5. **Sinh/cập nhật minh chứng.** Từ những kết quả chính thức và chưa bị hủy, xác định kỹ năng đạt, ngày hết hiệu lực và khả năng dùng cho chuẩn của sinh viên.
6. **Đánh giá tại mốc xét.** Ghép minh chứng phù hợp và lưu bản kết luận có đủ nguồn.
7. **Xử lý thay đổi sau công bố.** Phúc khảo, sửa nhầm người hoặc hủy kết quả phải đi qua quyết định, bản sửa và phân tích tác động.
8. **Cấp quyền đăng ký thi lại.** Kiểm tra lại kỹ năng còn thiếu, lượt còn lại, đợt mở, lịch và các điều kiện đăng ký; không chỉ nhìn vào một nhãn “trượt”.

```mermaid
flowchart TD
    A["Xác định chương trình của khóa và chính sách"] --> B["Chốt hiện diện và căn cứ tính lượt"]
    B --> C["Nhập và kiểm tra điểm theo lần thi"]
    C --> D["Duyệt và công bố bản kết quả"]
    D --> E["Chọn minh chứng hợp lệ tại mốc xét"]
    E --> F{"Đủ minh chứng đạt cho bốn kỹ năng?"}
    F -->|Có| G["Lưu kết luận đạt và nguồn minh chứng"]
    F -->|Không| H["Phân biệt chưa đạt và đang chờ kết quả"]
    H --> I["Kiểm tra lượt, kỹ năng, lịch và chỗ thi lại"]
    D --> J["Quyết định phúc khảo hoặc hủy kết quả"]
    J --> K["Lưu bản sửa hoặc thu hồi và truy kết luận bị ảnh hưởng"]
    K --> E
```

Nhánh phúc khảo quay lại bước chọn minh chứng, không quay về bước tạo lần thi mới. Nhánh thi lại chỉ mở quá trình xét đăng ký; việc có chỗ thi được quyết định riêng theo điều kiện ca.

Nếu chỉ ba kỹ năng đã công bố còn kỹ năng thứ tư đang chờ, hồ sơ có thể hiển thị “Chờ đủ kết quả”. Không kết luận “Chưa đạt” chỉ vì chưa có điểm; “đã biết không đạt” khác “chưa có đủ dữ liệu để kết luận”.

## 6. Cách xác định kết quả và quyền thi lại

### 6.1. Chọn minh chứng cho từng kỹ năng

Với một sinh viên và mốc xét cụ thể, cần lần lượt xác định:

1. Chương trình và phiên bản yêu cầu chuẩn áp dụng.
2. Những kết quả thuộc đúng chuẩn hoặc đã có căn cứ tương đương.
3. Bản kết quả chính thức đang có hiệu lực, không phải bản cũ bị thay thế.
4. Minh chứng chưa hết hạn tại mốc xét, không bị thu hồi.
5. Điểm của mỗi kỹ năng đạt ngưỡng theo đúng thang/chính sách.
6. Quy tắc cho phép ghép giữa các lần thi và nguồn được phép sử dụng.

Theo tình huống K2025, chỉ khi cả bốn kỹ năng đều có minh chứng hợp lệ mới kết luận đạt. Nếu có nhiều minh chứng đạt cho một kỹ năng, dùng quy tắc chọn nguồn đã cấu hình và lưu nguồn thực tế đã chọn; không để thứ tự dữ liệu trả về quyết định kết quả.

Một bản điểm thấp hoặc không có điểm không được xóa một minh chứng đạt khác vẫn còn được phép sử dụng. Ngược lại, bản sửa chính thức của chính minh chứng nguồn có thể làm minh chứng đó mất giá trị.

### 6.2. Bảng quyết định trong chính sách giả định

| Dữ kiện | Kết luận nghiệp vụ | Quyền thi lại |
|---|---|---|
| Có đủ bốn minh chứng đạt hợp lệ | Đạt chuẩn tại mốc xét | Không có kỹ năng cần thi lại theo cơ chế thông thường |
| Thiếu minh chứng và còn lượt, không còn kết quả liên quan đang chờ | Chưa đạt | Được yêu cầu đăng ký các kỹ năng còn thiếu |
| Chưa công bố đủ kết quả, chưa chứng minh được có kỹ năng không đạt | Chờ đủ kết quả | Chưa chốt phạm vi thi lại từ kết quả chưa có |
| Thiếu minh chứng, đã dùng đủ ba lượt | Chưa đạt, hết lượt thông thường | Chặn đăng ký; chuyển hồ sơ xử lý theo thẩm quyền |
| Đăng ký đang trong danh sách chờ | Chưa có chỗ thi | Không tính lượt, không bảo đảm quyền dự thi |
| Vắng không được chấp thuận | Không có điểm; tính một lượt | Tùy số lượt còn lại, không tự ghi điểm 0 |
| Hoãn được duyệt hoặc hủy do lỗi tổ chức | Không dùng kết quả của lần bị hủy; không tính lượt đó | Xét lại quyền đăng ký theo quyết định |
| Điểm đang phúc khảo | Dùng bản chính thức hiện hành, kèm cờ đang phúc khảo | Không tự thay điểm hoặc tăng số lượt |
| Có quyết định công nhận nguồn ngoài | Đánh giá theo phạm vi công nhận | Không tạo một lần thi nội bộ giả để biểu diễn |

“Được yêu cầu đăng ký” chưa đồng nghĩa “đã đăng ký thành công”. Sinh viên còn phải đáp ứng hạn đăng ký, chỗ trống, lịch và các điều kiện được quy định cho ca thi.

### 6.3. Số lượt còn lại

Theo chính sách minh họa:

```text
Lượt đã dùng = số hồ sơ lần thi được xác nhận có tính lượt
Lượt còn lại = tối đa 3 lượt - lượt đã dùng
```

Đây là phép tính trong phạm vi chuẩn và chính sách đã xác định, không cộng tất cả kỳ thi của sinh viên. Các lần thi học phần, thi tuyển đầu vào và thi chứng chỉ ngoài không tự động đi vào bộ đếm này.

Khi có lần thi bị hủy sau đó, hệ thống tính lại quyền còn lại trên căn cứ quyết định. Không xóa lịch sử để làm số đếm giảm. Nếu thay đổi vượt giới hạn thông thường, hiển thị bất thường để xử lý thay vì âm thầm ép về 0.

## 7. Sản phẩm mẫu: đạt qua nhiều lần thi và thay đổi sau phúc khảo

Sinh viên **SV250137**, K2025, ngành QTKD, học CT-QTKD-2025.1, đã hoàn thành NN102. Áp dụng toàn bộ HM-CDR-2026.2 nêu trên. Các ca trong ví dụ không trùng lịch, đăng ký đều được xác nhận và sinh viên có mặt dự thi hợp lệ.

| Hồ sơ | Ngày thi | Ngày công bố | Nghe | Đọc | Viết | Nói | Lượt bị tính |
|---|---|---|---:|---:|---:|---:|---:|
| LT-01, bản r1 | 10/10/2026 | 15/10/2026 | 46 | 64 | 57 | 62 | 1 |
| LT-02, bản r1 | 20/11/2026 | 25/11/2026 | 53 | Không thi | Không thi | Không thi | 1 |
| LT-02, bản r2 sau phúc khảo | Vẫn 20/11/2026 | 01/12/2026 | 49 | Không thi | Không thi | Không thi | Không cộng thêm |
| LT-03, bản r1 | 20/01/2027 | 25/01/2027 | 56 | Không thi | Không thi | Không thi | 1 |

### 7.1. Sau lần thứ nhất

- Đọc, Viết và Nói đạt. Nghe 46 nên không đạt.
- Không tính trung bình 57,25 để kết luận đạt toàn bộ.
- Đã dùng một lượt, còn hai lượt.
- Nếu đăng ký tiếp trong cùng năm đánh giá, chỉ đăng ký thi lại Nghe.

### 7.2. Sau khi LT-02 r1 được công bố

Nghe 53 đạt, ba kỹ năng còn lại dùng LT-01 r1. Tại ngày 26/11/2026, có thể kết luận đạt dựa trên bốn minh chứng này. Tổng lượt đã dùng là hai; không phải năm vì lần đầu thi bốn kỹ năng.

Đơn phúc khảo Nghe LT-02 được nộp ngày 27/11/2026, nằm trong khoảng bảy ngày sau công bố. Trong lúc chờ xử lý, không tự sửa 53 thành một điểm dự kiến.

### 7.3. Sau khi bản sửa LT-02 r2 có hiệu lực

Ngày 01/12/2026, điểm Nghe chính thức trở thành 49 theo quyết định phúc khảo. LT-02 r1 không còn là minh chứng đạt hiện hành:

- Kết luận đạt lập ngày 26/11 vẫn tồn tại trong lịch sử, cùng nguồn r1 đã dùng.
- Kết luận hiện hành phải được đánh giá lại, không được tiếp tục lấy 53 từ bản bị thay thế.
- Tại mốc 02/12/2026, sinh viên thiếu Nghe nên chưa đạt.
- Tổng lượt vẫn là hai, còn một lượt.
- Nếu hồ sơ đang chờ xét tốt nghiệp đã sử dụng kết luận cũ, hệ thống đánh dấu cần xem xét lại và chuyển đúng đơn vị xử lý.

Không âm thầm xóa quyết định tốt nghiệp đã ban hành nếu có. Trường hợp quyết định phụ thuộc đã được ban hành phải đi qua thẩm quyền và quy trình xử lý riêng.

### 7.4. Sau lần thứ ba

Ngày 25/01/2027, Nghe 56 của LT-03 được công bố. Tại mốc xét 31/03/2027:

| Kỹ năng | Minh chứng được dùng | Điểm | Còn hiệu lực tại mốc xét? |
|---|---|---:|---|
| Nghe | LT-03 r1 | 56 | Có |
| Đọc | LT-01 r1 | 64 | Có |
| Viết | LT-01 r1 | 57 | Có |
| Nói | LT-01 r1 | 62 | Có |

Kết luận: **đạt chuẩn NN-NB-01 phiên bản 2 tại mốc 31/03/2027**; đã dùng ba lượt, còn 0 lượt thông thường. Kết luận này chỉ đáp ứng phần chuẩn đang xét, không chứng minh đã đủ tín chỉ, nghĩa vụ học phí hay mọi điều kiện tốt nghiệp khác.

Nếu chuyển mốc xét sang sau 31/08/2027, không tái sử dụng kết luận tháng 3 một cách máy móc. Phải kiểm tra hiệu lực minh chứng và chính sách năm tiếp theo hoặc quyết định chuyển tiếp. Việc minh chứng hết hạn không tự đặt lại bộ đếm ba lượt.

### 7.5. Đầu ra hoàn chỉnh để bàn giao nghiệp vụ

Hồ sơ tổng hợp sau khi công bố LT-03 phải có đủ các trường sau. Các mã kết luận KL-01, KL-02, KL-03 dưới đây là định danh minh họa riêng của SV250137, không phải quy tắc đặt mã chung.

| Thành phần | Giá trị đầu ra |
|---|---|
| Chủ thể và phạm vi | Hải Minh; SV250137; K2025; CT-QTKD-2025.1; NN-NB-01 phiên bản 2 |
| Căn cứ đánh giá | HM-CDR-2026.2; mốc xét 31/03/2027 theo ngày địa phương |
| Kết luận hiện hành KL-03 | Đạt; Nghe = LT-03 r1/56, Đọc = LT-01 r1/64, Viết = LT-01 r1/57, Nói = LT-01 r1/62 |
| Hiệu lực minh chứng | Bốn nguồn đều chính thức, chưa bị hủy và còn được dùng đến hết 31/08/2027 |
| Bộ đếm lượt | LT-01 = 1; LT-02 = 1; LT-03 = 1; tổng = 3; còn = 0; r2 không tạo lượt |
| Quyền đăng ký thông thường | Không có kỹ năng cần thi lại tại mốc xét; không tự mở lượt thứ tư |
| Lịch sử kết luận | KL-01 tại 26/11/2026: đạt bằng Nghe LT-02 r1; KL-02 tại 02/12/2026: chưa đạt sau r2; giữ cả hai cùng căn cứ đã dùng |
| Tác động phụ thuộc | KL-01 bị đánh dấu cần xem xét lại khi r2 có hiệu lực; hồ sơ chờ xét tốt nghiệp dùng KL-01 được chuyển đơn vị phụ trách, không tự hủy quyết định đã ban hành |
| Giới hạn sử dụng | KL-03 chỉ xác nhận phần chuẩn NN-NB-01 tại mốc xét, không xác nhận đủ tín chỉ hoặc hoàn tất học phí |

Ba lựa chọn thiết kế cần giữ khi triển khai:

1. **Lưu bản kết quả và nguồn đến từng kỹ năng:** nhờ đó giải thích được việc ghép Nghe của LT-03 với ba kỹ năng LT-01, thay vì chỉ lưu một cờ đạt không kiểm chứng được.
2. **Tách lượt khỏi bản sửa:** LT-02 r2 thay điểm cùng bài làm nên thay đổi minh chứng nhưng không tiêu thêm lượt; đếm bản kết quả sẽ cho sai quyền thi lại.
3. **Lưu kết luận theo mốc và quan hệ phụ thuộc:** phúc khảo giảm điểm phải tạo đánh giá hiện hành mới, đồng thời vẫn giải thích được KL-01 đã dựa trên thông tin chính thức nào khi lập.

Các tiêu chí chấp nhận đầu-cuối của sản phẩm:

| Có sẵn (Given) | Khi (When) | Phải nhận được (Then) |
|---|---|---|
| LT-01 chính thức, chỉ Nghe dưới 50; còn hai lượt | Sinh viên yêu cầu thi lại trong năm đánh giá | Chỉ mở phạm vi Nghe; còn phải kiểm tra lịch, chỗ và điều kiện ca trước khi xác nhận |
| LT-02 r1 là bản chính thức; đơn phúc khảo mới tiếp nhận | Đánh giá ở mốc trước khi r2 có hiệu lực | Vẫn dùng r1, kèm tình trạng đang phúc khảo; không thay điểm bằng dự đoán |
| LT-02 r2 chính thức là 49 và thay r1 | Đánh giá tại 02/12/2026 | Chưa đạt Nghe, tổng hai lượt; truy ra KL-01 và hồ sơ phụ thuộc |
| LT-03 r1 chính thức 56 và ba kỹ năng LT-01 còn hiệu lực | Lập KL-03 tại 31/03/2027 | Xuất đúng bốn nguồn trong bảng hồ sơ; tổng ba lượt, còn 0 |
| Không có chính sách năm sau hoặc quyết định chuyển tiếp được cung cấp | Yêu cầu tái dùng KL-03 sau 31/08/2027 | Không tự kéo dài hiệu lực; yêu cầu căn cứ mới để đánh giá, không tự đặt lại bộ đếm |

Nhánh ngoại lệ trọng yếu là **phúc khảo từ đạt thành không đạt**. Đầu ra phải đổi đúng phần minh chứng hiện hành và cảnh báo hồ sơ phụ thuộc; thao tác sửa điểm không được làm mất lần thi, tăng lượt hoặc âm thầm đảo quyết định tốt nghiệp.

## 8. Đăng ký thi lại: điều kiện, lịch và tranh suất

### 8.1. Kiểm tra theo đúng chương trình của khóa

Trước khi nhận đăng ký, cần xác định đúng chuỗi:

**Sinh viên → chương trình đang áp dụng → yêu cầu chuẩn → chính sách thi → kỹ năng được thi lại.**

Ví dụ, hệ thống không được lấy NN102 làm điều kiện bắt buộc cho sinh viên K2024 khi chương trình của họ quy định NN101. Cũng không được cho K2024 bảo lưu ba kỹ năng theo cơ chế K2025 nếu chưa có quyết định chuyển tiếp.

Điều kiện đã đạt nhờ công nhận học phần tương đương phải được giải thích bằng quyết định công nhận tương ứng, không sửa lịch sử thành “đã học NN102” khi thực tế sinh viên không học học phần đó.

### 8.2. Trùng lịch không chỉ là trùng tên kỳ thi

Kiểm tra khoảng thời gian của ca thi với:

- Ca thi khác đã xác nhận của cùng sinh viên.
- Lịch học bắt buộc của lớp học phần mà sinh viên đang có lần đăng ký hiệu lực.
- Các khoảng thời gian bị chặn khác được chính sách của cơ sở đào tạo quy định.

Phải xác định có tính thời gian di chuyển/chuyển ca hay không theo cấu hình của trường. Không lấy “cùng kỳ học” làm kết luận trùng lịch, cũng không bỏ qua lịch lớp học phần vì đây là một kỳ thi chuẩn đầu ra.

Đổi lịch ca thi sau khi đã xác nhận phải kích hoạt kiểm tra xung đột lại và quy trình xử lý người bị ảnh hưởng.

### 8.3. Suất cuối và danh sách chờ

Giả định một ca Nghe có 30 chỗ, đã xác nhận 29. Hai sinh viên cùng đăng ký:

- Chỉ một yêu cầu được xác nhận suất cuối.
- Yêu cầu còn lại được từ chối vì hết chỗ hoặc vào danh sách chờ, theo chính sách ca.
- Gửi lại cùng yêu cầu do mất mạng không tạo thêm chỗ, thêm đăng ký hay thêm lần thi.
- Người trong danh sách chờ chưa bị tính lượt thi.
- Khi được gọi từ danh sách chờ, phải kiểm tra lại lượt còn lại, kỹ năng còn thiếu và trùng lịch trước khi xác nhận.

Không hiển thị thành công cho cả hai rồi giải quyết sau. Dữ kiện “còn một lượt được thi” không phải quyền chiếm chỗ vượt sức chứa.

### 8.4. Tránh vượt lượt do nhiều đăng ký đang mở

Một sinh viên còn một lượt có thể thử đăng ký hai ca khác ngày. Nếu chỉ kiểm tra số lần đã thi, cả hai ca có thể được xác nhận rồi cùng làm vượt giới hạn.

Trong tình huống minh họa, Hải Minh quy định mỗi sinh viên chỉ có **một đăng ký thi lại được xác nhận đang chờ diễn ra** cho cùng chuẩn. Danh sách chờ không giữ thêm quyền thi. Quy tắc này cần được kiểm tra đồng thời với giữ chỗ; không dùng số lượt đã dùng để thay thế quản lý các đăng ký đang mở.

Nếu cơ sở đào tạo thực tế cho phép nhiều đăng ký song song, phải đặc tả cơ chế giữ quyền lượt và giải phóng quyền đó, thay vì tự áp dụng giới hạn một đăng ký của ví dụ.

## 9. Phúc khảo, sai sót và công nhận kết quả

### 9.1. Phúc khảo không phải một lần thi lại

Phúc khảo đánh giá lại bài làm cũ; thi lại tạo bài làm mới. Vì vậy:

- Đơn phúc khảo luôn gắn kết quả/lần thi gốc và kỹ năng được yêu cầu.
- Thời hạn tính từ sự kiện công bố mà chính sách chỉ định.
- Không thu thêm một lượt thi chỉ vì có hội đồng chấm lại.
- Quyết định chính thức mới tạo thay đổi có hiệu lực.
- Nếu sinh viên đã đăng ký thi lại nhưng sau phúc khảo đã đủ chuẩn, cần xử lý đăng ký và phí theo quy định hủy/hoàn liên quan; không tự thu, hoàn hoặc trừ học phí.

Không suy ra quy tắc “phúc khảo chỉ tăng điểm” hoặc “đang phúc khảo thì mọi quy trình phải dừng”. Đây là các điều cần xác nhận riêng với cơ sở đào tạo.

### 9.2. Sửa nhầm dữ liệu khác với phúc khảo

Nhập 65 thành 56, ghép nhầm sinh viên và đánh giá lại bài làm là những lý do khác nhau. Hồ sơ cần phân biệt loại thay đổi, chứng cứ và người duyệt.

Trường hợp kết quả bị hủy do lỗi tổ chức trong chính sách minh họa không tính lượt. Không áp dụng quy tắc đó cho mọi lý do hủy, chẳng hạn một quyết định xử lý vi phạm có thể có quy tắc khác. Nếu chưa có căn cứ chính sách, phải giữ hồ sơ chờ xử lý, không tự hoàn lượt.

### 9.3. Công nhận ngoài và công nhận tín chỉ

Ba việc cần tách:

1. Công nhận chứng chỉ ngoài để thay thế một yêu cầu chuẩn đầu ra.
2. Công nhận kết quả thi nội bộ giữa các chương trình/phiên bản chuẩn.
3. Công nhận tín chỉ của học phần trong chương trình.

Một quyết định có thể chỉ bao phủ một việc. Hoàn thành hoặc được công nhận tín chỉ NN102 không tự chứng minh đạt chuẩn NN-NB-01. Được miễn yêu cầu chuẩn nhờ chứng chỉ ngoài cũng không tự sinh tín chỉ cho NN102.

Nếu được phép dùng nguồn ngoài, lưu nguồn, kết quả thẩm tra, phạm vi tương đương, thời hạn và quyết định công nhận. Không chuyển điểm chứng chỉ thành điểm 0–100 hoặc tạo LT-04 giả để làm cho dữ liệu “giống” kỳ thi nội bộ.

## 10. Thông tin cần thể hiện cho từng nhóm sử dụng

### Sinh viên

- Các kỹ năng đã đạt, chưa đạt hoặc đang chờ kết quả.
- Điểm và bản kết quả chính thức, trạng thái phúc khảo.
- Lượt đã dùng/còn lại, giải thích vì sao vắng thi vẫn bị tính lượt nếu có.
- Kỹ năng được đăng ký tiếp, hạn và hiệu lực bảo lưu.
- Nguồn quy định, phiên bản áp dụng và kênh yêu cầu xem lại.

### Đơn vị khảo thí

Danh sách điểm thiếu/trùng/bất thường, tình trạng duyệt, lịch sử bản sửa, hiện diện, căn cứ tính lượt và các đăng ký cần xử lý lại. Người nhập điểm và người công bố cần được phân quyền theo quy trình của trường.

### Đơn vị quản lý đào tạo và xét tốt nghiệp

Kết luận tại đúng mốc xét, chương trình và chính sách đã dùng, nguồn minh chứng, cảnh báo thay đổi sau kết luận và trạng thái hồ sơ phụ thuộc. Một nhãn “Đạt” không có mốc xét hoặc nguồn minh chứng là chưa đủ.

Điểm và hồ sơ phúc khảo là dữ liệu cá nhân. Chỉ cho người có nhiệm vụ xem đúng phạm vi; không công bố toàn bộ điểm qua một đường dẫn công khai chỉ để tiện tra cứu. Lịch sử truy cập, xuất và thay đổi cần theo quy định bảo vệ dữ liệu của cơ sở đào tạo.

## 11. Những tình huống cần kiểm chứng khi nghiệm thu nghiệp vụ

| Tình huống | Kết quả mong đợi theo tình huống Hải Minh |
|---|---|
| Điểm các kỹ năng 80, 80, 80, 49 | Chưa đạt; không bù điểm bằng trung bình |
| Lần đầu thiếu Nghe; lần sau chỉ thi Nghe đạt | Có thể ghép với ba kỹ năng còn hiệu lực theo HM-CDR-2026.2 |
| Điểm thi lại mới ở trạng thái nháp | Không dùng để kết luận đạt |
| LT-02 r1 đạt nhưng r2 chính thức dưới ngưỡng | Không dùng r1 sau thời điểm r2 có hiệu lực; truy vết kết luận bị ảnh hưởng |
| Vắng không được chấp thuận ở lượt thứ ba | Đã hết lượt thông thường, không có điểm của lần vắng |
| Có đơn hoãn nhưng chưa được duyệt | Chưa tự coi là hoãn hợp lệ hoặc tự hoàn lượt |
| Hủy kết quả do lỗi tổ chức có quyết định | Giữ lịch sử, loại lượt theo quy định, đánh giá lại quyền thi |
| Người K2024 chỉ đăng ký thi lại Nghe theo quy tắc của K2025 | Từ chối hoặc yêu cầu đúng phạm vi theo chính sách của K2024 |
| Minh chứng đúng điểm nhưng hết hạn tại mốc xét | Không dùng minh chứng đó; không tự đặt lại lượt thi |
| Hai yêu cầu tranh một suất cuối | Chỉ một đăng ký được xác nhận |
| Gửi lại tệp điểm hoặc yêu cầu đăng ký đã xử lý | Không tạo kết quả, bản sửa hoặc đăng ký trùng |
| Có quyết định công nhận tín chỉ NN102 | Đủ điều kiện tiên quyết nếu phạm vi quyết định cho phép; chưa tự đạt chuẩn |
| Kết luận chuẩn đạt nhưng thiếu điều kiện khác để tốt nghiệp | Không tự duyệt tốt nghiệp |
| Thay lịch ca thi gây trùng lớp học phần | Phát hiện lại xung đột và đưa vào xử lý |

Với mọi trường hợp, cần kiểm được cả đầu ra hiện hành và lịch sử giải thích. Hệ thống hiển thị đúng hôm nay nhưng không giải thích được kết luận đã gửi hôm qua vẫn là thiếu yêu cầu nghiệp vụ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Lấy điểm lần thi gần nhất làm toàn bộ kết luận | Không lưu nguồn từng kỹ năng; thi lại chỉ Nghe khiến ba kỹ năng đạt trước đó bị coi là thiếu | Chọn minh chứng theo từng kỹ năng và quy tắc ghép; LT-03 chỉ cung cấp Nghe, ba kỹ năng còn lại dùng LT-01 |
| Cộng một lượt cho mỗi kỹ năng hoặc mỗi bản phúc khảo | Nhầm đơn vị đếm; sinh viên bị hết lượt giả | Đếm hồ sơ lần thi có căn cứ tính lượt; LT-01 bốn kỹ năng = một lượt, LT-02 r2 = không thêm lượt |
| Điền 0 cho người vắng hoặc hoãn | Trộn sự kiện hiện diện với điểm; sai thống kê và quyền thi lại | Lưu điểm không có, trạng thái vắng/hoãn và quyết định riêng; chỉ vắng không được chấp thuận mới tính lượt theo HM-CDR-2026.2 |
| Dùng 53 của r1 dù r2 chính thức đã là 49 | Ghi đè hoặc không quản lý quan hệ thay thế; kết luận hiện hành đạt sai | Giữ r1 trong lịch sử, dùng r2 sau thời điểm hiệu lực và truy các kết luận từng dùng r1 |
| Cho K2024 chỉ thi lại Nghe vì thi chung ca K2025 | Chọn chính sách theo ca hoặc ngày hiện tại; sai phạm vi được bảo lưu | Xác định CT-QTKD-2024.2 và HM-CDR-2025.1 trước; áp dụng thi lại trọn bộ nếu không có quyết định chuyển tiếp |
| Xác nhận cả hai người tranh suất thứ 30 hoặc gọi chờ không kiểm tra lại | Kiểm tra chỗ và điều kiện tách rời; vượt sức chứa hoặc nhận người đang trùng lịch | Xác nhận tối đa một người vào chỗ còn lại, người kia chờ/từ chối; khi gọi chờ phải xét lại lượt, kỹ năng và lịch |
| Từ quyết định công nhận tín chỉ NN102 suy ra đạt chuẩn | Bỏ qua phạm vi quyết định; xét tốt nghiệp dựa trên minh chứng không tồn tại | Chỉ đánh dấu điều kiện tiên quyết được đáp ứng nếu quyết định cho phép; chuẩn NN-NB-01 vẫn cần kết quả hoặc quyết định công nhận đúng phạm vi |

## Bài thực hành

Các bài độc lập, không cộng hồ sơ hoặc lượt giữa các bài. Dùng bộ quy tắc Hải Minh ở mục 3; dữ kiện bổ sung riêng của từng bài chỉ có hiệu lực trong bài đó.

### Bài 1. Phân loại hồ sơ, lượt và kết quả đang chờ

Một sinh viên khác cũng thuộc K2025, CT-QTKD-2025.1 và HM-CDR-2026.2. Xét tại ngày 10/03/2027:

- Lần thi A đã công bố: Nghe 55, Đọc 61, Viết 48, Nói 59.
- Hồ sơ B được hoãn bằng quyết định hợp lệ trước khi thi; không có điểm.
- Lần thi C thi lại Viết, điểm 52 đã được nhập nhưng chưa duyệt/công bố.
- Cả A và C đều đã xác nhận có mặt hợp lệ; không có kết quả bị hủy.
- Các minh chứng nếu đạt đều thuộc năm đánh giá hiện tại và chưa hết hạn.
- Chưa có đăng ký thi lại khác đang mở.

Hãy xác định: số hồ sơ lần thi, số lượt đã dùng, tình trạng đáp ứng chuẩn hiện tại, điều gì sẽ thay đổi nếu C được công bố 52, và có được tạo một kết quả “0 điểm” cho B hay không.

Yêu cầu đầu ra: bảng gồm số hồ sơ, lượt đã dùng/còn lại, tình trạng tại 10/03/2027, nguồn từng kỹ năng và cách biểu diễn B; thêm một dòng nêu thay đổi sau khi C được công bố hợp lệ.

### Bài 2. Phúc khảo làm mất minh chứng đạt

SV250201 thuộc K2025, CT-QTKD-2025.1. Lần D có mặt hợp lệ, công bố 05/02/2027: Nghe 60, Đọc 58, Viết 51, Nói 62; đây là lượt đã dùng duy nhất. Sinh viên nộp phúc khảo Viết ngày 12/02/2027. Bản r2 công bố và có hiệu lực 15/02/2027, Viết 47, các kỹ năng khác không đổi. Kết luận KD đã lập ngày 06/02, được hồ sơ chờ xét tốt nghiệp GD dùng làm nguồn; chưa có quyết định tốt nghiệp. Không có minh chứng khác, mọi minh chứng đạt đều còn hiệu lực.

Yêu cầu đầu ra: xác định đơn đúng hạn hay không; lập bảng trước/sau r2 gồm điểm Viết được dùng, tình trạng chuẩn và lượt còn lại; liệt kê xử lý với r1, KD và GD. Không tự giả định phúc khảo luôn tăng điểm.

### Bài 3. Suất cuối, gửi lại yêu cầu và gọi danh sách chờ

Ca Nghe N1 ngày 10/04/2027, 09:00–10:00, sức chứa 30, đã xác nhận 29. SV-A và SV-B đều thuộc K2025, còn đúng một lượt, chỉ thiếu Nghe, không có đăng ký thi lại đang mở và đủ các điều kiện khác. Hai yêu cầu đến đồng thời; giả sử SV-A được xác nhận trước theo cơ chế phân xử đã được Hải Minh phê duyệt, SV-B vào chờ. SV-A gửi lại chính yêu cầu đó do mất mạng. Ngày 08/04, SV-A hủy trong hạn nên giải phóng chỗ; chưa ai dự thi. Trước khi được gọi, SV-B có lần đăng ký lớp học phần đang hiệu lực, lịch bắt buộc ngày 10/04 từ 09:30–11:00. Chính sách ca cấm trùng lịch này, không yêu cầu đệm di chuyển, và người chờ không được giữ chỗ nếu chưa đạt điều kiện.

Yêu cầu đầu ra: bảng số chỗ xác nhận, trạng thái A/B và lượt đã dùng thêm ở từng sự kiện; nêu quyết định khi gọi B và kết quả của yêu cầu gửi lại. Không suy diễn rằng vào chờ đã tiêu một lượt.

### Bài 4. Thiết kế bảng xét theo khóa và phạm vi công nhận

Xét ba hồ sơ độc lập ngày 15/03/2027, cùng có lịch thi tương lai không xung đột, còn chỗ, còn hạn và không có đăng ký đang mở:

| Sinh viên | Chương trình / chính sách | Dữ kiện |
|---|---|---|
| SV-X | K2024; CT-QTKD-2024.2; HM-CDR-2025.1 | Hoàn thành NN101; đã dùng một lượt; Nghe 45, ba kỹ năng khác 60; không có quyết định chuyển tiếp |
| SV-Y | K2025; CT-QTKD-2025.1; HM-CDR-2026.2 | Quyết định QD-Y công nhận tín chỉ học phần tương đương NN102, xác nhận đáp ứng điều kiện tiên quyết để thi lần đầu; không công nhận chuẩn NN-NB-01; chưa thi nội bộ |
| SV-Z | K2025; CT-QTKD-2025.1; HM-CDR-2026.2 | Quyết định QD-Z thẩm tra chứng chỉ ngoài và công nhận thay thế toàn bộ NN-NB-01 phiên bản 2 đến hết 31/08/2027; không công nhận tín chỉ NN102; chưa thi nội bộ |

Yêu cầu đầu ra: bảng riêng cho từng sinh viên gồm căn cứ chương trình/chính sách, mức đáp ứng chuẩn, phạm vi thi cần mở xét đăng ký, kết quả công nhận tín chỉ và nguồn giải thích. Đánh dấu thông tin chưa đủ thay vì tự điền số lượt tối đa của K2024. Viết thêm hai tiêu chí Given–When–Then ngăn việc tạo lần thi nội bộ giả và việc áp dụng nhầm chính sách giữa khóa.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

**Bài 1.**

- Có ba hồ sơ A, B, C nhưng chỉ dùng hai lượt: A và C. B không tính lượt.
- Chưa có minh chứng đạt chính thức cho Viết. Đã biết A có Viết dưới ngưỡng, còn C đang chờ, nên trình bày rõ “chưa đủ minh chứng đạt, đang chờ công bố Viết”; không dùng 52 nháp để kết luận đạt.
- Còn một lượt thông thường. Việc có thể đăng ký tiếp còn phụ thuộc quy tắc xử lý kết quả đang chờ và điều kiện ca thi; không coi còn lượt là đã có chỗ.
- Nếu C được công bố 52, có thể ghép Viết từ C với Nghe, Đọc, Nói từ A để kết luận đạt tại mốc xét phù hợp. Tổng lượt vẫn là hai.
- Không tạo 0 điểm cho B. Giữ tình trạng hoãn được duyệt và quyết định làm căn cứ.

| Nội dung đầu ra tại 10/03/2027 | Kết quả |
|---|---|
| Số hồ sơ / lượt đã dùng / còn lại | 3 / 2 / 1 |
| Nguồn kỹ năng đã đạt | Nghe 55, Đọc 61, Nói 59 từ A |
| Viết | A/48 chưa đạt; C/52 chưa công bố nên chưa là minh chứng đạt |
| Biểu diễn B | Hoãn được duyệt, có quyết định, không có điểm và không tính lượt |
| Sau công bố hợp lệ C/52 | Viết dùng C, ba kỹ năng khác dùng A; có thể kết luận đạt tại mốc xét phù hợp; vẫn hai lượt |

**Bài 2.** Đơn đúng hạn: bảy ngày lịch sau 05/02 là từ 06/02 đến hết 12/02 theo quy tắc minh họa. Không dùng một hạn được tính từ ngày thi thay cho ngày công bố.

| Mốc đánh giá | Điểm Viết chính thức được dùng | Tình trạng chuẩn | Lượt đã dùng / còn lại |
|---|---:|---|---|
| 06/02, trước r2 | D r1/51 | Đạt cả bốn kỹ năng | 1 / 2 |
| 16/02, sau r2 | D r2/47 | Chưa đạt Viết; ba kỹ năng khác vẫn đạt | 1 / 2 |

r1 giữ lịch sử nhưng không còn làm minh chứng hiện hành sau 15/02. KD vẫn giải thích kết luận tại 06/02, được liên kết với đánh giá mới và đánh dấu thay đổi nguồn. GD đang chờ nên phải được rà soát trước khi xử lý tiếp. Không tăng lượt, không xóa KD, không tự kết luận đã mất mọi điều kiện tốt nghiệp chỉ từ một kỹ năng.

**Bài 3.**

| Sự kiện | Số xác nhận của ca | SV-A | SV-B | Lượt bị tính thêm |
|---|---:|---|---|---:|
| Trước hai yêu cầu | 29 | Chưa đăng ký N1 | Chưa đăng ký N1 | 0 |
| Sau phân xử | 30 | Xác nhận | Danh sách chờ | 0 |
| A gửi lại cùng yêu cầu | 30 | Vẫn một đăng ký xác nhận | Vẫn chờ | 0 |
| A hủy trong hạn | 29 | Hủy, chỗ được giải phóng | Chờ xét gọi | 0 |
| Xét gọi B | 29 | Vẫn hủy | Không xác nhận do trùng 09:30–10:00 | 0 |

Trạng thái chi tiết của mục chờ B phải theo quy trình ca, nhưng không được báo đăng ký thành công hoặc giữ chỗ trái điều kiện đã cho. Chưa diễn ra dự thi và A hủy hợp lệ nên không ai dùng thêm lượt. Yêu cầu gửi lại trả lại cùng kết quả đăng ký, không tạo chỗ hoặc lần thi thứ hai.

**Bài 4.**

| Hồ sơ | Kết quả chuẩn và xét đăng ký | Công nhận tín chỉ / nguồn giải thích |
|---|---|---|
| SV-X | Chưa đạt Nghe; theo HM-CDR-2025.1 phải xét thi lại trọn bộ, không chỉ Nghe. Chưa xác nhận được quyền còn lượt vì đề không cung cấp trần lượt của chính sách K2024 | Đã hoàn thành NN101; không có dữ kiện về công nhận tín chỉ khác. Cần bổ sung quy định lượt K2024 trước khi xác nhận đăng ký |
| SV-Y | Chưa có minh chứng đạt chuẩn; được mở xét đăng ký lần đầu đủ bốn kỹ năng sau kiểm tra các điều kiện ca, không tự ghi đã thi | NN102 tương đương được công nhận và đáp ứng tiên quyết đúng phạm vi QD-Y; không mở rộng thành công nhận chuẩn |
| SV-Z | Đáp ứng yêu cầu chuẩn tại 15/03 theo QD-Z; không cần tạo đăng ký thi nội bộ để hợp thức hóa nguồn ngoài | QD-Z không sinh tín chỉ NN102; hoàn thành chuẩn không giải quyết thay các học phần trong chương trình |

Hai tiêu chí mẫu:

1. **Given** QD-Z còn hiệu lực và chỉ công nhận chuẩn, **When** đánh giá NN-NB-01 tại 15/03, **Then** ghi nguồn QD-Z và phạm vi công nhận, không tạo lần thi/điểm nội bộ hay tín chỉ NN102. Nguồn ngoài phải giữ bản chất quyết định công nhận.
2. **Given** SV-X không có quyết định chuyển tiếp, **When** yêu cầu thi lại riêng Nghe theo quy tắc K2025, **Then** trả phạm vi trọn bộ theo HM-CDR-2025.1 và yêu cầu căn cứ trần lượt còn thiếu trước khi xác nhận. Việc cùng lịch với K2025 không đổi chính sách của X.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số hồ sơ lần thi có thể lớn hơn số lượt bị tính?
2. Bản sửa điểm sau phúc khảo khác một lần thi lại ở điểm nào về nguồn bài làm và bộ đếm lượt?
3. Một bản kết quả chính thức còn hiệu lực có luôn đủ để kết luận đạt toàn bộ chuẩn không?
4. Tại sao phải lưu mốc xét và nguồn từng kỹ năng, dù màn hình đã hiển thị một nhãn “Đạt”?
5. Khi đổi lịch ca thi sau xác nhận, vì sao phải kiểm tra lại lớp học phần đang đăng ký?
6. Khi toàn bộ minh chứng hết hạn, có thể tự đặt số lượt đã dùng về 0 không? Công nhận chứng chỉ ngoài có tự tăng tín chỉ không?

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Hồ sơ ghi nhận cả hoãn được duyệt hoặc hủy theo quyết định; các sự kiện đó có thể không tính lượt theo chính sách áp dụng. Vì vậy phải cộng hồ sơ có căn cứ tính lượt, không đếm mọi mã lần thi.
2. Phúc khảo đánh giá lại bài làm cũ, tạo bản kết quả của cùng lần thi và không cộng lượt. Thi lại có bài làm/lần thi mới; việc tính lượt dựa trên hiện diện và các trường hợp chính sách quy định.
3. Không. Cần đủ thành phần của chuẩn, đúng ngưỡng, đúng chương trình/phiên bản và được ghép tại mốc xét. Một bản chỉ có Nghe đạt không thay ba kỹ năng còn thiếu.
4. Điểm có thể bị thay thế và minh chứng có thể hết hạn. Mốc xét cùng nguồn giúp giải thích kết luận quá khứ và phát hiện các hồ sơ cần xem lại khi dữ kiện thay đổi.
5. Đăng ký thi và đăng ký lớp học phần là hai hồ sơ riêng nhưng cùng chiếm thời gian của một sinh viên. Lịch mới có thể tạo xung đột chưa tồn tại lúc giữ chỗ; chỉ kiểm tra tên kỳ học sẽ bỏ sót.
6. Không tự đặt lại lượt: hết hạn minh chứng và tiêu thụ quyền thi là hai quy tắc riêng, chỉ chính sách hoặc quyết định có thẩm quyền mới thay đổi được. Công nhận chứng chỉ cũng chỉ có hiệu lực trong phạm vi quyết định, không tự sinh tín chỉ học phần.

</details>

## 13. Các câu hỏi phải chốt với cơ sở đào tạo

Trước khi triển khai, cần có câu trả lời có chủ sở hữu cho các nhóm quy định sau:

- Chuẩn áp dụng cho từng khóa/chương trình là phiên bản nào? Chuyển chương trình xử lý thế nào?
- Đạt từng kỹ năng hay đạt theo tổng? Có mức điểm liệt, làm tròn hoặc quy đổi không?
- Thi lại toàn bộ hay từng phần? Bảo lưu đến khi nào, được ghép giữa nguồn/phiên bản nào?
- Những sự kiện nào tính lượt, hoàn lượt hoặc yêu cầu quyết định ngoại lệ? Hết hạn minh chứng có làm đặt lại lượt không?
- Xử lý đăng ký đang mở, danh sách chờ và tranh suất cuối thế nào?
- Phúc khảo có thể giảm điểm không? Khi nào điểm sửa có hiệu lực, tác động đến hồ sơ đã sử dụng ra sao?
- Mốc kiểm tra chuẩn trong quy trình tốt nghiệp là mốc nào? Ai xử lý kết luận thay đổi sau mốc đó?
- Những quyết định công nhận nào chỉ thay thế chuẩn, những quyết định nào đồng thời công nhận tín chỉ?

**Điểm cốt lõi:** kết quả thi lại là một nguồn minh chứng mới trong một hệ thống quy tắc có phiên bản, không phải thao tác ghi đè điểm cũ. Muốn kết luận đúng phải giữ riêng lần đăng ký, lần thi, bản kết quả, quyền bảo lưu và kết luận tại mốc xét.

## Checklist nghiệm thu

- [ ] Mỗi hồ sơ xác định được cơ sở đào tạo, khóa, chương trình áp dụng, mã/phiên bản chuẩn và phiên bản chính sách; có ca K2024/K2025 để phát hiện áp dụng nhầm.
- [ ] Lần đăng ký, hồ sơ lần thi và bản sửa có định danh riêng; gửi lại cùng yêu cầu không tạo bản ghi hoặc chiếm chỗ trùng.
- [ ] Bộ đếm lượt kiểm đúng cả thi nhiều kỹ năng, vắng không được chấp thuận, hoãn được duyệt và hủy theo từng căn cứ; phúc khảo không tăng lượt.
- [ ] Chỉ bản kết quả chính thức còn hiệu lực được chọn; thử điểm nháp đạt và bản r1 đã bị thay thế để bảo đảm không dùng sai nguồn.
- [ ] Kết luận lưu mốc xét cùng nguồn từng kỹ năng; thử kỹ năng dưới ngưỡng dù trung bình cao và minh chứng hết hạn để bảo đảm không kết luận đạt sai.
- [ ] Thi lại chỉ mở đúng phạm vi theo khóa và kiểm tra điều kiện tiên quyết bằng học phần thực học hoặc quyết định công nhận phù hợp, không gán tín chỉ giả.
- [ ] Hai yêu cầu tranh suất cuối chỉ cho tối đa một xác nhận; danh sách chờ không tính lượt và được kiểm tra lại điều kiện trước khi gọi.
- [ ] Kiểm tra xung đột với cả ca thi và lịch lớp học phần có đăng ký hiệu lực, kể cả sau đổi lịch; không dùng cùng kỳ học thay cho so khoảng thời gian.
- [ ] Phúc khảo giảm điểm tạo bản sửa có căn cứ, giữ lịch sử và truy được hồ sơ chờ xét tốt nghiệp bị ảnh hưởng; không tự đảo quyết định đã ban hành.
- [ ] Phân biệt công nhận chuẩn với công nhận tín chỉ; quyết định ngoài phạm vi không sinh lần thi nội bộ, điểm quy đổi hoặc kết luận vượt thẩm quyền.
- [ ] Sinh viên chỉ xem dữ liệu được phép; quyền nhập, duyệt, công bố và tra cứu hồ sơ có phân công, lưu dấu vết theo quy định của cơ sở đào tạo.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khung chuyên môn và tìm văn bản gốc; không chứng minh các con số 50 điểm, ba lượt hoặc bảy ngày trong tình huống Hải Minh. Khi áp dụng thật phải tra phiên bản còn hiệu lực và quy chế cụ thể của cơ sở đào tạo.

1. **Bộ Giáo dục và Đào tạo, Thông tư 17/2021/TT-BGDĐT về chuẩn chương trình đào tạo** ([cổng Bộ GDĐT](https://moet.gov.vn/)). Tra phần chuẩn đầu ra và yêu cầu đối với chương trình để xác định yêu cầu mà kết quả đánh giá cần chứng minh; không suy ra một ngưỡng thi nội bộ dùng chung từ văn bản này.
2. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học** ([Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/)). Tra các nội dung đánh giá kết quả học tập, công nhận kết quả/chuyển đổi tín chỉ, xét và công nhận tốt nghiệp; đối chiếu quy chế của cơ sở đào tạo khi nối kết luận chuẩn với hồ sơ học vụ.
3. **Council of Europe, Common European Framework of Reference for Languages: Learning, Teaching, Assessment, Companion Volume (2020)** ([Council of Europe](https://www.coe.int/)). Tra mô tả năng lực và các hoạt động ngôn ngữ khi xây dựng cách diễn giải kết quả chuẩn ngoại ngữ; không tự quy đổi thang 0–100 của ví dụ sang bậc CEFR nếu chưa có căn cứ được chấp thuận.
4. **European Commission, ECTS Users' Guide (2015)** ([European Education Area](https://education.ec.europa.eu/)). Tra quan hệ giữa chuẩn đầu ra, đánh giá, công nhận kết quả học tập và tín chỉ để kiểm tra phạm vi công nhận; tài liệu không tự thay thế quy chế Việt Nam hay quy tắc bảo lưu của Hải Minh.
