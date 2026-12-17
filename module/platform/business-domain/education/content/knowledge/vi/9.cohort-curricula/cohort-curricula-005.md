# Chuyển nhóm tự chọn khi cấu trúc chương trình thay đổi

> **Trọng tâm bài học:** Phân tích cách phân bổ lại kết quả tích lũy khi nhóm tự chọn bị tách, gộp hoặc đổi điều kiện trong chương trình áp dụng cho một khóa. **Nguyên tắc cốt lõi:** Chỉ chuyển theo quyết định có hiệu lực của đúng cơ sở đào tạo, giữ nguyên nguồn kết quả và kiểm tra đủ từng nhóm cùng điều kiện con, không kết luận bằng tổng tín chỉ.

## Mục tiêu học tập

- Phân biệt chuyển nhóm yêu cầu với đổi học phần tương đương, công nhận tín chỉ và chuyển lớp học phần.
- Xác định đúng chương trình theo khóa, phụ lục chuyển tiếp và phiên bản chính sách cho một hồ sơ cụ thể.
- Lập phân bổ không trùng kết quả và tính phần thiếu định lượng cùng điều kiện con sau chuyển.
- Thiết kế hồ sơ chốt có căn cứ, phê duyệt và lịch sử để tái hiện được quyết định.
- Kiểm chứng phương án khi điểm thay đổi, công nhận tín chỉ chưa duyệt hoặc sinh viên chưa đăng ký được lớp cần học.

## 1. Bài toán cần giải quyết

Một cơ sở đào tạo có thể tách một nhóm tự chọn thành nhiều nhóm, gộp các nhóm, đổi danh mục học phần hoặc bổ sung điều kiện chuyên sâu. Sinh viên đang học dở cần biết những kết quả đã tích lũy còn được tính vào đâu và phải học thêm những gì.

Nếu chỉ sửa mã nhóm trên các học phần, hệ thống có thể làm mất kết quả tích lũy, tính một học phần hai lần hoặc hiển thị sinh viên đủ tín chỉ dù chưa đủ cơ cấu chương trình. Nếu bắt mọi khóa dùng cấu trúc mới, sinh viên có thể phải học thêm ngoài quyết định chuyển tiếp được phê duyệt.

Phân tích nghiệp vụ cần trả lời đồng thời:

- Sinh viên thuộc khóa và chương trình nào? Cấu trúc mới có thực sự áp dụng cho người đó không?
- Đang chuyển cách phân bổ kết quả sang nhóm yêu cầu mới, hay sinh viên xin đổi hướng chuyên sâu?
- Kết quả nào được bảo lưu, kết quả nào chỉ còn là tín chỉ ngoài chương trình?
- Phần thiếu sau chuyển được tính như thế nào? Có lộ trình mở lớp khả thi không?
- Ai được duyệt ngoại lệ, và có thể giải thích lại kết quả theo đúng chính sách tại thời điểm xét không?

Bài này tập trung vào chuyển nhóm tự chọn trong chương trình theo khóa. Không trình bày lại kỹ thuật BA cơ bản và không coi việc đổi cấu trúc chương trình là quyền tự động sửa hồ sơ học tập.

## 2. Phân biệt các đối tượng trước khi chuyển

### 2.1. Đối tượng học vụ

| Đối tượng | Ý nghĩa trong bài toán | Không được suy diễn |
|---|---|---|
| Học phần | Đơn vị kiến thức có mã, phiên bản nội dung, số tín chỉ và điều kiện học | Học phần có trong nhóm mới không đồng nghĩa sinh viên đã hoàn thành |
| Nhóm tự chọn | Một yêu cầu của chương trình: danh mục được chọn, mức tín chỉ tối thiểu và các điều kiện con | Tên nhóm giống nhau không chứng minh hai phiên bản có cùng yêu cầu |
| Lớp học phần | Một đợt tổ chức giảng dạy học phần với lịch, sức chứa và giảng viên cụ thể | Chuyển nhóm yêu cầu không tự chuyển sinh viên sang lớp khác |
| Kỳ học | Khoảng thời gian học vụ dùng để tổ chức đăng ký, giảng dạy và đánh giá | Kỳ học hiện tại không tự quyết định chương trình áp dụng cho mọi khóa |
| Lần đăng ký | Một lần sinh viên đăng ký học phần trong một lớp và kỳ học xác định | Học lại tạo lần đăng ký mới, không tạo thêm tín chỉ tích lũy cho cùng một kết quả đã được tính |
| Lần thi | Một lần đánh giá gắn với hồ sơ đăng ký hoặc hồ sơ dự thi theo quy định của cơ sở | Thi lại hay phúc khảo không tự tạo thêm một học phần đã đạt |
| Kết quả được phép tích lũy | Kết quả học tập được chọn theo quy tắc học vụ, hoặc kết quả công nhận tín chỉ đã có hiệu lực | Không cộng mọi dòng điểm, mọi lần đăng ký và mọi lần thi |
| Phân bổ kết quả vào nhóm | Quyết định dùng một kết quả hợp lệ để đáp ứng một yêu cầu trong chương trình | Đổi nhóm không sửa điểm gốc, lịch sử đăng ký hay quyết định công nhận |

Ví dụ: học phần HP203 có thể được mở thành hai lớp HP203-01 và HP203-02 trong cùng kỳ. Sinh viên từng trượt ở lần đăng ký R1, sau đó đạt ở R2. Khi chuyển nhóm, căn cứ là kết quả được phép tích lũy của HP203 theo chính sách học vụ áp dụng, không phải hai lần đăng ký hay số lần thi.

### 2.2. Ba loại thay đổi dễ bị nhầm

| Loại thay đổi | Phạm vi cần xử lý |
|---|---|
| Đổi tên hoặc mã hiển thị của nhóm | Giữ nguyên định danh yêu cầu hoặc có quan hệ đổi tên rõ ràng; kiểm chứng không đổi danh mục và điều kiện |
| Thay đổi cấu trúc nhóm của chương trình theo khóa | Có quy tắc chuyển tiếp, ánh xạ kết quả và tính lại phần thiếu cho đúng đối tượng |
| Sinh viên xin đổi hướng chuyên sâu hoặc chuyển toàn bộ chương trình | Có điều kiện tiếp nhận riêng; không mặc nhiên được xử lý như một thao tác đổi nhóm |

Một chương trình mới dành cho khóa mới không tự thay thế chương trình đang áp dụng cho khóa cũ. Cơ sở đào tạo có thể tiếp tục cấu trúc cũ, áp dụng phụ lục chuyển tiếp cho khóa cũ, hoặc cho phép chuyển toàn bộ chương trình theo một thủ tục khác. Phải xác định lựa chọn được phê duyệt trước khi tính tín chỉ.

## 3. Khung tình huống và chính sách dùng trong bài

**Toàn bộ cơ sở, mã và quy tắc dưới đây là dữ liệu giả định phục vụ học tập, không phải quy định chung của các trường.** Khi áp dụng thực tế, phải thay bằng văn bản có hiệu lực của cơ sở đào tạo tương ứng.

| Thành phần | Giá trị của tình huống |
|---|---|
| Cơ sở đào tạo | CS-GD01, cơ sở giả định |
| Ngành và khóa | Công nghệ thông tin, khóa 2024 |
| Chương trình gốc | CT-CNTT-K2024-v1 |
| Quy tắc xác định kết quả tích lũy | HV-K2024-1.0, áp dụng cho đối tượng của tình huống |
| Chính sách chuyển nhóm | PL-TC-K2024-2026.1, hiệu lực từ 01/08/2026 |
| Quy tắc đăng ký cho kỳ mở lớp tiếp theo | DKH-2026.1 |
| Kế hoạch áp dụng cho một sinh viên | CT-CNTT-K2024-v1 kèm PL-TC-K2024-2026.1, ký hiệu ngắn là v1+T1 |

PL-TC-K2024-2026.1 chỉ thay thế phần yêu cầu tự chọn được nêu trong phụ lục. Các yêu cầu khác của CT-CNTT-K2024-v1 vẫn giữ nguyên. Đây không phải việc chuyển sinh viên sang chương trình của khóa 2026.

Các giả định cụ thể của phụ lục:

1. Áp dụng cho sinh viên khóa 2024 thuộc danh sách được duyệt, chưa có quyết định tốt nghiệp; có xác nhận tiếp nhận thông tin của sinh viên trước khi chốt.
2. Phòng đào tạo chốt hồ sơ sau khi đơn vị chuyên môn duyệt ánh xạ. Sinh viên không được tự đổi nhóm để bỏ qua yêu cầu.
3. Mỗi kết quả hợp lệ chỉ được tính một lần trong phần tự chọn này. Không dùng lại kết quả đã phân bổ cho phần bắt buộc.
4. Tín chỉ của một kết quả là đơn vị không chia nhỏ trong phép phân bổ của tình huống. Một học phần 3 tín chỉ không được tách 1 tín chỉ cho nhóm này và 2 tín chỉ cho nhóm khác.
5. Tín chỉ vượt nhu cầu một nhóm không tự bù cho nhóm khác. Phần vượt vẫn được lưu và giải thích trên hồ sơ.
6. Kết quả chưa có hiệu lực hoặc quyết định công nhận còn chờ duyệt không được dùng để chốt đủ điều kiện.
7. Hồ sơ đã chốt được quản lý theo phiên bản. Không sửa trực tiếp nội dung chương trình gốc hay ghi đè phương án đã từng có hiệu lực.

Các giả định này cần được lưu cùng mã chính sách. Một cơ sở khác có thể cho phép chia phần tín chỉ, dùng chung học phần giữa các yêu cầu hoặc áp dụng quy tắc bảo lưu khác. Không mang các giả định của CS-GD01 sang cơ sở khác.

## 4. Mô hình hóa yêu cầu cũ, yêu cầu mới và ánh xạ

### 4.1. Yêu cầu cần đáp ứng

Phần tự chọn của chương trình gốc có tổng yêu cầu 15 tín chỉ:

| Nhóm trong CT-CNTT-K2024-v1 | Mức tối thiểu |
|---|---:|
| G-A: Hệ thống ứng dụng | 9 tín chỉ |
| G-B: Dữ liệu ứng dụng | 6 tín chỉ |

Phụ lục T1 thay cấu trúc trên bằng:

| Nhóm đích trong v1+T1 | Mức tối thiểu | Điều kiện bổ sung |
|---|---:|---|
| G-N: Nền tảng tích hợp | 6 tín chỉ | Chỉ nhận học phần trong danh mục được duyệt |
| G-C: Chuyên sâu số | 9 tín chỉ | Có ít nhất một trong HP205 hoặc HP206, mỗi học phần 3 tín chỉ |

Tổng tối thiểu vẫn là 15 tín chỉ. Điều kiện HP205 hoặc HP206 là điều kiện con bên trong G-C, không phải thêm 3 tín chỉ ngoài mức 9 tín chỉ của nhóm này.

Không chỉ lưu quan hệ “G-A chuyển thành G-N”. Một nhóm nguồn có thể tách sang nhiều nhóm đích; cần xét từng kết quả học phần và điều kiện của nhóm đích.

### 4.2. Danh mục ánh xạ của phụ lục T1

| Học phần | Tín chỉ | Nhóm nguồn | Nhóm đích được phép | Ghi chú |
|---|---:|---|---|---|
| HP201: Cơ sở dữ liệu nâng cao | 3 | G-A | G-N | Chỉ dùng một lần |
| HP202: Tích hợp hệ thống | 3 | G-A | G-N hoặc G-C | Phải chọn một nhóm trong phương án chốt |
| HP203: Phân tích dữ liệu | 3 | G-B | G-C | Là điều kiện tiên quyết của HP205 theo chính sách trong tình huống |
| HP204: Chuyên đề ứng dụng | 3 | G-A | G-C | Không thay thế điều kiện HP205 hoặc HP206 |
| HP205: Đồ án dữ liệu | 3 | G-B | G-C | Đáp ứng điều kiện con của G-C |
| HP206: Dự án chuyên sâu | 3 | Không thuộc danh mục cũ | G-C | Đáp ứng điều kiện con của G-C; có điều kiện đăng ký riêng |

Chuyển HP204 từ nhóm nguồn G-A sang nhóm đích G-C không làm HP204 trở thành HP205. **Ánh xạ nhóm**, **tương đương học phần** và **công nhận tín chỉ** là ba quyết định khác nhau.

Một bảng ánh xạ có thể cần thêm:

- Chương trình nguồn, chương trình hoặc phụ lục đích, cơ sở và khóa áp dụng.
- Phiên bản học phần, số tín chỉ được công nhận, thời điểm kết quả thuộc phạm vi bảo lưu.
- Nhóm đích có thể chọn và điều kiện dùng vào nhóm.
- Có đáp ứng điều kiện con, điều kiện tiên quyết hoặc chỉ được tính vào tổng tín chỉ hay không.
- Mã quyết định phê duyệt, thời hạn hiệu lực và người có thẩm quyền.

Không suy ra tương đương chỉ vì tên học phần giống nhau hoặc cùng có 3 tín chỉ.

### 4.3. Trường hợp quan hệ phức tạp

| Quan hệ thay đổi | Cách phân tích |
|---|---|
| Một nhóm cũ tách thành hai nhóm mới | Phân loại từng kết quả; kiểm tra từng mức tối thiểu mới |
| Nhiều nhóm cũ gộp thành một nhóm mới | Loại trừ việc cùng một kết quả xuất hiện ở nhiều nhóm nguồn rồi bị cộng lặp |
| Học phần được chọn vào nhiều nhóm đích | Sinh nhiều phương án hợp lệ nhưng chốt một phân bổ; không nhân đôi tín chỉ |
| Hai học phần cũ mới đủ thay một học phần mới | Cần quyết định tương đương dạng tổ hợp; không công nhận từng học phần cũ là một bản đầy đủ của học phần mới |
| Học phần mới có số tín chỉ khác | Lưu số tín chỉ đạt và số tín chỉ được công nhận riêng theo quyết định; không tự nâng số tín chỉ |
| Học phần bị loại khỏi danh mục | Kiểm tra điều khoản bảo lưu theo khóa và thời điểm kết quả; nếu không được tính thì lưu là ngoài yêu cầu, không xóa kết quả |

## 5. Tính phần còn thiếu trên hồ sơ sinh viên

### 5.1. Ảnh chụp dữ liệu của SV0248

Tại thời điểm lập phương án P1, SV0248 thuộc CT-CNTT-K2024-v1 và có bốn kết quả đã đạt, có hiệu lực:

| Kết quả tích lũy | Học phần | Tín chỉ | Phân bổ cũ |
|---|---|---:|---|
| KQ-01 | HP201 | 3 | G-A |
| KQ-02 | HP202 | 3 | G-A |
| KQ-03 | HP203 | 3 | G-B |
| KQ-04 | HP204 | 3 | G-A |

Sinh viên có 12 tín chỉ hợp lệ trong phạm vi đang xét:

- Theo cấu trúc cũ: G-A có 9, G-B có 3; thiếu 3 tín chỉ G-B.
- Theo phụ lục T1: phải phân bổ lại; không được kết luận chỉ bằng tổng 12.

Phương án P1:

| Nhóm đích | Kết quả được phân bổ | Tín chỉ hiện có | Kết luận |
|---|---|---:|---|
| G-N | KQ-01, KQ-02 | 6 | Đủ mức tối thiểu |
| G-C | KQ-03, KQ-04 | 6 | Thiếu 3 tín chỉ; chưa có HP205 hoặc HP206 |
| Toàn phần tự chọn | Bốn kết quả khác nhau | 12 | Chưa hoàn thành |

Nếu SV0248 hoàn thành HP205 và được phép tích lũy 3 tín chỉ:

- G-N đạt 6 tín chỉ.
- G-C đạt 9 tín chỉ, đồng thời có HP205.
- Tổng phần tự chọn đạt 15 tín chỉ.

Một học phần HP205 giải quyết cả mức thiếu 3 tín chỉ của G-C và điều kiện con của G-C. Không cộng hai yêu cầu này thành “thiếu 6 tín chỉ”.

### 5.2. Vì sao lựa chọn nhóm cho HP202 quan trọng?

Nếu phân bổ HP202 vào G-C thì:

- G-N chỉ có HP201, tức 3 tín chỉ.
- G-C có HP202, HP203, HP204, tức 9 tín chỉ nhưng vẫn chưa có HP205 hoặc HP206.
- Tổng đã đạt vẫn là 12 tín chỉ, nhưng phương án để lại nhiều ràng buộc chưa đáp ứng.

Theo danh mục T1 trong ví dụ, G-N chỉ nhận HP201 và HP202. Khi chưa chốt, có thể đưa HP202 về G-N để tạo phương án P1. Không cần buộc sinh viên học lại HP202 chỉ vì cách phân bổ ban đầu không tốt.

Đây là lý do hệ thống cần tìm phương án đáp ứng toàn bộ cấu trúc, thay vì duyệt danh sách và nhét mỗi học phần vào nhóm gặp đầu tiên. Trường hợp không có phương án thỏa mãn phải báo đúng phần thiếu hoặc xung đột, không tự nới điều kiện.

### 5.3. Cách diễn đạt quy tắc tính

Với một nhóm g:

```text
Tín chỉ của g =
  tổng tín chỉ được công nhận của các kết quả hợp lệ đã phân bổ vào g.

Thiếu định lượng của g =
  max(0, tín chỉ tối thiểu của g - tín chỉ của g).

Hoàn thành phần tự chọn =
  mọi nhóm đạt mức tối thiểu
  và mọi điều kiện con đều thỏa
  và mọi phân bổ hợp lệ
  và không có kết quả bị dùng trùng trái chính sách.
```

Tổng các mức thiếu định lượng không luôn bằng số tín chỉ tối thiểu phải học thêm. Điều kiện con có thể trùng với phần thiếu của nhóm; danh mục hạn chế có thể làm một phương án không khả thi. Báo cáo nên tách:

- Tín chỉ hợp lệ đã có.
- Phân bổ được đề xuất.
- Mức thiếu định lượng từng nhóm.
- Điều kiện con chưa đạt.
- Lộ trình học thêm khả thi, nếu đã đủ dữ kiện để xác định.

Không dùng công thức “tổng tối thiểu trừ tổng đã học” làm kết luận xét hoàn thành chương trình.

## 6. Luồng nghiệp vụ từ thay đổi chương trình đến chốt chuyển

### Bước 1: Xác nhận căn cứ áp dụng

Đơn vị quản lý chương trình xác định phụ lục hoặc chương trình đích, cơ sở, ngành, khóa, hình thức đào tạo và thời điểm hiệu lực. Phải biết trường hợp nào tiếp tục theo cấu trúc cũ và trường hợp nào thuộc diện chuyển.

Danh sách sinh viên bị tác động cần được lập từ hồ sơ chương trình đang có hiệu lực. Không lọc chỉ bằng năm tuyển sinh nếu có sinh viên chuyển ngành, bảo lưu hoặc đang theo kế hoạch cá nhân được phê duyệt.

### Bước 2: Duyệt ánh xạ và phương án bảo lưu

Đơn vị chuyên môn xác định các học phần được dùng vào nhóm đích và phạm vi tương đương. Người có thẩm quyền phê duyệt điều khoản chuyển tiếp, bao gồm cách giải quyết kết quả đã đạt và các lớp đang học.

Nếu danh mục mới không có đường hoàn thành khả thi cho một nhóm sinh viên, cần trình phương án học phần thay thế, lớp bổ sung hoặc bảo lưu yêu cầu cũ. Phần mềm không tự tạo ngoại lệ học vụ để làm báo cáo “đủ”.

### Bước 3: Lập ảnh chụp dữ liệu đánh giá

Ghi nhận ít nhất:

- Hồ sơ chương trình đang áp dụng và phiên bản phân bổ hiện tại.
- Kết quả đã có hiệu lực, các lần học lại liên quan và kết quả bị loại trừ.
- Công nhận tín chỉ đã duyệt, hồ sơ đang chờ duyệt.
- Lớp đang học, đăng ký dự kiến, trạng thái phúc khảo hoặc điều chỉnh điểm có thể ảnh hưởng.
- Phiên bản chính sách, bảng ánh xạ và mốc dữ liệu đánh giá.

Ảnh chụp phục vụ so sánh và giải thích. Khi chốt, phải kiểm tra dữ liệu hiện tại chưa thay đổi theo cách làm phương án mất hiệu lực.

### Bước 4: Mô phỏng phương án

Tạo phân bổ đích, tính phần thiếu và phân loại tác động. So sánh cấu trúc cũ với cấu trúc đích để thấy:

- Kết quả nào tiếp tục được tính.
- Kết quả nào đổi nhóm.
- Kết quả nào không còn đáp ứng yêu cầu.
- Có phát sinh học phần phải học thêm hay không.
- Có xung đột với lớp đang học hoặc kế hoạch tốt nghiệp hay không.

Mô phỏng không thay hồ sơ chính thức, không chiếm chỗ lớp học phần và không làm phát sinh nghĩa vụ học phí.

### Bước 5: Xử lý các trường hợp cần quyết định

Các hồ sơ thiếu ánh xạ, có kết quả chưa chốt, thay đổi khối lượng học hoặc có ràng buộc không thể hoàn thành phải đi vào danh sách ngoại lệ có người xử lý.

Cần lưu quyết định ở mức đủ cụ thể: ai được áp dụng, kết quả nào được bảo lưu, dùng vào yêu cầu nào, theo phiên bản nào. Không dùng một ghi chú tự do như “đã được khoa đồng ý” để bỏ mọi kiểm tra.

### Bước 6: Thông báo tác động và lấy xác nhận theo chính sách

Với giả định của CS-GD01, sinh viên xác nhận đã nhận thông tin trước khi chốt. Thông báo cần có phần so sánh trước và sau, phần thiếu, lớp đang học có bị ảnh hưởng không và kênh yêu cầu xem xét.

Xác nhận đã nhận thông tin không đồng nghĩa sinh viên có quyền tự phê duyệt tương đương. Nếu cơ sở thực tế yêu cầu đồng ý tự nguyện thay vì chỉ xác nhận tiếp nhận, phải mô hình hóa đúng nội dung đồng ý đó.

### Bước 7: Kiểm tra lại và chốt

Trước khi chốt, kiểm tra hồ sơ chương trình, kết quả và chính sách vẫn đúng phiên bản của phương án được duyệt. Khi có thay đổi, phương án phải được tính lại và phê duyệt lại nếu tác động đã khác.

Ghi nhận cùng một lần chốt:

- Liên kết chương trình gốc với phụ lục áp dụng.
- Phiên bản phân bổ mới và các căn cứ.
- Phương án được duyệt, người duyệt, thời điểm hiệu lực.
- Trạng thái kết thúc của phân bổ cũ, nhưng vẫn giữ lịch sử tra cứu.
- Kết quả kiểm tra và các ngoại lệ được cho phép.

Không được có trạng thái nửa chừng: chương trình đã chuyển nhưng phân bổ còn theo yêu cầu cũ mà báo cáo lại coi là hợp lệ.

### Bước 8: Theo dõi lộ trình hoàn thành

Sau khi chốt chuyển, sinh viên vẫn phải thực hiện đăng ký học phần theo luồng riêng. Phòng đào tạo theo dõi các học phần cần mở cho diện chuyển tiếp, các trường hợp chưa đăng ký được và tác động tới đợt xét tốt nghiệp.

“Đã chuyển nhóm thành công” chỉ xác nhận kế hoạch và phân bổ có hiệu lực. Nó không xác nhận sinh viên đã học đủ, đã có chỗ trong lớp hoặc đã đủ mọi điều kiện tốt nghiệp.

## 7. Kiểm chứng với đăng ký, lớp học phần và các thay đổi kết quả

### 7.1. Điều kiện tiên quyết

Trong tình huống CS-GD01, HP205 yêu cầu kết quả đạt của HP203 đã có hiệu lực trước thời điểm xét đăng ký theo DKH-2026.1.

SV0248 có KQ-03 hợp lệ nên đáp ứng điều kiện này trong ảnh chụp P1. Tuy nhiên:

- HP203 được chuyển vào G-C không phải nguyên nhân làm tiên quyết đạt; kết quả học tập hợp lệ mới là căn cứ.
- Một quyết định chỉ công nhận 3 tín chỉ tự chọn không nhất thiết tương đương hoàn thành HP203.
- Nếu công nhận tín chỉ được phép đáp ứng cả tiên quyết, phạm vi đó phải được ghi rõ trong quyết định và chính sách.
- Nếu kết quả HP203 bị sửa, kiểm tra lại các đăng ký còn được phép điều chỉnh theo quy định. Không tự xóa lịch sử học đã diễn ra.

### 7.2. Trùng lịch, tranh suất cuối và danh sách chờ

Giả sử kỳ tiếp theo có lớp HP205-01:

- SV0248 còn phải kiểm tra trùng lịch với các lớp đang giữ theo DKH-2026.1.
- Lớp chỉ còn một chỗ và hai sinh viên cùng đăng ký. Chỉ một yêu cầu được xác nhận giữ chỗ theo quy tắc sức chứa và ưu tiên đã ban hành.
- Việc cả hai đã có phương án chuyển nhóm không tạo thêm chỗ và không cho phép vượt sức chứa.
- Người còn lại chỉ vào danh sách chờ nếu quy tắc của kỳ học cho phép. Trạng thái chờ không được coi là đăng ký thành công hoặc tín chỉ chắc chắn sẽ đạt.

Cần phân biệt ba kết luận: **thiếu 3 tín chỉ**, **có học phần dự kiến để bù**, và **đã đăng ký được lớp cho học phần đó**.

Chính sách chuyển tiếp có thể quy định ưu tiên mở lớp hoặc ưu tiên đăng ký. Nếu có, phải ghi đúng phạm vi và phiên bản; không tự suy ra quyền ưu tiên từ việc sinh viên sắp tốt nghiệp.

### 7.3. Học lại và nhiều lần thi

Nếu HP203 có lần đăng ký R1 không đạt và R2 đạt, cơ sở chọn kết quả được phép tích lũy theo HV-K2024-1.0. Chỉ kết quả được chọn mới đi vào phép phân bổ.

Một lần thi bổ sung, một lần thi lại hoặc một kết quả phúc khảo có thể thay đổi kết quả của hồ sơ liên quan. Chúng không được cộng thành nhiều bộ tín chỉ HP203. Nếu quy định thay đổi cách chọn điểm giữa các lần học, phiên bản quy tắc chọn kết quả phải là một căn cứ của phương án.

Không dùng việc chuyển nhóm để:

- Xóa lần học không đạt.
- Biến một kết quả chưa đạt thành đã đạt.
- Tạo lại quyền đăng ký đã bị giới hạn.
- Tự miễn học phí học lại hoặc sửa khoản thu đã phát sinh.

### 7.4. Phúc khảo và công nhận tín chỉ

Nếu sau khi lập P1, HP204 bị điều chỉnh từ đạt sang chưa đạt, P1 không còn căn cứ cho 12 tín chỉ. Phải đánh giá lại trên 9 tín chỉ hợp lệ còn lại.

Nếu HP204 đang chưa đạt và có đơn phúc khảo chờ giải quyết, không được dùng kết quả kỳ vọng là đạt để chốt. Có thể hiển thị một kịch bản dự kiến riêng, nhưng phải tách khỏi kết quả chính thức.

Tương tự, một hồ sơ đề nghị công nhận học phần bên ngoài tương đương HP205 chỉ được sử dụng khi quyết định có hiệu lực và ghi đủ phạm vi. Quyết định công nhận 3 tín chỉ tổng tự chọn nhưng không chỉ định đáp ứng HP205/HP206 không tự làm điều kiện con của G-C đạt.

Khi các căn cứ thay đổi sau chuyển:

1. Giữ lại phương án và ảnh chụp đã dùng ở lần chốt trước.
2. Tạo lần đánh giá mới.
3. Xác định phần thiếu và những quyết định tiếp theo bị ảnh hưởng.
4. Thực hiện điều chỉnh theo thẩm quyền, không sửa ngược lịch sử để làm như phương án cũ chưa từng tồn tại.

## 8. Quy tắc quyết định cho các ngoại lệ thường gặp

| Tình huống | Cách xử lý theo phạm vi bài |
|---|---|
| Sinh viên thuộc khóa 2023, không nằm trong phạm vi T1 | Không áp dụng T1; tìm chính sách đúng đối tượng |
| CT-CNTT-K2026-v2 đã ban hành nhưng không có quyết định cho khóa 2024 | Tiếp tục căn cứ chương trình đang áp dụng; không tự chuyển |
| Học phần cũ có trong kết quả nhưng thiếu ánh xạ | Gắn trạng thái cần xét; không tự bỏ kết quả hoặc ép vào nhóm gần tên |
| Cùng một kết quả được đề xuất vào G-N và G-C | Từ chối phương án trùng theo T1; lựa chọn một phân bổ hợp lệ |
| Đủ 15 tín chỉ nhưng thiếu điều kiện HP205/HP206 | Chưa hoàn thành phần tự chọn |
| Học phần đang học được dự kiến đạt trong kỳ này | Hiển thị dự kiến riêng; chưa tính là kết quả tích lũy chính thức |
| Phúc khảo hoặc công nhận tín chỉ chưa có kết quả | Không suy đoán kết quả; xử lý theo điều kiện chốt của phụ lục |
| Lớp cần học không mở hoặc đã hết chỗ | Báo rủi ro lộ trình; trình phương án mở lớp/thay thế nếu cần, không báo đã hoàn tất |
| Sinh viên đã có quyết định tốt nghiệp | Nằm ngoài T1 trong tình huống; không chuyển ngược để thay căn cứ đã xét |
| Sinh viên đang trong đợt xét tốt nghiệp nhưng chưa có quyết định | Kiểm tra trạng thái khóa hồ sơ và cơ quan có quyền mở lại; thống nhất một căn cứ xét có hiệu lực |
| Sinh viên muốn quay về phương án cũ sau khi đã học theo phương án mới | Cần quyết định điều chỉnh mới và phân tích tác động; không xóa lần chuyển cũ |
| Có tín chỉ dư sau chuyển | Giữ kết quả và lý do không dùng; không tự hoàn học phí hoặc cộng vào nhóm khác |

Một ngoại lệ được duyệt cho một sinh viên không tự trở thành quy tắc áp dụng cho toàn khóa. Nếu cần áp dụng hàng loạt, cơ sở phải ban hành hoặc cập nhật chính sách tương ứng.

## 9. Hồ sơ cần lưu để giải thích và tái hiện quyết định

### 9.1. Thông tin tối thiểu

| Nhóm thông tin | Nội dung |
|---|---|
| Định danh học vụ | Cơ sở, sinh viên, ngành, khóa, hồ sơ chương trình áp dụng |
| Căn cứ nguồn và đích | Mã chương trình nguồn, phụ lục/chương trình đích, phạm vi hiệu lực |
| Căn cứ chính sách | Phiên bản học vụ, chuyển tiếp, tương đương/công nhận và đăng ký khi liên quan |
| Dữ liệu kết quả | Định danh kết quả được chọn, nguồn đăng ký hoặc quyết định công nhận, số tín chỉ hợp lệ |
| Phân bổ | Kết quả nào vào nhóm nào, đáp ứng điều kiện con nào, lý do loại trừ hoặc để dư |
| So sánh tác động | Phần đủ, phần thiếu và điều kiện chưa đạt trước/sau |
| Phê duyệt | Người đề xuất, người duyệt, xác nhận của sinh viên khi cần, thời điểm hiệu lực |
| Phiên bản đánh giá | Phiên bản hồ sơ, mốc dữ liệu và lần đánh giá đã dùng khi chốt |

Không sao chép lại điểm hoặc đổi mã học phần chỉ để chuyển nhóm. Hồ sơ phân bổ nên tham chiếu tới kết quả nguồn, nhờ đó có thể truy vết khi điểm hoặc quyết định công nhận thay đổi.

### 9.2. Trạng thái đề xuất

```mermaid
flowchart TD
    A["Nháp"] --> B["Đã mô phỏng trên ảnh chụp dữ liệu"]
    B --> C["Chờ xử lý hoặc phê duyệt"]
    C --> D["Đã duyệt"]
    D --> E{"Căn cứ còn đúng khi áp dụng?"}
    E -->|Có| F["Đã áp dụng và lưu phiên bản"]
    E -->|Không| G["Cần đánh giá lại"]
    G --> B
    A --> H["Hủy hồ sơ đề xuất"]
    B --> H
    C --> H
    F --> I["Có phiên bản thay thế và giữ lịch sử cũ"]
```

Sơ đồ mô tả trạng thái hồ sơ chuyển nhóm, không phải trạng thái đăng ký lớp hay trạng thái hoàn thành chương trình. Nhánh thay thế sau khi áp dụng phải đi qua một hồ sơ điều chỉnh có thẩm quyền; không sửa ngược phiên bản đã có hiệu lực.

“Đã duyệt” khác “đã áp dụng”: một hồ sơ có thể được phê duyệt để có hiệu lực sau đó. Đến lúc áp dụng vẫn cần kiểm tra phiên bản và đối tượng còn hợp lệ.

### 9.3. Tránh chốt hai lần và ghi đè đồng thời

Nếu cán bộ A đang chốt phương án trong lúc cán bộ B cập nhật kết quả công nhận tín chỉ, hệ thống phải phát hiện căn cứ đánh giá đã đổi. Không dùng kết quả tính trên dữ liệu cũ rồi đánh dấu như đã tính trên dữ liệu mới.

Một lần chốt phải gắn với phiên bản hồ sơ chương trình và tập kết quả cụ thể. Gửi lại cùng yêu cầu sau lỗi kết nối cần trả về kết quả chốt đã có, không tạo thêm một lần chuyển có hiệu lực.

Nếu chuyển hàng loạt, theo dõi trạng thái từng sinh viên. Không tuyên bố toàn khóa đã chuyển khi một phần hồ sơ còn lỗi. Việc xử lý thành công một hồ sơ không được che mất hồ sơ cần xét riêng.

## 10. Tiêu chí kiểm chứng nghiệp vụ

Các tiêu chí sau dùng để làm rõ yêu cầu cho hệ thống tại CS-GD01; chúng không thay thế phê duyệt học vụ:

1. **Đúng đối tượng:** Hồ sơ ngoài khóa và danh sách áp dụng T1 không được chuyển bằng T1.
2. **Đúng phiên bản:** Phương án hiển thị CT-CNTT-K2024-v1 kèm T1, không âm thầm đổi thành chương trình khóa 2026.
3. **Không tính trùng:** KQ-02 chỉ có thể được dùng một lần giữa G-N và G-C theo T1.
4. **Tính đủ cơ cấu:** Bốn kết quả của SV0248 tạo phương án P1 với G-N 6, G-C 6, tổng 12 và thiếu một học phần phù hợp 3 tín chỉ.
5. **Điều kiện con không cộng kép:** Sau khi HP205 đạt và có hiệu lực, G-C đạt 9 và thỏa điều kiện con; không yêu cầu thêm 3 tín chỉ lần nữa.
6. **Không chỉ xét tổng:** Một hồ sơ có 15 tín chỉ nhưng G-N chưa đạt 6 hoặc chưa có HP205/HP206 vẫn bị xác định chưa hoàn thành.
7. **Căn cứ thay đổi:** Khi KQ-04 mất trạng thái hợp lệ trước chốt, phương án P1 phải được tính lại, không được áp dụng bằng ảnh chụp cũ.
8. **Đăng ký độc lập:** Áp dụng chuyển nhóm không tạo lần đăng ký HP205-01; trùng lịch, sức chứa, danh sách chờ và tiên quyết vẫn được kiểm tra riêng.
9. **Lịch sử còn nguyên:** Truy vấn hồ sơ trước ngày hiệu lực thể hiện phân bổ cũ; hồ sơ mới thể hiện phân bổ mới cùng căn cứ chuyển.
10. **Giải thích được:** Cán bộ và sinh viên nhìn thấy vì sao một kết quả không được tính, không chỉ một nhãn “không hợp lệ”.

Ngoài các tình huống trên, cần kiểm chứng các quan hệ tách/gộp nhóm, học phần nhiều lựa chọn, kết quả học lại, phúc khảo, quyết định công nhận có phạm vi hạn chế và hồ sơ đang khóa để xét tốt nghiệp.

## Sản phẩm mẫu: Hồ sơ chốt chuyển nhóm P1

### Kịch bản đầu-cuối

Tại CS-GD01, SV0248 thuộc danh sách áp dụng T1 và chưa có quyết định tốt nghiệp. Đầu vào là CT-CNTT-K2024-v1, HV-K2024-1.0, PL-TC-K2024-2026.1 và bốn kết quả KQ-01 đến KQ-04 đã có hiệu lực ở mục 5. Tình huống mẫu này giả định đơn vị chuyên môn đã duyệt ánh xạ, sinh viên đã xác nhận nhận thông tin và phòng đào tạo có thẩm quyền chốt; các căn cứ không thay đổi giữa phê duyệt và áp dụng.

Phòng đào tạo kiểm tra phạm vi, mô phỏng hai cách phân bổ HP202, chọn P1, công bố tác động rồi kiểm tra lại căn cứ ngay trước khi chốt. Đầu ra là **hồ sơ chuyển nhóm đã áp dụng nhưng phần tự chọn chưa hoàn thành**, không phải quyết định tốt nghiệp. Bộ kết quả bàn giao dưới đây đủ để người học đối chiếu phân bổ, trạng thái và thông báo tác động:

| Thành phần hồ sơ P1 | Giá trị sau chốt |
|---|---|
| Đối tượng | CS-GD01 / SV0248 / ngành CNTT / khóa 2024 |
| Chương trình áp dụng | CT-CNTT-K2024-v1 kèm PL-TC-K2024-2026.1; không chuyển sang chương trình khóa 2026 |
| Căn cứ kết quả | Ảnh chụp KQ-01, KQ-02, KQ-03, KQ-04 cùng phiên bản nguồn đã kiểm tra khi áp dụng |
| Phân bổ G-N | KQ-01 của HP201: 3 tín chỉ; KQ-02 của HP202: 3 tín chỉ; tổng 6/6 |
| Phân bổ G-C | KQ-03 của HP203: 3 tín chỉ; KQ-04 của HP204: 3 tín chỉ; tổng 6/9 |
| Kết luận học vụ trong phạm vi | Tổng 12/15; thiếu định lượng 3 tín chỉ G-C; chưa có HP205 hoặc HP206; chưa hoàn thành phần tự chọn |
| Phê duyệt và áp dụng | Lưu định danh người duyệt ánh xạ, người chốt, xác nhận nhận thông tin, thời điểm duyệt và thời điểm áp dụng thực tế; không trước hiệu lực T1 |
| Lịch sử | Kết thúc hiệu lực phân bổ cũ tại mốc chuyển; giữ bản cũ và liên kết tới P1 |
| Tác động ngoài phạm vi | Không tạo đăng ký lớp, không sửa điểm, không phát sinh hoặc miễn học phí chỉ từ lần chuyển này |

Thông báo cho SV0248: “P1 đã được áp dụng theo v1+T1. G-N đạt 6 tín chỉ; G-C có 6, còn thiếu 3 và điều kiện HP205/HP206. Một kết quả đạt hợp lệ của HP205 hoặc HP206 có thể giải quyết cả hai yêu cầu này. Việc vào lớp còn phụ thuộc điều kiện đăng ký và chỗ học; P1 không giữ chỗ cho sinh viên.”

### Bộ tiêu chí nghiệm thu đầu ra

| Mã | Given: Dữ kiện | When: Thao tác | Then: Kết quả bắt buộc |
|---|---|---|---|
| P1-01 | Đúng đối tượng T1, đủ phê duyệt và xác nhận, căn cứ không đổi | Phòng đào tạo chốt P1 | Một phiên bản phân bổ có hiệu lực được tạo; kết quả gốc không đổi; lưu căn cứ và lịch sử |
| P1-02 | Bốn kết quả hợp lệ, mỗi kết quả dùng đúng một lần | Tính mức đáp ứng sau chuyển | G-N = 6, G-C = 6, tổng = 12; thiếu 3 G-C và điều kiện con chưa đạt; không báo thiếu 6 chỉ vì cộng kép điều kiện con |
| P1-03 | P1 đã áp dụng, chưa có kết quả HP205/HP206 | Xem tiến độ | Hiện “chưa hoàn thành phần tự chọn”; không tạo đăng ký hay tín chỉ kỳ vọng |
| P1-04 | Cùng yêu cầu chốt P1 đã thành công nhưng người dùng chưa nhận phản hồi | Gửi lại yêu cầu đó | Trả lại lần chốt đã có, không tạo hai phiên bản đồng thời có hiệu lực |
| P1-05 | KQ-04 đã đổi thành chưa đạt trước lúc chốt | Yêu cầu áp dụng bản P1 đã duyệt | Dừng áp dụng bản cũ, đưa hồ sơ sang cần đánh giá lại; không ghi nhận 12 tín chỉ bằng dữ liệu đã lỗi thời |

### Vì sao thiết kế như vậy và nhánh biên

1. **Tham chiếu kết quả thay vì sao chép điểm:** KQ-02 được dùng đúng một lần; phúc khảo hoặc chọn lại kết quả học lại có thể truy ngược được các phương án bị ảnh hưởng.
2. **Tách thiếu tín chỉ khỏi thiếu điều kiện con:** Tránh báo đủ khi chỉ đủ tổng, đồng thời tránh bắt học thêm 6 tín chỉ trong khi một học phần 3 tín chỉ phù hợp giải quyết cả hai ràng buộc.
3. **Tách chốt chuyển khỏi đăng ký lớp:** Phân bổ P1 có thể hợp lệ dù lớp HP205-01 hết chỗ. Tiên quyết, trùng lịch, tranh suất cuối và danh sách chờ vẫn do DKH-2026.1 xử lý.
4. **Gắn phê duyệt với phiên bản căn cứ:** Chặn việc áp dụng phương án được duyệt trên điểm cũ; lịch sử không bị viết lại để che mất lần đánh giá trước.

Trong nhánh biên P1-05, giữ HP201 và HP202 ở G-N thì G-N = 6, G-C chỉ còn HP203 = 3, tổng hợp lệ = 9. Phải đánh giá lại phần thiếu G-C = 6 và điều kiện con, rồi duyệt lại theo tác động. Nếu sau đó chỉ HP205 đạt, G-C mới lên 6: điều kiện con đã thỏa nhưng còn thiếu 3 tín chỉ G-C. Đây là nhánh độc lập với hồ sơ P1 đã áp dụng trong kịch bản chính, không cộng dồn hai kết luận.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thay mọi hồ sơ khóa 2024 bằng chương trình khóa 2026 vì cấu trúc mới đã ban hành | Bỏ qua phạm vi chuyển tiếp, phát sinh yêu cầu không được phê duyệt | Sai: dùng CT-CNTT-K2026-v2 cho SV0248 → Đúng: giữ v1 kèm T1 đúng danh sách áp dụng và mốc hiệu lực |
| Cho KQ-02 vào cả G-N và G-C | Nhầm danh mục có nhiều lựa chọn với quyền dùng trùng; làm tăng tín chỉ giả | Sai: cộng HP202 hai lần → Đúng: chốt một nhóm cho KQ-02 theo T1, trong P1 là G-N |
| Kết luận hoàn thành chỉ vì tổng đạt 15 | Không kiểm tra cơ cấu và điều kiện con; HPX có thể đủ tổng nhưng không thay HP205/HP206 | Tách kết quả từng nhóm và điều kiện con; chỉ báo hoàn thành khi mọi ràng buộc đều đạt |
| Cộng thiếu 3 tín chỉ G-C với HP205 thành thiếu 6 | Coi điều kiện con là một nhóm tín chỉ ngoài G-C | Hiển thị hai ràng buộc riêng nhưng chỉ tính HP205 một lần vào G-C; đạt HP205 hợp lệ đưa P1 từ 12 lên 15 |
| Chốt bằng KQ-04 cũ sau khi kết quả nguồn đã sửa | Phê duyệt và dữ liệu áp dụng lệch phiên bản, báo dư 3 tín chỉ | Kiểm tra phiên bản căn cứ ngay trước chốt; dừng bản P1 cũ, tính lại trên 9 tín chỉ hợp lệ và xử lý phê duyệt lại |
| Coi chuyển nhóm là đã giữ chỗ HP205-01 hoặc miễn phí học lại | Gộp luồng chương trình với đăng ký và thu phí; sinh viên nhận cam kết sai | Chỉ ghi trạng thái phân bổ; tạo yêu cầu đăng ký riêng và kiểm tra lịch, chỗ, danh sách chờ; xử lý khoản thu theo quy định tài chính riêng |

## Bài thực hành

Giữ nguyên các chính sách và danh mục của CS-GD01 đã nêu. Các câu dưới đây là những nhánh độc lập, không cộng dồn dữ kiện giữa các câu.

### Bài 1: Phương án phân bổ ban đầu

SV0248 có bốn kết quả KQ-01 đến KQ-04 như mục 5. Một cán bộ phân bổ HP201 vào G-N; HP202, HP203 và HP204 vào G-C.

- Phương án đã hoàn thành phần tự chọn chưa?
- Có thể điều chỉnh phân bổ nào để giảm phần thiếu mà không sửa điểm?
- Sau điều chỉnh, học phần nào trong danh mục có thể giải quyết đồng thời phần thiếu và điều kiện con?

Đầu ra: bảng G-N/G-C trước và sau điều chỉnh, kết luận hoàn thành và một lộ trình bù hợp lệ.

### Bài 2: Đã học đủ tổng tín chỉ

Một sinh viên có năm kết quả đạt: HP201, HP202, HP203, HP204 và HPX, mỗi học phần 3 tín chỉ. Một quyết định riêng cho phép HPX vào G-C nhưng ghi rõ HPX không thay HP205 hoặc HP206.

- Sinh viên đã hoàn thành phần tự chọn chưa?
- Cần hiển thị phần chưa đạt như thế nào để tránh câu trả lời sai “thiếu 0 nên đã đủ”?

Đầu ra: kết luận riêng cho tín chỉ, điều kiện con và một thông báo lý do chưa hoàn thành.

### Bài 3: Dữ liệu đổi trước lúc chốt

P1 của SV0248 đã duyệt trên 12 tín chỉ. Trước khi áp dụng, KQ-04 của HP204 bị điều chỉnh thành chưa đạt. Tất cả dữ kiện khác giữ nguyên.

- Vì sao không được áp dụng nguyên P1?
- Sau khi phân bổ HP201 và HP202 vào G-N, G-C có bao nhiêu tín chỉ hợp lệ?
- Chỉ hoàn thành thêm HP205 có đủ phần tự chọn không?

Đầu ra: quyết định áp dụng hay đánh giá lại P1, bảng tín chỉ hợp lệ và phần thiếu sau giả định HP205 đạt.

### Bài 4: Chuyển thành công nhưng chưa có lớp

P1 của SV0248 đã áp dụng. SV0248 đủ điều kiện tiên quyết của HP205 và không trùng lịch, nhưng khi hệ thống xét xác nhận đăng ký thì HP205-01 đã hết chỗ. Theo DKH-2026.1 của tình huống, có danh sách chờ; đề chưa cho biết sinh viên đã tham gia danh sách này hay chưa.

- Trạng thái chuyển nhóm có cần bị coi là thất bại chỉ vì hết chỗ không?
- Có được ghi nhận SV0248 đã đăng ký HP205-01 hay đã đủ 15 tín chỉ không?
- Cần theo dõi rủi ro nào của lộ trình học?

Đầu ra: bảng ba trạng thái chuyển nhóm / đăng ký lớp / tích lũy và danh sách việc phòng đào tạo cần theo dõi.

## Câu hỏi tự kiểm tra

1. Chuyển HP204 từ G-A sang G-C có chứng minh HP204 tương đương HP205 không? Vì sao?
2. Vì sao mã khóa tuyển sinh chưa đủ để chọn chính sách chuyển tiếp cho mọi sinh viên?
3. Khác nhau thế nào giữa tín chỉ đã đạt và tín chỉ được dùng vào một yêu cầu sau chuyển?
4. Vì sao kết quả từ nhiều lần đăng ký và nhiều lần thi không được cộng thẳng vào nhóm đích?
5. Một hồ sơ chuyển nhóm “đã duyệt” đã thay hồ sơ đang áp dụng chưa? Cần kiểm tra gì tại lúc có hiệu lực?
6. Quyết định công nhận chỉ ghi “3 tín chỉ tự chọn” có đủ để dùng làm tiên quyết của HP205 hay đáp ứng điều kiện HP205/HP206 không?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

Phương án ban đầu có G-N 3 và G-C 9, đồng thời thiếu điều kiện HP205/HP206. Chưa hoàn thành.

Đưa HP202 sang G-N sẽ tạo G-N 6 và G-C 6. Đây là điều chỉnh phân bổ, không sửa kết quả học tập. Hoàn thành HP205 hoặc HP206 với kết quả được phép tích lũy 3 tín chỉ sẽ đủ phần tự chọn, miễn là sinh viên đáp ứng điều kiện đăng ký của học phần được chọn.

### Bài 2

Tổng là 15 tín chỉ, có thể phân bổ G-N 6 và G-C 9. Tuy nhiên điều kiện phải có HP205 hoặc HP206 vẫn chưa đạt. Quyết định cho HPX vào G-C không cho phép thay điều kiện này.

Báo cáo cần tách “đủ mức tín chỉ từng nhóm” khỏi “chưa đủ điều kiện con của G-C”. Học thêm học phần thích hợp có thể tạo tín chỉ vượt tối thiểu; không vì vậy mà xóa kết quả HPX hoặc tự đổi nội dung quyết định công nhận.

### Bài 3

Căn cứ đánh giá đã đổi, nên phê duyệt dựa trên ảnh chụp cũ không chứng minh phương án mới còn đúng. Cần tính lại và xử lý lại phê duyệt theo tác động.

G-N có 6 tín chỉ; G-C chỉ còn HP203 với 3 tín chỉ. Nếu HP205 đạt thì G-C lên 6 và điều kiện con được đáp ứng, nhưng vẫn thiếu 3 tín chỉ G-C để đạt mức 9. Tổng lúc đó là 12, chưa đủ phần tự chọn.

### Bài 4

Chuyển nhóm vẫn có thể hợp lệ và đã áp dụng; hết chỗ là kết quả của luồng đăng ký lớp riêng. Chưa đủ căn cứ ghi SV0248 ở danh sách chờ chỉ vì cơ sở có cơ chế này; cần ghi nhận việc tham gia theo DKH-2026.1, không tự suy ra đăng ký được xác nhận hoặc kết quả tích lũy HP205.

| Luồng | Trạng thái theo dữ kiện đề | Lý do |
|---|---|---|
| Chuyển nhóm | P1 đã áp dụng | Các điều kiện chốt chuyển đã được đáp ứng, không bị hủy chỉ vì hết chỗ |
| Đăng ký HP205-01 | Chưa được xác nhận; chờ chỉ khi đã tham gia hợp lệ | Sức chứa phải được xét riêng, cơ chế chờ không tự tạo một chỗ học |
| Tích lũy phần tự chọn | Vẫn 12 tín chỉ, chưa hoàn thành | Chưa có kết quả HP205/HP206 có hiệu lực để bù 3 tín chỉ G-C và điều kiện con |

Cần theo dõi cơ hội vào lớp, lựa chọn HP206 nếu phù hợp, kế hoạch mở lớp và ảnh hưởng tới kỳ dự kiến hoàn thành. Mọi thay thế hoặc ưu tiên ngoài chính sách hiện hành phải được người có thẩm quyền quyết định.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** T1 chỉ cho phép dùng HP204 vào G-C; học phần này không thay điều kiện HP205/HP206. Ánh xạ nhóm không phải quyết định tương đương học phần.
2. **Còn phải xét hồ sơ chương trình thực tế và phạm vi quyết định.** Sinh viên có thể đã chuyển ngành, bảo lưu hoặc theo kế hoạch riêng; cùng năm tuyển sinh không chứng minh cùng căn cứ áp dụng.
3. **Đạt là thuộc tính của kết quả nguồn; được dùng phụ thuộc yêu cầu đích và chính sách.** Kết quả vẫn được giữ dù nằm ngoài danh mục hoặc là phần dư, nhưng không vì vậy mà đáp ứng một nhóm bất kỳ.
4. **Đăng ký, lần thi và kết quả tích lũy là các đối tượng khác nhau.** HV-K2024-1.0 chọn kết quả được phép tích lũy; học lại hay thi lại không tạo thêm nhiều bộ tín chỉ cho cùng học phần để dùng trùng.
5. **Chưa.** Đã duyệt có thể còn chờ thời điểm áp dụng. Khi chốt phải kiểm tra đúng đối tượng, mốc hiệu lực và phiên bản chương trình, ánh xạ, kết quả, chính sách; căn cứ đổi thì đánh giá lại thay vì áp dụng máy móc.
6. **Chưa đủ căn cứ.** Phải có phạm vi công nhận rõ cho tiên quyết hoặc điều kiện học phần tương ứng theo chính sách có hiệu lực. Không tự suy ra quyền đó từ việc được tính tổng tín chỉ tự chọn.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ ghi đúng cơ sở, ngành, khóa và chương trình đang áp dụng, không chỉ năm tuyển sinh.
- [ ] T1 có hiệu lực cho đúng danh sách sinh viên; hồ sơ đã có quyết định tốt nghiệp được loại khỏi phạm vi tình huống.
- [ ] Phân biệt rõ phụ lục chuyển nhóm với chuyển toàn bộ sang chương trình khóa mới.
- [ ] Bảng ánh xạ chỉ ra nhóm đích, phiên bản học phần và phạm vi đáp ứng điều kiện con của từng kết quả.
- [ ] Mỗi kết quả chỉ được phân bổ một lần trong phần tự chọn, không lấy lại kết quả đã dùng ở phần bắt buộc theo T1.
- [ ] Báo cáo tách mức thiếu từng nhóm với điều kiện con; không dùng tổng tín chỉ để bỏ qua cơ cấu hoặc cộng kép phần thiếu.
- [ ] Kết quả học lại được chọn theo HV-K2024-1.0; lần thi, phúc khảo chờ xử lý và công nhận chưa hiệu lực không bị tính trùng hoặc tính trước.
- [ ] Phương án chỉ được chốt khi đủ phê duyệt, xác nhận nhận thông tin và phiên bản căn cứ vẫn khớp lúc áp dụng.
- [ ] Thử đổi KQ-04 trước chốt và xác nhận bản P1 cũ bị dừng, tính lại trên 9 tín chỉ hợp lệ.
- [ ] Thử gửi lại yêu cầu chốt sau lỗi kết nối và xác nhận không tạo hai phiên bản có hiệu lực trùng nhau.
- [ ] Chuyển nhóm không tự tạo đăng ký lớp; tiên quyết, trùng lịch, suất cuối và danh sách chờ vẫn có kiểm tra riêng theo DKH-2026.1.
- [ ] Phân bổ cũ, lý do không dùng tín chỉ, người duyệt và mốc hiệu lực còn tra cứu được; hồ sơ chuyển không tự sửa điểm hay học phí.

## Kết luận

Chuyển nhóm tự chọn cần bảo toàn ba lớp thông tin: chương trình theo khóa đã được phê duyệt, kết quả học tập có nguồn gốc rõ ràng và quyết định phân bổ kết quả vào các yêu cầu cụ thể.

Một phương án tốt phải chỉ ra không những tổng tín chỉ mà cả cơ cấu còn thiếu, điều kiện chuyên sâu, phạm vi công nhận và khả năng hoàn thành trên các lớp thực tế. Mỗi kết luận phải truy được về cơ sở đào tạo, phiên bản chính sách và dữ liệu đã dùng khi xét.

## Tài liệu tham khảo

Các nguồn dưới đây dùng tra cứu khung quản lý đào tạo và nguyên tắc công nhận, không xác lập quy tắc G-N/G-C của CS-GD01. Khi triển khai phải đối chiếu văn bản áp dụng cho đúng khóa, văn bản sửa đổi liên quan và quy định đã ban hành của cơ sở; ECTS là tài liệu đối chiếu quốc tế, không thay thế quy chế Việt Nam.

1. [Bộ GD&ĐT, Thông tư 08/2021/TT-BGDĐT: Quy chế đào tạo trình độ đại học](https://vanban.chinhphu.vn/?docid=203159&pageid=27160). Tra cứu quy chế kèm theo về chương trình, kế hoạch học tập và công nhận kết quả học tập, chuyển đổi tín chỉ để xác định khung và trách nhiệm quy định chi tiết của cơ sở.
2. [Bộ GD&ĐT, Thông tư 17/2021/TT-BGDĐT: Chuẩn chương trình đào tạo; xây dựng, thẩm định và ban hành chương trình đào tạo các trình độ của giáo dục đại học](https://vanban.chinhphu.vn/?docid=203478&pageid=27160). Tra cứu yêu cầu đối với cấu trúc, nội dung và quy trình đánh giá, cải tiến chương trình trước khi phân tích một thay đổi nhóm tự chọn.
3. [European Commission, ECTS Users’ Guide 2015](https://education.ec.europa.eu/document/ects-users-guide-2015). Tra cứu các mục tích lũy, chuyển giao và công nhận tín chỉ, cùng tính minh bạch của yêu cầu chương trình; không quy đổi máy móc số tín chỉ ECTS thành tín chỉ trong tình huống.
