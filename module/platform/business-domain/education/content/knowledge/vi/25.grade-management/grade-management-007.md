# Điểm thiếu do chưa hoàn thành một thành phần

> **Trọng tâm bài học:** Phân tích một thành phần còn thiếu của đúng lần đăng ký, từ phân loại nguyên nhân đến quyết định bổ sung, chốt điểm và rà soát các nghiệp vụ phụ thuộc. **Nguyên tắc cốt lõi:** Không biến dữ liệu chưa biết thành điểm 0 hoặc kết quả đạt; chỉ giải quyết điểm thiếu theo bằng chứng và phiên bản chính sách có hiệu lực tại cơ sở đào tạo.

## Mục tiêu học tập

- Phân biệt chưa hoàn thành thành phần với điểm 0, vắng thi, chưa nhập điểm và đang phúc khảo.
- Xác định hồ sơ điểm thiếu thuộc học phần, lớp học phần, kỳ học, lần đăng ký và lần thi nào.
- Tính tổng kết khi đã đủ dữ kiện và kiểm chứng điều kiện được công bố kết quả chính thức.
- Mô tả quy trình bổ sung, hết hạn và sửa kết quả có bằng chứng, quyết định và lịch sử phiên bản.
- Kiểm chứng tác động đến tiên quyết, đăng ký lớp, học lại và công nhận tín chỉ theo chương trình của từng khóa.

## 1. Vấn đề nghiệp vụ cần giải quyết

Trong quản lý điểm, một người học có thể đã hoàn thành phần lớn học phần nhưng vẫn chưa có kết quả của một thành phần bắt buộc: bài thực hành, đồ án, báo cáo thực tập hoặc bài thi cuối kỳ. Khi đó, cơ sở đào tạo cần biết **thiếu việc học cần làm, thiếu quyết định học vụ hay chỉ thiếu dữ liệu điểm** trước khi chốt kết quả.

Nếu hệ thống tự thay chỗ trống bằng điểm 0, người được phép nộp bổ sung có thể bị đánh trượt sai. Nếu hệ thống bỏ thành phần còn thiếu rồi chia lại trọng số, người học có thể được công nhận đạt trước khi hoàn thành nghĩa vụ. Nếu cứ treo điểm vô thời hạn, kết quả xét tiên quyết, học phí học lại và xét tốt nghiệp sẽ không đáng tin cậy.

Bài học tập trung vào cách phân tích điểm thiếu theo từng lần đăng ký học phần: nhận diện nguyên nhân, xác định chính sách áp dụng, quản lý thời hạn hoàn thành, chốt kết quả và kiểm soát tác động sang các nghiệp vụ đào tạo khác. Các quy tắc và mã trạng thái dưới đây là mô hình minh họa, không phải quy định chung cho mọi trường.

## 2. Đơn vị quản lý: thiếu điểm của lần đăng ký nào?

### 2.1. Các khái niệm không được gộp

| Khái niệm | Ý nghĩa trong bài toán | Ví dụ |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục và chương trình đào tạo | CSLT, 3 tín chỉ |
| Lớp học phần | Một lần tổ chức giảng dạy học phần, có lịch, giảng viên, chỉ tiêu và kế hoạch đánh giá | CSLT-2027-02 |
| Kỳ học | Khoảng thời gian đào tạo chứa lần tổ chức lớp | HK2-2026-2027 |
| Lần đăng ký | Quan hệ một người học tham gia một lớp học phần ở một kỳ học | DK-041 của SV-01 |
| Thành phần đánh giá | Nghĩa vụ đánh giá theo đề cương/kế hoạch áp dụng cho lần đăng ký | Chuyên cần, thực hành, cuối kỳ |
| Lần thi | Một lần người học dự thi của một thành phần thi | THI-01, thi bổ sung THI-02 |
| Kết quả học phần | Kết quả tổng hợp của một lần đăng ký, có phiên bản và trạng thái công bố | DK-041 đang thiếu thực hành |

Điểm thiếu gắn với **lần đăng ký và thành phần đánh giá cụ thể**. Không gắn một cờ chung “CSLT thiếu điểm” vào danh mục học phần, vì cùng học phần có hàng trăm người học với tình trạng khác nhau.

Một lần đăng ký có thể chứa nhiều lần thi khi chính sách cho phép thi bổ sung hoặc thi lại. Ngược lại, học lại ở kỳ sau thường tạo lần đăng ký mới. Không được lấy điểm thực hành của lần đăng ký cũ ghép vào lần đăng ký mới chỉ vì trùng mã học phần, trừ khi có quy tắc bảo lưu thành phần được phê duyệt và lưu rõ nguồn.

### 2.2. Hai trục trạng thái cần theo dõi riêng

Nên tách:

1. **Tình trạng hoàn thành nghĩa vụ:** chưa đến hạn, đã hoàn thành, chưa hoàn thành, được miễn hợp lệ.
2. **Tình trạng dữ liệu/kết quả:** chưa nhập, đã nhập, chờ duyệt, đã công bố, đang xem xét sửa.

Ví dụ, sinh viên đã nộp báo cáo đúng hạn nhưng giảng viên chưa nhập điểm. Nghĩa vụ có thể đã hoàn thành, còn dữ liệu điểm đang chờ xử lý. Trường hợp này khác với sinh viên chưa nộp báo cáo và đang được gia hạn.

“Chưa có điểm” vì vậy chỉ là dấu hiệu để phân loại, chưa đủ để kết luận sinh viên chưa hoàn thành hoặc không đạt.

## 3. Phân loại nguyên nhân trước khi chọn cách xử lý

| Tình huống | Bằng chứng cần kiểm tra | Hướng xử lý nghiệp vụ |
|---|---|---|
| Thành phần chưa đến lịch đánh giá | Lịch và kế hoạch đánh giá của lớp | Hiển thị chưa đánh giá; chưa mở hồ sơ điểm thiếu chính thức |
| Đã hoàn thành nhưng chưa nhập điểm | Bài nộp, biên bản, phiếu chấm, nhật ký nhập | Yêu cầu hoàn tất dữ liệu; không quy lỗi chưa hoàn thành cho người học |
| Chưa hoàn thành nhưng có quyết định cho bổ sung | Quyết định, lý do, thành phần, thời hạn | Theo dõi điểm thiếu được chấp thuận theo chính sách |
| Không hoàn thành, không có chấp thuận | Điểm danh, tình trạng nộp bài, quyết định xử lý | Áp dụng quy tắc vắng/không nộp; không tự cấp quyền bổ sung |
| Đã có điểm 0 hợp lệ | Phiếu chấm hoặc quyết định cho điểm 0 | Xử lý như điểm số thực, không coi là dữ liệu thiếu |
| Điểm đã có nhưng đang phúc khảo | Hồ sơ phúc khảo và trạng thái xét lại | Theo dõi tranh chấp kết quả; không xóa điểm cũ thành ô trống |
| Đã nộp, bị lỗi đồng bộ hoặc sai ánh xạ | Mã lần đăng ký, mã thành phần, nhật ký tích hợp | Sửa dữ liệu có kiểm chứng; tránh mở nhầm hồ sơ học vụ |
| Đang chờ xử lý vi phạm | Hồ sơ và quyết định của đơn vị có thẩm quyền | Dùng trạng thái chờ quyết định phù hợp; không giả định là được gia hạn |

Mã “I”, “chưa hoàn thành” hay “điểm treo” chỉ được dùng theo định nghĩa của cơ sở đào tạo. Một số trường có thể không dùng mã I. Báo cáo cần diễn giải ý nghĩa và chính sách đi kèm, thay vì mặc định mọi ô trống đều mang cùng ý nghĩa.

## 4. Bộ chính sách minh họa có phạm vi rõ ràng

Các tình huống sau sử dụng **Cơ sở đào tạo An Hòa, tên giả định**. Toàn bộ mã, thời điểm và quy tắc trong bảng chỉ phục vụ học tập.

| Nội dung | Quy tắc của ví dụ |
|---|---|
| Cơ sở và quy chế | An Hòa, QLDT-AH-2026.1, hiệu lực từ 01/09/2026 |
| Chương trình áp dụng | CT-CNTT-K2026-v1, cho khóa tuyển sinh 2026 |
| Học phần | CSLT, 3 tín chỉ |
| Lớp và kỳ | CSLT-2027-02, HK2-2026-2027 |
| Kế hoạch đánh giá | DG-CSLT-2027-02-v1: chuyên cần 10%, thực hành 30%, cuối kỳ 60% |
| Điều kiện đạt | Đủ thành phần bắt buộc, tổng kết từ 5,0/10 và điểm cuối kỳ từ 3,0/10 |
| Làm tròn | Tính đủ các thành phần rồi làm tròn tổng kết đến một chữ số thập phân, quy tắc nửa lên |
| Phạm vi điểm thiếu | Cho phép ghi nhận I khi có quyết định bổ sung thành phần được nêu đích danh |
| Hạn hoàn thành thực hành | 17:00 ngày 20/06/2027, giờ Việt Nam |
| Hạn nhập và duyệt điểm bổ sung | 17:00 ngày 23/06/2027 |
| Rà soát quá hạn | Từ 09:00 ngày 24/06/2027; phải kiểm tra bằng chứng hoàn thành, gia hạn và hồ sơ đang chờ |
| Không hoàn thành đúng hạn | Sau xác nhận của người có thẩm quyền, thành phần thiếu được ghi 0 theo quy chế ví dụ rồi tính kết quả |
| Tính điểm trung bình | Kết quả I chưa phải điểm cuối cùng và chưa tham gia tính điểm trung bình; báo cáo phải thể hiện tín chỉ đang chờ |
| Tiên quyết | LTNC trong CT-CNTT-K2026-v1 yêu cầu CSLT có kết quả đạt đã chốt; I chưa đáp ứng |
| Học lại | Tạo lần đăng ký mới; ví dụ này không tự động bảo lưu thành phần |

Không suy ra chính sách áp dụng chỉ từ năm hiện tại hay từ lớp học phần. Sinh viên khóa khác học chung lớp có thể theo chương trình khác. Khi tiếp nhận hồ sơ phải xác định cơ sở, chương trình của khóa, phiên bản quy chế học vụ và kế hoạch đánh giá có hiệu lực cho lần đăng ký.

Nếu quy chế thay đổi giữa thời gian treo điểm, cần có quyết định chuyển tiếp chỉ rõ hồ sơ nào áp dụng bản mới. Không được thay phiên bản chính sách trong hồ sơ cũ chỉ vì một bảng cấu hình chung vừa được cập nhật.

## 5. Tính điểm khi một thành phần còn thiếu

### 5.1. Không tính một kết quả chính thức từ dữ liệu chưa đủ

Với bộ chính sách minh họa:

```text
Tổng kết = 0,10 × Chuyên cần
         + 0,30 × Thực hành
         + 0,60 × Cuối kỳ

Chỉ chốt đạt/không đạt khi:
- Đã giải quyết mọi thành phần bắt buộc;
- Các điểm hoặc quyết định xử lý đã được duyệt;
- Điều kiện điểm cuối kỳ đã được kiểm tra;
- Không còn chặn chốt kết quả theo chính sách áp dụng.
```

SV-01 thuộc lần đăng ký DK-041 có:

- Chuyên cần: 8,0.
- Thực hành: chưa hoàn thành, đã được duyệt bổ sung.
- Cuối kỳ: 6,0.

Phần đóng góp đã biết là:

```text
0,10 × 8,0 + 0,60 × 6,0 = 4,4
```

**4,4 là phần điểm đóng góp đã biết, không phải tổng kết chính thức.** Không hiển thị 4,4 như một kết quả không đạt; cũng không tính 4,4 / 0,70 để cho ra tổng kết tạm rồi công nhận đạt.

Nếu cơ sở muốn hiển thị ước tính, màn hình phải ghi rõ chưa chính thức và không dùng nó để xét tiên quyết, xếp loại hay công nhận tín chỉ.

Khi thực hành được chấm 7,0 và duyệt hợp lệ:

```text
0,10 × 8,0 + 0,30 × 7,0 + 0,60 × 6,0 = 6,5
```

Lần đăng ký có thể chốt đạt 6,5 vì đã đủ thành phần và điểm cuối kỳ 6,0 đáp ứng mức tối thiểu 3,0. Kết quả vẫn cần qua bước duyệt/công bố của cơ sở; một dòng nhập điểm chưa tự nó là kết quả chính thức.

### 5.2. Điểm số và trạng thái phải là hai dữ kiện riêng

Một biểu diễn nghiệp vụ có thể là:

```text
registrationId: DK-041
componentCode: THUC_HANH
completionState: INCOMPLETE_APPROVED
score: null
incompleteCaseId: HS-I-041
policyVersion: QLDT-AH-2026.1
```

Khi có điểm 0 thực sự:

```text
completionState: RESOLVED_BY_APPROVED_DECISION
score: 0.0
decisionId: QD-QUAHAN-041
```

Đây là ví dụ dữ liệu, không phải yêu cầu chọn một thiết kế kỹ thuật cụ thể. Ý nghĩa cần giữ là:

- Không dùng 0 để biểu diễn chưa biết.
- Không dùng số âm hoặc một con số ngoài thang điểm để biểu diễn I.
- Điểm 0 do chấm bài và điểm 0 do quyết định quá hạn cần phân biệt được nguồn.
- Miễn đánh giá không đồng nghĩa điểm 0 hoặc điểm 10. Phải biết cách xử lý trọng số theo kế hoạch được duyệt.
- Nếu có nhiều lần thi, điểm thành phần lấy theo quy tắc được chỉ định, không mặc định lấy lần cao nhất hoặc lần mới nhất.

## 6. Hồ sơ điểm thiếu cần giữ những thông tin gì?

| Nhóm thông tin | Dữ liệu cần có | Lý do nghiệp vụ |
|---|---|---|
| Định danh đào tạo | Người học, lần đăng ký, học phần, lớp học phần, kỳ học | Không nhập nhầm điểm giữa lần học cũ và mới |
| Căn cứ chương trình | Khóa, chương trình và phiên bản áp dụng | Kiểm tra điều kiện tiên quyết và tín chỉ đúng đối tượng |
| Căn cứ đánh giá | Phiên bản đề cương/kế hoạch, thành phần thiếu, trọng số | Không tính lại bằng trọng số của lớp kỳ sau |
| Phân loại thiếu | Lý do, tình trạng hoàn thành, tình trạng dữ liệu | Chọn đúng luồng học vụ hoặc sửa dữ liệu |
| Quyền bổ sung | Quyết định, người duyệt, ngày hiệu lực, nghĩa vụ được bổ sung | Chứng minh đây là điểm thiếu hợp lệ |
| Thời hạn | Hạn hoàn thành, hạn nhập/chốt, múi giờ, lịch sử gia hạn | Không nhầm nộp muộn với nhập điểm muộn |
| Bằng chứng | Thời điểm nộp/dự thi, phiếu chấm, mã lần thi nếu có | Đối chiếu việc hoàn thành thực tế |
| Kết quả | Điểm thành phần, tổng kết, điều kiện đạt, phiên bản kết quả | Theo dõi quá trình từ I sang kết quả cuối cùng |
| Kiểm soát | Người thao tác, người duyệt, thời điểm, lý do đổi | Truy vết và giải quyết khiếu nại |
| Liên quan | Phúc khảo, sửa điểm, công nhận tín chỉ hoặc quyết định khác | Tránh hai quy trình đồng thời kết luận trái nhau |

Chỉ thu thập chứng từ cần thiết. Nếu lý do liên quan sức khỏe, dữ liệu vận hành phổ thông chỉ cần trạng thái quyết định và tham chiếu chứng từ theo phân quyền; không đưa chi tiết sức khỏe lên bảng điểm hoặc danh sách lớp.

Một hồ sơ có thể chứa nhiều thành phần còn thiếu. Khi một thành phần đã được giải quyết, các thành phần khác vẫn giữ trạng thái riêng. Không đóng toàn bộ hồ sơ chỉ vì vừa nhập được một điểm.

## 7. Luồng nghiệp vụ từ phát hiện đến chốt kết quả

### Bước 1: Phát hiện và đối chiếu

Danh sách chưa đủ điểm được lập theo danh sách đăng ký học phần có hiệu lực và kế hoạch đánh giá của từng đối tượng. Cần loại trừ đúng các trường hợp hủy đăng ký, miễn thành phần hoặc chuyển lớp đã có quyết định.

Giảng viên hoặc bộ phận học vụ xác nhận đây là chưa hoàn thành, chưa chấm hay lỗi nhập. Nếu chỉ lỗi nhập, chuyển luồng sửa dữ liệu và giữ bằng chứng đã hoàn thành; không yêu cầu sinh viên xin gia hạn lại.

### Bước 2: Xác định quyền hoàn thành bổ sung

Đối với trường hợp chưa hoàn thành, kiểm tra:

- Thành phần có được bổ sung theo quy chế và kế hoạch áp dụng không?
- Người học có quyết định chấp thuận chưa, hay mới chỉ nộp đơn?
- Thời hạn và phạm vi chấp thuận là gì?
- Có cần tổ chức buổi thực hành, giao bài thay thế hoặc bố trí lần thi riêng?
- Cách chấm, giới hạn điểm nếu có và phí nếu có được quy định ở đâu?

Đơn đã gửi không đồng nghĩa quyền bổ sung đã được duyệt. Trong khi chờ xét đơn, hệ thống phải thể hiện đang chờ quyết định, không tự công nhận I có quyền bổ sung.

### Bước 3: Công bố tình trạng và nghĩa vụ còn lại

Thông báo cho người học cần nêu thành phần thiếu, việc phải làm, hạn hoàn thành, nơi nộp hoặc lịch dự đánh giá, người liên hệ và hậu quả quá hạn theo chính sách cụ thể.

Bảng điểm có thể hiển thị “I: chưa hoàn thành thực hành, hạn 20/06/2027” nếu quy định cho phép. Điểm các thành phần đã có vẫn được giữ; ô tổng kết không được hiển thị như kết quả đã chốt.

### Bước 4: Tiếp nhận hoàn thành và đánh giá

Ghi nhận hai thời điểm riêng:

- Thời điểm người học hoàn thành nghĩa vụ.
- Thời điểm nhà trường nhập, duyệt hoặc công bố điểm.

Nếu sinh viên nộp lúc 16:30 ngày 20/06 nhưng giảng viên nhập ngày 22/06, đây không phải nộp muộn theo bộ chính sách minh họa. Nếu bài nộp lúc 18:00 ngày 20/06, việc nhập sớm ngày 21/06 cũng không tự biến thành nộp đúng hạn.

Điểm vừa nhập phải khớp đúng lần đăng ký, thành phần và hồ sơ bổ sung. Với thi bổ sung, ghi thêm mã lần thi và quan hệ với nghĩa vụ thi còn thiếu.

### Bước 5: Kiểm tra, duyệt và công bố lại kết quả

Trước khi đóng hồ sơ:

1. Xác nhận mọi thành phần bắt buộc đã có điểm hoặc quyết định xử lý hợp lệ.
2. Tính tổng kết theo phiên bản đánh giá đã chốt cho lần đăng ký.
3. Kiểm tra điều kiện đạt độc lập với phép cộng trọng số.
4. Duyệt phiên bản kết quả mới.
5. Công bố và thông báo cho người học.
6. Đánh giá lại các nghiệp vụ phụ thuộc khi đủ thẩm quyền.

Nếu còn một thành phần khác chưa giải quyết, chỉ đóng mục thành phần vừa hoàn tất, không chuyển cả học phần sang đã hoàn thành.

### Bước 6: Rà soát hết hạn

Quá hạn là điều kiện mở rà soát, không phải bằng chứng đầy đủ để tự cho điểm 0. Cần kiểm tra quyết định gia hạn, bằng chứng nộp đúng hạn chưa được xử lý, lỗi dữ liệu và hồ sơ khiếu nại liên quan.

Trong chính sách minh họa, chỉ sau rà soát và quyết định được duyệt mới chuyển thành phần chưa hoàn thành sang 0. Quyết định phải ghi phiên bản chính sách, dữ liệu đã đối chiếu và lý do. Nếu cơ sở khác quy định hủy kết quả, không đủ điều kiện thi hoặc một cách xử lý khác, phải mô hình hóa đúng quyết định đó.

## 8. Vòng đời kết quả và các chuyển trạng thái có điều kiện

```mermaid
stateDiagram-v2
    [*] --> ChoPhanLoai
    ChoPhanLoai --> ChoDuLieu: Da hoan thanh, chua co diem
    ChoPhanLoai --> ChoQuyetDinh: Chua hoan thanh
    ChoQuyetDinh --> ThieuDuocDuyet: Chap thuan bo sung
    ChoQuyetDinh --> ChoXuLy: Khong duoc chap thuan
    ThieuDuocDuyet --> ChoChamDuyet: Co bang chung hoan thanh
    ThieuDuocDuyet --> RaSoatQuaHan: Den moc ra soat
    RaSoatQuaHan --> ThieuDuocDuyet: Gia han duoc duyet
    RaSoatQuaHan --> ChoChamDuyet: Xac nhan da hoan thanh dung han
    RaSoatQuaHan --> ChoXuLy: Khong hoan thanh, khong gia han
    ChoDuLieu --> ChoChamDuyet: Nhap du lieu da doi chieu
    ChoXuLy --> ChoChamDuyet: Co quyet dinh xu ly
    ChoChamDuyet --> DaChot: Du thanh phan va duoc duyet
    DaChot --> XemXetSua: Phuc khao hoac sua sai duoc tiep nhan
    XemXetSua --> DaChot: Cong bo ket qua xu ly
```

Sơ đồ là vòng đời của **kết quả lần đăng ký**, không thay thế vòng đời hồ sơ phúc khảo, lần thi hoặc bài nộp. Khi tính lại kết quả, lịch sử I và các quyết định trước đó vẫn tồn tại.

Các chặn chuyển trạng thái quan trọng:

- Chưa có quyết định bổ sung thì không vào “thiếu được duyệt”.
- Chưa đủ tất cả thành phần thì không vào “đã chốt”.
- Chưa duyệt quyết định quá hạn thì không áp dụng hậu quả vào bảng điểm chính thức.
- Đang có hồ sơ tác động đến kết quả thì xử lý theo chính sách về chốt/tạm giữ, không xóa dữ kiện để làm sạch màn hình.
- Hồ sơ đã chốt chỉ được sửa qua quy trình sửa kết quả có thẩm quyền, không chỉnh trực tiếp như điểm nháp.

## 9. Thời hạn, xử lý đồng thời và truy vết

### 9.1. Nộp đúng hạn nhưng nhập điểm trễ

Lúc rà soát quá hạn, nếu đã có bằng chứng hoàn thành đúng hạn nhưng điểm chưa được duyệt, hồ sơ phải ở trạng thái chờ đánh giá hoặc chờ dữ liệu. Báo cáo vận hành có thể nêu “quá hạn nhập điểm” của đơn vị xử lý, không ghi “sinh viên không hoàn thành”.

Nếu bằng chứng đang chờ xác minh, không vội khẳng định đã hoàn thành hay không hoàn thành. Cần trạng thái chờ xác minh, người chịu trách nhiệm và hạn xử lý riêng để tránh treo vô thời hạn.

### 9.2. Gia hạn và chốt quá hạn xảy ra gần nhau

Giả sử cán bộ đang duyệt gia hạn trong khi tác vụ rà soát chuẩn bị tạo quyết định quá hạn. Yêu cầu nghiệp vụ là chỉ một kết luận có hiệu lực tại một phiên bản hồ sơ.

Trước khi áp dụng quyết định, hệ thống phải kiểm tra lại trạng thái, phiên bản và quyết định gia hạn mới nhất. Kết quả rà soát cũ không được ghi đè gia hạn vừa được duyệt. Khi có xung đột, chuyển người có trách nhiệm xử lý và giữ cả hai dấu vết.

### 9.3. Nhận lại cùng một điểm bổ sung

Phiếu chấm hoặc thông điệp tích hợp có thể được gửi lại. Cùng một nguồn điểm không được tạo hai lần hoàn thành, hai phiên bản công bố hoặc hai khoản phí. Cần nhận biết nguồn và lần xử lý đã có. Sửa một phiếu chấm phải có phiên bản sửa và lý do, không giả làm một sự kiện hoàn thành mới.

### 9.4. Chốt rồi mới phát hiện bằng chứng bị bỏ sót

Nếu đã có quyết định quá hạn nhưng sau đó xác minh bài đã nộp đúng hạn, phải mở quy trình sửa sai, ghi quyết định thay thế và công bố kết quả mới. Không xóa quyết định cũ hoặc sửa lùi thời gian thao tác.

Cần phân biệt ngày hiệu lực của quyết định sửa với ngày hệ thống nhận quyết định. Bảng điểm và các đơn vị sử dụng kết quả phải biết phiên bản nào đã bị thay thế.

## 10. Tác động đến các nghiệp vụ đào tạo khác

### 10.1. Tiên quyết và đăng ký học phần kế tiếp

Trong CT-CNTT-K2026-v1, LTNC yêu cầu CSLT đạt đã chốt. Vì thế SV-01 còn I không được hệ thống mặc định xem là đạt, dù phần điểm đã biết có vẻ đủ cao.

Khi I được giải quyết thành 6,5 đạt, hệ thống có thể đánh giá lại điều kiện tiên quyết. Điều đó không đồng nghĩa tự động xác nhận đăng ký LTNC. Vẫn cần kiểm tra kỳ học, giới hạn tín chỉ, lịch học, lịch đánh giá bổ sung liên quan và chỗ trống của lớp theo chính sách đăng ký.

Nếu một cơ sở cho phép đăng ký có điều kiện, phải có quy tắc riêng về hạn bổ sung kết quả, cách giữ/không giữ chỗ, học phí và xử lý khi không đạt. Không suy ra quyền đăng ký có điều kiện từ trạng thái I.

### 10.2. Tranh suất cuối và danh sách chờ

Giả sử lớp LTNC chỉ còn một suất. Theo quy tắc đăng ký của ví dụ, chỉ yêu cầu đã đạt tiên quyết mới được xác nhận; danh sách chờ không giữ chỗ.

- SV-01 còn I tại thời điểm yêu cầu nên chưa đủ điều kiện xác nhận.
- SV-02 đã đạt CSLT và hoàn tất các kiểm tra khác có thể nhận suất cuối.
- Khi SV-01 có kết quả đạt sau đó, không thu hồi suất của SV-02 chỉ vì điểm của SV-01 vừa được bổ sung.
- SV-01 có thể tham gia danh sách chờ nếu quy chế cho phép. Khi có chỗ, phải kiểm tra lại điều kiện và lịch tại thời điểm chuyển từ chờ sang xác nhận.

Nếu hai người cùng đủ điều kiện tranh suất cuối, việc đánh giá điều kiện và cấp suất phải bảo đảm không xác nhận vượt chỉ tiêu. Một sự kiện cập nhật điểm không được tự cấp suất ngoài quy trình đăng ký.

### 10.3. Trùng lịch và lần thi bổ sung

Thi bổ sung có thể tạo một lần thi mới thuộc cùng lần đăng ký, không tạo một lần học lại. Lịch đánh giá bổ sung cần được đối chiếu với lịch đang có theo phạm vi kiểm tra xung đột của cơ sở.

Quyết định cho phép hoàn thành bổ sung không phải quyết định cho phép trùng lịch. Nếu bài thực hành bổ sung cần có mặt tại phòng máy, không coi nó chỉ là một hạn nộp trực tuyến để bỏ qua kiểm tra lịch.

### 10.4. Học lại và học phí

Khi hồ sơ I chưa giải quyết, yêu cầu học lại phải được kiểm tra theo chính sách cụ thể. Không tự chuyển một người còn I sang học lại hoặc thu phí học lại chỉ vì đến kỳ mới.

Nếu kết quả cuối cùng không đạt và người học đăng ký lại, tạo lần đăng ký mới. Việc bảo lưu điểm thành phần hoặc miễn phần học cần một quy tắc/quyết định riêng. Trong bộ chính sách minh họa, không tự động bảo lưu.

Phí học bổ sung, thi bổ sung hay học lại có thể khác nhau hoặc không phát sinh. Trạng thái I không đủ làm căn cứ sinh khoản thu. Mỗi khoản phải gắn biểu phí, dịch vụ/hoạt động và lần đăng ký hoặc lần thi đúng đối tượng; sửa điểm không được tạo thu phí lặp.

### 10.5. Phúc khảo

Phúc khảo xem xét một kết quả đã được đánh giá; hoàn thành bổ sung tạo dữ kiện đánh giá còn thiếu. Hai việc có thể cùng tồn tại ở các thành phần khác nhau.

Ví dụ, người học đang phúc khảo điểm cuối kỳ 6,0 trong khi thực hành còn I. Không được xóa điểm cuối kỳ, đóng hồ sơ phúc khảo hoặc giải quyết I chỉ vì hồ sơ kia đổi trạng thái. Kết quả tổng hợp chỉ chốt theo điều kiện của cả hai quy trình và chính sách tạm giữ/công bố đang áp dụng.

Nếu phúc khảo đổi điểm cuối kỳ sau khi học phần đã chốt, cần tính lại, duyệt phiên bản kết quả mới và rà soát tác động đến những quyết định dựa trên phiên bản cũ.

### 10.6. Công nhận tín chỉ và xét tốt nghiệp

Quyết định công nhận tín chỉ từ kết quả học trước không phải một điểm thực hành để điền vào ô trống. Cần ánh xạ học phần tương đương theo chương trình của khóa, kiểm tra phạm vi công nhận và xử lý quan hệ với lần đăng ký đang còn I bằng quyết định phù hợp.

Không mặc định vừa giữ nguyên lần đăng ký chưa hoàn thành vừa cộng thêm tín chỉ công nhận cho cùng yêu cầu chương trình. Nếu chính sách chưa nói cách xử lý trường hợp giao nhau, đó là điểm cần được cơ sở quyết định trước khi áp dụng.

Theo chính sách minh họa, I chưa tạo tín chỉ tích lũy của lần đăng ký đó. Khi xét tốt nghiệp, phải thấy rõ yêu cầu nào chưa được đáp ứng và hồ sơ nào đang chờ; không coi ô tổng kết trống là không cần học. Khi có kết quả mới, mở lại việc xét theo thẩm quyền và hạn xét của cơ sở, không tự hồi tố mọi quyết định đã ban hành.

## 11. Hiển thị và báo cáo để không gây hiểu nhầm

### Với người học

Hiển thị đúng lần đăng ký, thành phần thiếu, lý do ở mức được phép công khai, trạng thái quyết định, hạn hoàn thành và hướng dẫn tiếp theo. Phân biệt “chưa nộp”, “đã nộp, chờ chấm” và “đã có điểm, chờ công bố”.

Nếu có điểm tạm hoặc phần điểm đã biết, đặt nhãn rõ ràng. Không dùng màu đỏ “không đạt” cho mọi hồ sơ I.

### Với giảng viên và học vụ

Danh sách xử lý cần phân nhóm:

- Chưa có quyết định bổ sung.
- Được duyệt nhưng chưa hoàn thành.
- Đã hoàn thành đúng hạn, chờ chấm/nhập.
- Có xung đột hoặc bằng chứng cần xác minh.
- Đến hạn rà soát nhưng chưa có quyết định.
- Đã chốt, đang có yêu cầu sửa/phúc khảo.

Các mốc hạn của người học và mốc xử lý của nhà trường cần nằm ở cột riêng. Quyền xem chứng từ nhạy cảm phải tách khỏi quyền xem điểm.

### Với bảng điểm và đơn vị sử dụng kết quả

Một bản xuất cần có trạng thái chính thức, thời điểm chốt và phiên bản kết quả. Không xuất I thành 0 để phần mềm nhận dễ hơn. Nếu hệ thống nhận không hỗ trợ I, cần thỏa thuận mã trạng thái hoặc từ chối xuất dòng chưa chốt, không làm mất nghĩa.

Khi tính tỷ lệ đạt, phải nêu mẫu số có gồm các hồ sơ chưa có kết quả cuối cùng hay không. Báo cáo tồn điểm thiếu nên phân biệt số người học, số lần đăng ký và số thành phần thiếu; ba đại lượng không thể thay nhau.

Ví dụ, 12 người có 15 lần đăng ký còn thiếu tổng cộng 19 thành phần không có nghĩa có 19 người chưa hoàn thành.

## 12. Tiêu chí chấp nhận nghiệp vụ

| Mã | Tình huống kiểm chứng | Kết quả mong đợi |
|---|---|---|
| I-01 | Điểm thực hành trống, chưa rõ nguyên nhân | Yêu cầu phân loại; không tự tạo 0 hoặc quyền bổ sung |
| I-02 | Thực hành có điểm 0 được duyệt | Giữ điểm 0 và nguồn; không chuyển thành I |
| I-03 | DK-041 có 8,0 chuyên cần, 6,0 cuối kỳ, thực hành I | Không chốt tổng kết 4,4; không phân bổ lại trọng số |
| I-04 | DK-041 được duyệt thực hành 7,0 | Tính 6,5; kiểm tra điều kiện đạt; duyệt rồi công bố |
| I-05 | Nộp 16:30 ngày 20/06, nhập ngày 22/06 | Xác định nộp đúng hạn; không xử lý người học như quá hạn |
| I-06 | Quá hạn nhập điểm nhưng đã có bằng chứng hoàn thành | Đưa vào hàng chờ xử lý dữ liệu/đánh giá, không kết luận chưa hoàn thành |
| I-07 | Hết hạn, chưa hoàn thành, không gia hạn | Rà soát và duyệt quyết định trước khi áp dụng 0 theo quy chế ví dụ |
| I-08 | Có gia hạn được duyệt sau khi danh sách quá hạn được lập nhưng trước khi áp dụng | Kiểm tra lại phiên bản; không áp dụng kết luận quá hạn cũ |
| I-09 | Gửi lại cùng phiếu chấm bổ sung | Không nhân đôi kết quả, hồ sơ hoàn thành hoặc khoản phí |
| I-10 | Có hai lần đăng ký cùng học phần | Điểm bổ sung chỉ cập nhật đúng lần đăng ký nguồn |
| I-11 | Có lần thi bổ sung trong cùng đăng ký | Giữ lịch sử lần thi, áp dụng đúng quy tắc chọn điểm thành phần |
| I-12 | Còn một trong hai thành phần thiếu | Không đóng học phần chỉ vì một thành phần đã có điểm |
| I-13 | I được giải quyết khi lớp kế tiếp đã hết chỗ | Đánh giá lại điều kiện; không cấp thêm suất hoặc chiếm suất đã xác nhận |
| I-14 | Có buổi bổ sung trùng lịch học khác | Đưa vào xử lý xung đột; không coi quyền bổ sung là quyền trùng lịch |
| I-15 | Có phúc khảo cuối kỳ và I thực hành | Giữ hai luồng riêng, xác định rõ điều kiện được chốt tổng hợp |
| I-16 | Có quyết định công nhận tín chỉ trùng yêu cầu đang có I | Kiểm tra chương trình và quyết định xử lý lần đăng ký; không cộng tín chỉ hai lần |
| I-17 | Chính sách chung đổi sang phiên bản mới | Hồ sơ giữ căn cứ cũ, trừ khi có quy định chuyển tiếp được xác định |
| I-18 | Bản xuất gửi hệ thống khác không hỗ trợ I | Không tự đổi thành 0; xử lý giao diện dữ liệu mà không đổi nghĩa học vụ |

Các tiêu chí này là điểm khởi đầu để kiểm chứng tại cơ sở cụ thể. Trước khi dùng triển khai, phải thay mã chính sách minh họa bằng các văn bản, phiên bản và quyết định có hiệu lực của cơ sở đó.

## Sản phẩm mẫu: hồ sơ DK-041 từ I đến kết quả đã chốt

### Bối cảnh và đầu vào

SV-01 thuộc CT-CNTT-K2026-v1, đăng ký CSLT-2027-02 trong HK2-2026-2027 với mã DK-041. Áp dụng QLDT-AH-2026.1 và DG-CSLT-2027-02-v1 tại An Hòa: chuyên cần 8,0, cuối kỳ 6,0 đã được duyệt; thực hành còn I trong hồ sơ HS-I-041 và đã có quyết định cho bổ sung đến 17:00 ngày 20/06/2027. Ca này không có hồ sơ phúc khảo hoặc quyết định tạm giữ khác.

SV-01 nộp bài lúc 16:30 ngày 20/06/2027, được chấm thực hành 7,0; giảng viên nhập ngày 22/06. Điểm bổ sung và kết quả tổng hợp được người có thẩm quyền duyệt trước hạn 17:00 ngày 23/06/2027. Đây là một ca độc lập, không lấy dữ liệu từ các bài thực hành bên dưới.

### Sản phẩm đầu ra: quyết định và kết quả có thể nghiệm thu

| Bước / tình huống | Bằng chứng hoặc điều kiện phải có | Kết quả nghiệp vụ |
|---|---|---|
| Phân loại hồ sơ ban đầu | DK-041, thành phần thực hành, quyết định bổ sung và căn cứ chương trình đúng đối tượng | Ghi I được duyệt; giữ nguyên 8,0 và 6,0; chưa công bố đạt/không đạt |
| Tiếp nhận bài bổ sung | Bằng chứng nộp 16:30 ngày 20/06 gắn đúng HS-I-041 | Ghi nghĩa vụ đã hoàn thành đúng hạn, chờ chấm/duyệt; không coi ngày nhập 22/06 là ngày nộp |
| Duyệt điểm thực hành | Phiếu chấm 7,0 đúng thành phần và lần đăng ký, người duyệt hợp lệ | Điểm thực hành được dùng để tổng hợp; lưu nguồn và thời điểm duyệt |
| Chốt và công bố | Đủ thành phần; không còn chặn; tổng kết 0,10 × 8,0 + 0,30 × 7,0 + 0,60 × 6,0 = 6,5; cuối kỳ 6,0 ≥ 3,0 | Công bố DK-041 đạt 6,5, ghi thời điểm và phiên bản kết quả mới; đóng mục thiếu thực hành trong HS-I-041 |
| Rà soát phụ thuộc | Kết quả đạt đã chốt, chương trình CT-CNTT-K2026-v1 | CSLT đáp ứng tiên quyết LTNC; yêu cầu đăng ký LTNC vẫn qua kiểm tra lịch, tín chỉ và suất lớp riêng |
| Ngoại lệ: tới mốc rà soát vẫn chưa duyệt nhưng có bằng chứng nộp đúng hạn | Đối chiếu bài nộp và phiên bản hồ sơ mới nhất | Giữ chờ chấm/duyệt, chuyển đơn vị xử lý quá hạn nhập/duyệt; không áp dụng 0 cho người học |

Bản kết quả cuối của ca chính phải thể hiện đầy đủ: **DK-041; CSLT; CSLT-2027-02; HK2-2026-2027; CT-CNTT-K2026-v1; QLDT-AH-2026.1; DG-CSLT-2027-02-v1; chuyên cần 8,0; thực hành 7,0; cuối kỳ 6,0; tổng kết 6,5; đạt; 3 tín chỉ của lần đăng ký được ghi nhận theo chính sách minh họa**. Kèm nguồn phiếu chấm, người duyệt, thời điểm công bố thực tế và phiên bản kết quả mới; không xóa lịch sử I. Việc đáp ứng yêu cầu tín chỉ chương trình vẫn phải loại trừ trùng công nhận cho cùng yêu cầu.

Ba kiểm chứng Given–When–Then cho sản phẩm:

1. **Given** thực hành còn I được duyệt, **When** xuất bảng điểm trước khi xử lý xong, **Then** không xuất 4,4 thành tổng kết chính thức vì đó chỉ là phần đóng góp đã biết.
2. **Given** bằng chứng nộp đúng hạn và điểm 7,0 đã duyệt, **When** kiểm tra đủ điều kiện chốt, **Then** công bố đạt 6,5 với phiên bản mới và giữ liên kết đến HS-I-041.
3. **Given** cùng phiếu chấm được gửi lại, **When** tiếp nhận lần nữa, **Then** không tạo thêm lần hoàn thành, tín chỉ, kết quả công bố hoặc khoản thu vì không có một nghĩa vụ học tập mới.

### Vì sao chọn cách phân tích này?

- **Tách nghĩa vụ khỏi dữ liệu:** Thời điểm nộp chứng minh người học đúng hạn; thời điểm nhập phản ánh tiến độ xử lý của trường. Gộp hai mốc sẽ đổ lỗi nhập muộn sang người học.
- **Giữ đúng đối tượng và căn cứ:** Kết quả gắn DK-041 cùng phiên bản chương trình, quy chế và đánh giá, không gắn chung mã CSLT. Vì vậy điểm không trôi sang lần học lại hoặc được tính bằng trọng số mới.
- **Chốt có thẩm quyền, lưu phiên bản:** Phép tính 6,5 chưa đủ thay quyết định công bố. Lưu bản bị thay thế và bản mới giúp giải thích những lần xét tiên quyết đã thực hiện trước đó.
- **Tách cập nhật điểm khỏi cấp quyền đăng ký:** Đạt tiên quyết chỉ mở một điều kiện. Không tự giành lại suất lớp đã cấp cho người khác hoặc bỏ qua lịch thi bổ sung còn liên quan.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thay thực hành còn I bằng 0 để tính ra 4,4 | Gộp “chưa biết” với “không đạt”; có thể đánh trượt sai trước quyết định học vụ | Sai: trống → 0. Đúng: lưu trạng thái thiếu và điểm chưa có; chỉ ghi 0 khi có phiếu chấm hoặc quyết định xử lý hợp lệ |
| Chia 4,4 cho 70% rồi công nhận đạt | Bỏ nghĩa vụ thực hành, thay đổi trọng số đã duyệt | Giữ 10%–30%–60%; chờ điểm/quyết định của thực hành và kiểm tra điều kiện cuối kỳ trước khi chốt |
| Kết luận nộp muộn vì ngày nhập là 22/06 | Không lưu riêng thời điểm nộp; người đã hoàn thành trước hạn bị đưa vào quá hạn | Lưu bằng chứng nộp 16:30 ngày 20/06, thời điểm nhập và duyệt ở các trường riêng; rà soát theo thời điểm hoàn thành |
| Ghi điểm thực hành của DK-D vào DK-D2 vì cùng mã CSLT | Nhầm lần đăng ký và quyền bảo lưu; làm sai cả kết quả cũ lẫn học lại | Đối chiếu DK-D, thành phần, nguồn phiếu chấm và quyết định còn hiệu lực; muốn bảo lưu sang DK-D2 phải có căn cứ riêng |
| Đóng cả học phần ngay khi một thành phần được bổ sung | Đồng nhất trạng thái một mục thiếu với trạng thái toàn bộ lần đăng ký | Kiểm kê mọi thành phần bắt buộc, điểm cuối kỳ và chặn phúc khảo/tạm giữ; chỉ đóng mục vừa hoàn tất nếu vẫn còn thiếu |
| Chạy lại danh sách quá hạn cũ sau khi gia hạn đã được duyệt | Dùng trạng thái cũ ghi đè quyết định mới, gây hai kết luận có hiệu lực | Kiểm tra lại phiên bản và gia hạn ngay trước áp dụng; có xung đột thì dừng chốt và chuyển người có thẩm quyền, giữ dấu vết |
| Tự cấp suất LTNC hoặc sinh phí học lại khi I đổi trạng thái | Trộn kết quả học vụ với quy trình đăng ký và tài chính | Chuyển yêu cầu kiểm tra sang quy trình tương ứng; kiểm lại suất, lịch và biểu phí/quyết định, không dùng I làm căn cứ thu phí |

## Bài thực hành

Sử dụng QLDT-AH-2026.1, CT-CNTT-K2026-v1 và DG-CSLT-2027-02-v1 đã nêu. Năm bài độc lập, không ghép điểm hoặc quyết định giữa các bài; thứ tự đi từ tính toán cơ bản đến xử lý dữ liệu và nghiệp vụ phụ thuộc.

1. **Ca C, kiểm tra điều kiện đạt:** DK-C có chuyên cần 8,0; thực hành 10,0; cuối kỳ 2,0. Mọi điểm thành phần đã được duyệt, không có điểm thiếu hoặc chặn khác. Hãy tính tổng kết và lập dòng kết luận gồm tình trạng đủ dữ kiện, đạt/không đạt, lý do.
2. **Ca A, nộp đúng hạn nhưng nhập sau:** DK-A có chuyên cần 8,0; cuối kỳ 6,0; thực hành đã được duyệt bổ sung. Bài nộp 16:30 ngày 20/06/2027, chấm 7,0, nhập ngày 22/06 và đang chờ duyệt. Hãy nêu trạng thái được hiển thị hiện tại, kết quả sau khi được duyệt đầy đủ và tối thiểu bốn dữ kiện phải lưu để chứng minh không xử lý quá hạn sai.
3. **Ca B, thiếu quyết định quá hạn:** DK-B có chuyên cần 8,0; cuối kỳ 6,0; thực hành chưa hoàn thành, được bổ sung đến 17:00 ngày 20/06/2027. Tại mốc rà soát không có bài nộp, gia hạn hay hồ sơ tạm giữ, nhưng chưa có quyết định xử lý được duyệt. Hãy lập hai dòng xử lý “hiện tại” và “sau quyết định hợp lệ áp dụng 0”, nêu điểm được phép công bố và một kiểm tra phải lặp lại trước áp dụng.
4. **Ca D, hai lần đăng ký:** DK-D kỳ cũ còn I thực hành; DK-D2 là lần học lại kỳ mới của cùng người học, cùng mã CSLT. Một phiếu chấm thực hành 9,0 được gửi với mã DK-D rồi được gửi lại y hệt. Không cung cấp các điểm khác hoặc quyết định bảo lưu. Hãy chỉ ra đích nhận điểm, điều kiện xác minh trước khi áp dụng, kết quả xử lý lần gửi lại và điều chưa thể kết luận.
5. **Ca E, tiên quyết và suất cuối:** SV-P có CSLT đang I, SV-Q đã đạt CSLT. Cả hai yêu cầu lớp LTNC còn một suất, đều không trùng lịch và không vướng giới hạn tín chỉ. Chỉ người đạt tiên quyết mới được xác nhận; danh sách chờ không giữ chỗ. Q được xác nhận trước khi P có kết quả CSLT đạt. Hãy lập phương án cho P ở ba thời điểm: yêu cầu đầu, vừa đạt CSLT và khi có chỗ trống sau đó; nêu điều kiện cần kiểm tra lại khi chuyển khỏi danh sách chờ.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Ca C:** Không có điểm thiếu. Tổng kết = 0,10 × 8,0 + 0,30 × 10,0 + 0,60 × 2,0 = **5,0**, nhưng **không đạt** vì cuối kỳ 2,0 thấp hơn ngưỡng 3,0. Tổng kết đạt ngưỡng không thay thế điều kiện điểm thành phần; còn bước duyệt/công bố kết quả của cơ sở.
2. **Ca A:** Nghĩa vụ đã hoàn thành đúng hạn; điểm đang chờ duyệt, không ghi “chưa nộp” hoặc công bố đạt ngay. Tổng kết dự kiến 6,5; sau khi điểm và kết quả được duyệt hợp lệ, công bố đạt 6,5. Lưu mã DK-A và thành phần, quyết định bổ sung cùng hạn/múi giờ, bằng chứng nộp 16:30 ngày 20/06, nguồn phiếu chấm 7,0, thời điểm nhập ngày 22/06 và thông tin duyệt. Những dữ kiện này tách nghĩa vụ của người học khỏi tiến độ nhập điểm của trường.
3. **Ca B:** Hiện tại là chờ quyết định xử lý quá hạn, chưa được công bố 4,4 như kết quả cuối. Sau quyết định hợp lệ cho thực hành 0, tổng kết = 0,8 + 0 + 3,6 = **4,4, không đạt**, qua duyệt/công bố. Ngay trước áp dụng phải kiểm tra lại bằng chứng và gia hạn theo phiên bản mới nhất; nếu có dữ kiện mới, đánh giá lại thay vì chạy tiếp kết luận cũ.
4. **Ca D:** Đích là thực hành của **DK-D**, không phải DK-D2. Cần xác minh nguồn phiếu chấm, đối tượng và quyền bổ sung của DK-D còn hiệu lực trước khi dùng 9,0. Lần gửi lại không tạo kết quả, hồ sơ hoàn thành hoặc khoản phí mới vì vẫn cùng nguồn điểm. Chưa đủ dữ kiện để tính tổng kết DK-D, chốt đạt hay hoàn thành DK-D2; cũng không tự bảo lưu điểm giữa hai lần đăng ký.
5. **Ca E:** Lúc đầu P chưa đạt tiên quyết nên không được xác nhận suất cuối; Q được giữ suất hợp lệ. Khi P đạt CSLT, đánh giá lại điều kiện và cho tham gia danh sách chờ nếu quy chế cho phép, không thu hồi suất Q hoặc xác nhận vượt chỉ tiêu. Khi có chỗ, kiểm tra lại chương trình/tiên quyết đã chốt, kỳ học, tín chỉ, lịch học và lịch đánh giá liên quan cùng thứ tự ưu tiên hợp lệ trước khi cấp suất. Không dùng kết quả kiểm tra cũ để mặc định còn đủ điều kiện.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một ô điểm trống chưa đủ để xác định người học có quyền hoàn thành bổ sung?
2. Một lần thi bổ sung và một lần học lại khác nhau ở đối tượng quản lý nào?
3. Vì sao hồ sơ điểm thiếu cần lưu cả phiên bản chương trình của khóa lẫn kế hoạch đánh giá của lớp?
4. Nếu hai thành phần cùng thiếu và một thành phần vừa được duyệt điểm, có thể đóng toàn bộ hồ sơ lần đăng ký không?
5. Vì sao không thể dùng quyết định công nhận tín chỉ như một điểm thực hành để điền vào ô trống?
6. Nếu phúc khảo đổi điểm cuối kỳ sau khi kết quả học phần đã công bố, cần bảo toàn điều gì và xét lại những gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Ô trống có thể do chưa chấm, lỗi nhập, chưa đến lịch hoặc chưa hoàn thành. Quyền bổ sung phải dựa trên chính sách và quyết định được duyệt; ô trống không chứng minh được hai căn cứ đó.
2. Thi bổ sung có thể là một lần thi mới trong cùng lần đăng ký theo chính sách; học lại tạo lần đăng ký mới ở kỳ/lớp tương ứng. Không chuyển điểm giữa chúng nếu chưa có quy tắc bảo lưu hợp lệ.
3. Chương trình của khóa xác định yêu cầu học tập, tiên quyết và công nhận tín chỉ; kế hoạch đánh giá xác định thành phần, trọng số và điều kiện đạt. Người học khác khóa học chung lớp không nhất thiết có cùng toàn bộ căn cứ học vụ.
4. Không. Chỉ giải quyết thành phần vừa có điểm; lần đăng ký còn thiếu nghĩa vụ bắt buộc khác thì chưa đủ điều kiện chốt. Trạng thái hồ sơ tổng hợp phải phản ánh toàn bộ thành phần.
5. Công nhận tín chỉ là quyết định đáp ứng yêu cầu chương trình qua kết quả tương đương, không phải một lần chấm thực hành. Cần ánh xạ đúng chương trình và quyết định xử lý lần đăng ký còn I để không cộng tín chỉ hai lần.
6. Giữ điểm và phiên bản kết quả cũ cùng hồ sơ phúc khảo, nguồn quyết định và thời điểm hiệu lực. Tính lại theo căn cứ đánh giá, duyệt/công bố bản mới, rồi rà soát tiên quyết, tín chỉ và quyết định phụ thuộc theo thẩm quyền; không âm thầm sửa hoặc tự hồi tố tất cả quyết định.

</details>

## Checklist nghiệm thu

- [ ] Mỗi mục thiếu chỉ rõ người học, lần đăng ký, thành phần; lần thi có mã riêng khi phát sinh, không gộp với học lại.
- [ ] Hồ sơ ghi đúng cơ sở, khóa/chương trình, phiên bản quy chế và kế hoạch đánh giá áp dụng, kể cả căn cứ chuyển tiếp nếu có.
- [ ] Điểm chưa có, điểm 0, chưa nhập và chờ phúc khảo được phân biệt bằng trạng thái và nguồn dữ liệu.
- [ ] Quyền bổ sung có quyết định hợp lệ, phạm vi thành phần, hạn hoàn thành và múi giờ; đơn chưa duyệt không tự tạo quyền.
- [ ] Bằng chứng hoàn thành và thời điểm nhập/duyệt được lưu riêng; kiểm thử nộp đúng hạn nhưng nhập sau không bị xử lý thành quá hạn của người học.
- [ ] Phép tính giữ đúng trọng số; kiểm thử đủ tổng kết nhưng dưới ngưỡng cuối kỳ vẫn không đạt theo chính sách ví dụ.
- [ ] Rà soát quá hạn kiểm tra lại bằng chứng, gia hạn và phiên bản mới nhất trước áp dụng quyết định; xung đột không ghi đè âm thầm.
- [ ] Điểm bổ sung trỏ đúng lần đăng ký nguồn; gửi lại cùng phiếu không tạo kết quả, tín chỉ hoặc khoản thu lặp.
- [ ] Chỉ chốt khi mọi thành phần và chặn liên quan đã được xử lý; bản công bố mới giữ dấu vết và phiên bản bị thay thế.
- [ ] Kiểm thử I chuyển thành đạt không tự cấp suất LTNC; chuyển từ danh sách chờ vẫn kiểm lại lịch và điều kiện hiện hành.
- [ ] Công nhận tín chỉ, học lại, phúc khảo và phí có căn cứ riêng; không dùng việc giải quyết I để tự thay thế các quyết định đó.
- [ ] Bản xuất không đổi I thành 0 và không lộ chứng từ nhạy cảm cho người chỉ có quyền xem điểm.

## 14. Những điểm phải thống nhất trước khi triển khai

Cơ sở đào tạo cần chốt ít nhất các quyết định sau:

1. Thành phần nào được phép hoàn thành bổ sung, ai có quyền phê duyệt và trong phạm vi nào?
2. Phân biệt thế nào giữa I, chưa nhập điểm, vắng thi, chờ xử lý và phúc khảo?
3. Hạn nào là hạn hoàn thành của người học, hạn nào là hạn xử lý của nhà trường?
4. Hết hạn thì áp dụng quyết định gì, có bước rà soát và quyền gia hạn ra sao?
5. I ảnh hưởng thế nào đến bảng điểm, điểm trung bình, tiên quyết, học lại và xét tốt nghiệp?
6. Có đăng ký có điều kiện, bảo lưu thành phần, thi bổ sung hoặc công nhận tín chỉ thay thế không?
7. Khi đổi điểm, những kết quả và quyết định phụ thuộc nào phải được xét lại, bởi ai?
8. Các chính sách trên thuộc cơ sở, chương trình của khóa và phiên bản văn bản nào?

Điểm thiếu chỉ được giải quyết đúng khi hệ thống giữ được ba điều: **nghĩa vụ thực sự còn thiếu, quyết định cho phép xử lý và kết quả có hiệu lực của đúng lần đăng ký**. Bảo toàn ba điều này giúp tránh nhầm dữ liệu trống với điểm 0, đồng thời giữ nhất quán từ bảng điểm đến đăng ký học và xét tốt nghiệp.

## Tài liệu tham khảo

Các nguồn dùng để đối chiếu khái niệm và cách diễn đạt chính sách, không phải căn cứ áp dụng các hạn, thang điểm hay quyết định của An Hòa. Khi triển khai, phải kiểm tra văn bản có hiệu lực và quy chế cụ thể của cơ sở; không sao chép thời hạn hoàn thành của một trường sang trường khác.

1. **Bộ Giáo dục và Đào tạo – Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học, mục đánh giá và tính điểm học phần.** Tra cách xác định điểm học phần, kết quả chưa đủ dữ liệu và phạm vi cơ sở đào tạo phải quy định chi tiết; tìm văn bản theo số tại [Cổng Bộ GDĐT](https://moet.gov.vn/).
2. **University of California, Berkeley – Regulations of the Berkeley Division, Regulation A208: Grades.** Tra định nghĩa ký hiệu Incomplete và các quy tắc hoàn thành/chuyển đổi kết quả trong bối cảnh quy chế riêng của một cơ sở; tìm A208 tại [Berkeley Academic Senate](https://academic-senate.berkeley.edu/).
3. **Stanford University Bulletin – Grading Systems, mục Incomplete (I).** Tra cách công bố điều kiện nhận I, trách nhiệm hoàn thành và hệ quả chưa hoàn thành để so sánh với mô hình trạng thái của bài; tra trong [Stanford Bulletin](https://bulletin.stanford.edu/).

