# Tính điểm tổng kết theo phương án đánh giá đã duyệt

> **Trọng tâm bài học:** Tính và giải thích điểm tổng kết của đúng lần đăng ký theo phương án đánh giá đã duyệt, từ chọn điểm nguồn đến lưu phiên bản kết quả. **Nguyên tắc cốt lõi:** Chốt đúng phạm vi chính sách, lần thi và thứ tự làm tròn trước khi tính; không để một phép cộng đúng che giấu đầu vào sai hay quyết định học vụ chưa được duyệt.

## Mục tiêu học tập

Trong quản lý đào tạo, điểm tổng kết của một học phần là kết quả áp dụng **đúng phương án đánh giá đã được duyệt** lên **đúng các kết quả đánh giá của một lần đăng ký học**. Công thức cộng có trọng số chỉ là một phần của nghiệp vụ. Kết quả còn phụ thuộc vào thang điểm, thành phần bắt buộc, lần thi được phép sử dụng, điều kiện đạt, cách làm tròn và hiệu lực của chính sách.

Sau bài này, người học có thể:

- Xác định phương án đánh giá áp dụng cho một lần đăng ký thay vì lấy phương án mới nhất.
- Tính điểm khi các thành phần có thang điểm và cấu trúc khác nhau.
- Phân biệt điểm bằng 0 với chưa có điểm, hoãn thi và công nhận tín chỉ.
- Giải thích trường hợp tổng điểm đủ ngưỡng nhưng vẫn không đạt học phần.
- Đặc tả việc tính lại sau phúc khảo, học lại hoặc sửa dữ liệu mà vẫn giữ được lịch sử.

Bài tập trung vào nghiệp vụ điểm trong cơ sở đào tạo. Không trình bày lại kỹ thuật phân tích nghiệp vụ cơ bản, không tính điểm trung bình toàn khóa và không đặt ra một quy chế học vụ chung cho mọi trường.

> Các tên cơ sở, mã và quy tắc bên dưới là **dữ liệu học tập giả định**, không phải quy định hiện hành của một trường cụ thể. Khi áp dụng thực tế, phải đối chiếu quy chế của cơ sở đào tạo, chương trình của khóa và phương án đánh giá có hiệu lực.

## 2. Xác định đúng đối tượng trước khi tính

### 2.1. Những đối tượng không được gộp làm một

| Đối tượng | Ý nghĩa trong nghiệp vụ điểm | Ví dụ giả định |
|---|---|---|
| Học phần | Đơn vị kiến thức của chương trình; chưa đại diện cho một lần học của sinh viên | CSDL, 3 tín chỉ |
| Lớp học phần | Lần tổ chức giảng dạy học phần trong một kỳ, có giảng viên và phương án đánh giá được gán | CSDL-261-A |
| Kỳ học | Khoảng thời gian học vụ của cơ sở đào tạo | 2026-HK1 |
| Lần đăng ký học | Quan hệ sinh viên với việc học một lớp học phần cụ thể; là nơi gắn kết quả lần học | DK-001 |
| Lần thi | Một lần tham dự hoặc được bố trí thi trong lần đăng ký; có thể là thi chính, thi bù hoặc thi lại nếu quy chế cho phép | THI-001-CK-01 |
| Phiên bản kết quả | Một bản kết quả tính tại thời điểm cụ thể, từ bộ dữ liệu và quy tắc xác định | KQ-DK001-v1 |

Một sinh viên học lại CSDL ở kỳ sau có **lần đăng ký mới**. Điểm của hai lần học không được trộn thành một bộ thành phần.

Một sinh viên được thi bù sau hoãn thi có thể vẫn thuộc **cùng lần đăng ký**, nhưng phát sinh **lần thi mới**. Hệ thống cần biết lần thi nào được sử dụng, không lấy trung bình mọi lần thi đã lưu.

### 2.2. Khóa định danh nghiệp vụ của kết quả

Một kết quả phải truy được tối thiểu:

- Cơ sở đào tạo, sinh viên và lần đăng ký.
- Học phần, lớp học phần và kỳ học.
- Khóa tuyển sinh, chương trình áp dụng cho sinh viên và các quyết định chuyển chương trình nếu có.
- Quy chế học vụ và phiên bản phương án đánh giá.
- Các bản ghi điểm thành phần cùng phiên bản, lần thi được chọn.
- Thời điểm tính, trạng thái và căn cứ của lần tính.

Chỉ lưu “sinh viên + mã học phần + điểm tổng” sẽ không đủ khi sinh viên học lại, chuyển chương trình hoặc có phúc khảo.

## 3. Hồ sơ quy tắc dùng xuyên suốt bài

### 3.1. Bối cảnh đã được chốt

Cơ sở giả định **GD-MAU** tổ chức học phần CSDL, 3 tín chỉ, lớp học phần CSDL-261-A trong kỳ 2026-HK1. Sinh viên thuộc khóa K26 áp dụng chương trình **CT-CNTT-K26-v1**.

Bộ quy tắc được gán cho lớp và các lần đăng ký trong ví dụ:

| Thành phần quản trị | Phiên bản và phạm vi |
|---|---|
| Quy chế học vụ | QC-GD-MAU-2026.1, áp dụng cho tình huống này |
| Phương án đánh giá | PA-CSDL-261-v3, đã duyệt trước khi triển khai lớp |
| Thang điểm tổng kết | 10 |
| Điều kiện dữ liệu | Có đủ điểm hợp lệ của hai bài kiểm tra, đồ án và một kết quả thi cuối kỳ được chọn hợp lệ |
| Điều kiện đạt | Điểm tổng kết sau làm tròn từ 5,0 trở lên **và** điểm thi cuối kỳ từ 3,0 trở lên |
| Làm tròn tổng kết | Làm tròn đến 1 chữ số thập phân, kiểu nửa lên; 4,95 thành 5,0 |
| Làm tròn trung gian | Không làm tròn trung bình kiểm tra, điểm chuẩn hóa hay từng tích trọng số |
| Chuyển điểm chữ | Dùng điểm tổng kết đã làm tròn, nhưng điều kiện không đạt có quyền ưu tiên |
| Điểm công nhận tín chỉ | Lưu quyết định và kết quả công nhận riêng; không giả lập điểm thành phần |

Phạm vi hiệu lực phải được thể hiện bằng dữ liệu gán hoặc điều kiện áp dụng rõ ràng. Ngày bắt đầu kỳ học, khóa tuyển sinh và ngày duyệt phương án có thể cùng tham gia quyết định phạm vi; không được mặc định ngày chạy phép tính là ngày chọn quy chế.

### 3.2. Cấu trúc phương án đánh giá

| Mã | Thành phần | Dữ liệu nguồn | Cách tính điểm trên thang 10 | Trọng số |
|---|---|---|---|---:|
| QT | Kiểm tra trong kỳ | KT1, KT2, mỗi bài thang 10 | QT = (KT1 + KT2) / 2 | 20% |
| DA | Đồ án | Điểm rubric thang 100 | DA = điểm rubric / 10 | 30% |
| CK | Thi cuối kỳ | Điểm thang 10 của lần thi được chọn | CK = điểm thi hợp lệ | 50% |

Tổng trọng số cấp học phần là 100%. Hai bài kiểm tra có trọng số bằng nhau **bên trong QT**; mỗi bài đóng góp 10% vào toàn học phần.

Phương án này không cho phép tự bỏ bài kiểm tra bị thiếu, tự thay đồ án bằng điểm thi hoặc tự chia lại trọng số cho các thành phần còn lại.

### 3.3. Bảng điểm chữ của tình huống

| Điểm tổng kết đã làm tròn | Điểm chữ nếu đáp ứng điều kiện CK |
|---:|---|
| Từ 8,5 đến 10,0 | A |
| Từ 7,0 đến dưới 8,5 | B |
| Từ 5,5 đến dưới 7,0 | C |
| Từ 5,0 đến dưới 5,5 | D |
| Dưới 5,0 | F |

Nếu CK dưới 3,0 thì kết quả học phần là **không đạt, điểm chữ F**, kể cả tổng điểm thuộc khoảng B hoặc C. Vẫn lưu tổng điểm tính được để giải thích, không tự sửa tổng điểm thành 0 hoặc 4,9.

Đây là lựa chọn của quy chế giả định. Có cơ sở dùng thang chữ khác, ngưỡng khác hoặc trần điểm khi thi lại. Các quy tắc đó chỉ được áp dụng khi có căn cứ tương ứng.

## 4. Công thức và thứ tự áp dụng

### 4.1. Chuẩn hóa thang điểm

Với điểm nguồn có giá trị nhỏ nhất bằng 0 và lớn nhất là M, quy tắc quy đổi tuyến tính sang thang 10 có dạng:

```text
điểm_chuẩn_hóa = điểm_nguồn × 10 / M
```

Ví dụ: rubric 82/100 được quy đổi thành 8,2/10. Không đưa trực tiếp số 82 vào công thức trọng số thang 10.

Công thức này chỉ dùng khi phương án đã duyệt quy định quy đổi tuyến tính. Một thang đánh giá bằng mức “Đạt/Chưa đạt” hoặc rubric có bảng chuyển đổi riêng không thể tự chuyển bằng công thức trên.

### 4.2. Tổng điểm có trọng số

Với các thành phần đã chuẩn hóa cùng thang:

```text
T_thô = tổng(điểm_thành_phần_i × trọng_số_i)
tổng(trọng_số_i) = 1
```

Trong phương án PA-CSDL-261-v3:

```text
QT = (KT1 + KT2) / 2
DA = điểm_rubric / 10
T_thô = QT × 0,20 + DA × 0,30 + CK × 0,50
T = làm_tròn_nửa_lên(T_thô, 1 chữ số thập phân)

Đạt = (T >= 5,0) VÀ (CK >= 3,0)
```

Số tín chỉ không xuất hiện trong phép tính tổng kết học phần này. Ba tín chỉ sẽ có ý nghĩa khi xác định tín chỉ tích lũy hoặc tính điểm trung bình theo quy chế, thuộc bước nghiệp vụ khác.

### 4.3. Trình tự ra quyết định

1. Xác định đúng cơ sở, chương trình của khóa và lần đăng ký có quyền nhận điểm.
2. Chọn phiên bản quy chế và phương án đánh giá đã được gán hợp lệ.
3. Kiểm tra đủ dữ liệu và đúng trạng thái; chọn lần thi theo quy tắc đã duyệt.
4. Kiểm tra thang điểm, giới hạn và tính hợp lệ của từng bản ghi.
5. Tính nhóm thành phần, chuẩn hóa và cộng trọng số mà chưa làm tròn trung gian.
6. Làm tròn tổng kết đúng một lần theo phương án.
7. Đánh giá các điều kiện không đạt và điều kiện đạt.
8. Gán điểm chữ, trạng thái kết quả và lý do.
9. Lưu bản kết quả cùng dấu vết tính; chuyển sang duyệt hoặc công bố theo quy trình.

Phải ghi rõ ngưỡng nào được so với điểm thô và ngưỡng nào được so với điểm đã làm tròn. Trong ví dụ này, ngưỡng tổng kết dùng T đã làm tròn, còn ngưỡng CK dùng điểm CK nguồn hợp lệ, không dùng tổng kết.

### 4.4. Khi nào không được trả ra một điểm chính thức?

- Thiếu một thành phần bắt buộc hoặc chưa chốt lần thi sử dụng.
- Có hai phương án cùng được cho là có hiệu lực nhưng chưa có quyết định phân giải.
- Trọng số không đủ 100%, có điểm ngoài thang hoặc không có quy tắc quy đổi.
- Điểm đang ở trạng thái nhập nháp mà phương án yêu cầu điểm đã duyệt.
- Có xung đột phiên bản trong lúc lưu kết quả.

Có thể tính bản xem trước từ dữ liệu nháp để đối chiếu, nhưng phải ghi rõ là **tạm tính**, không được làm cho người dùng hiểu đó là điểm đã duyệt.

## 5. Ví dụ hoàn chỉnh: từ điểm nguồn đến hồ sơ kết quả

### 5.1. Sinh viên SV-01, lần đăng ký DK-001

Dữ liệu đầu vào đã được duyệt:

| Dữ liệu | Điểm nguồn | Kết quả sử dụng |
|---|---:|---:|
| KT1 | 8,0/10 | 8,0 |
| KT2 | 7,0/10 | 7,0 |
| Đồ án | 82/100 | DA = 8,2 |
| Thi cuối kỳ | 6,4/10 | CK = 6,4 |

Tính từng bước:

```text
QT = (8,0 + 7,0) / 2 = 7,5

Đóng góp QT = 7,5 × 0,20 = 1,50
Đóng góp DA = 8,2 × 0,30 = 2,46
Đóng góp CK = 6,4 × 0,50 = 3,20

T_thô = 1,50 + 2,46 + 3,20 = 7,16
T = 7,2
```

CK = 6,4 đáp ứng ngưỡng 3,0; T = 7,2 đáp ứng ngưỡng 5,0. Kết quả của lần đăng ký là **đạt, điểm tổng kết 7,2, điểm chữ B**.

Bản giải thích cần cho biết 7,2 được tính từ những điểm nào và phương án nào. Chỉ trả về “7,2” sẽ không đủ để giảng viên kiểm tra hay sinh viên đối chiếu.

### 5.2. Tổng điểm khá nhưng không đạt học phần

Sinh viên SV-02 có QT = 10, DA = 10 và CK = 2,8:

```text
T_thô = 10 × 0,20 + 10 × 0,30 + 2,8 × 0,50
      = 2,00 + 3,00 + 1,40
      = 6,40
T = 6,4
```

Kết quả: **không đạt, tổng kết 6,4, điểm chữ F**, lý do CK dưới 3,0.

Không gán điểm C chỉ vì 6,4 nằm trong khoảng C. Bảng điểm chữ phải được áp dụng sau khi xem xét điều kiện không đạt.

### 5.3. Trường hợp sát ngưỡng

Sinh viên SV-04 có QT = 5,0, DA = 5,0 và CK = 4,9:

```text
T_thô = 5,0 × 0,20 + 5,0 × 0,30 + 4,9 × 0,50
      = 1,00 + 1,50 + 2,45
      = 4,95
T = 5,0
```

Theo **đúng quy tắc của tình huống**, SV-04 đạt, điểm chữ D. Nếu lấy 4,95 so với ngưỡng 5,0 trước làm tròn thì sẽ cho kết quả sai so với phương án này.

Ngược lại, T_thô = 4,94 được làm tròn thành 4,9 và không đạt. Cách hiển thị trên màn hình phải nhất quán với kết quả lưu, không hiển thị 5,0 rồi báo không đạt vì một phép so sánh ngầm khác.

### 5.4. Sản phẩm mẫu bàn giao cho học vụ

Tiếp tục đúng DK-001 ở mục 5.1: lần đăng ký đang hợp lệ trong CSDL-261-A, các điểm nguồn đã duyệt và một lần thi CK đã được chọn theo hồ sơ. Tác vụ kiểm tra phạm vi GD-MAU, CT-CNTT-K26-v1, QC-GD-MAU-2026.1 và PA-CSDL-261-v3 trước khi tính. Hồ sơ đầu ra dưới đây là một mẫu hoàn chỉnh ở mức nghiệp vụ, chưa thay thế thao tác duyệt hoặc công bố.

| Trường hồ sơ KQ-DK001-v1 | Giá trị hoặc điều kiện bàn giao |
|---|---|
| Chủ thể | GD-MAU; SV-01; DK-001; học phần CSDL, 3 tín chỉ |
| Tổ chức học | CSDL-261-A; kỳ 2026-HK1; khóa K26; CT-CNTT-K26-v1 |
| Căn cứ tính | QC-GD-MAU-2026.1; PA-CSDL-261-v3 đã duyệt, gán đúng phạm vi |
| Điểm nguồn | KT1 = 8,0/10; KT2 = 7,0/10; rubric DA = 82/100; CK = 6,4/10 |
| Truy vết đầu vào | Tham chiếu bất biến đến từng bản ghi điểm đã duyệt và phiên bản của nó; tham chiếu lần thi CK được chọn cùng căn cứ chọn. Nếu thiếu tham chiếu, hồ sơ chưa đủ điều kiện lưu như bản tính có thể kiểm toán |
| Điểm sau chuẩn hóa | QT = 7,5; DA = 8,2; CK = 6,4 |
| Đóng góp và tổng thô | QT: 1,50; DA: 2,46; CK: 3,20; T_thô = 7,16 |
| Làm tròn | Nửa lên, 1 chữ số thập phân, không làm tròn trung gian; T = 7,2 |
| Quyết định theo công thức | T ≥ 5,0 và CK ≥ 3,0 đều đúng; đạt; điểm chữ B |
| Trạng thái bàn giao | Đã tính, chờ duyệt kết quả; chưa công bố cho sinh viên như điểm đã chính thức |
| Dấu vết xử lý | Người hoặc tác vụ thực hiện, thời điểm thực tế, phiên bản đầu vào tại lúc lưu; đây là phiên bản kết quả đầu, chưa thay thế kết quả nào |
| Hoàn tất đầu-cuối | Sau kiểm tra và duyệt đúng thẩm quyền, lưu dấu vết duyệt, khóa và công bố đúng KQ-DK001-v1; nếu chưa duyệt thì giữ trạng thái chờ, không tự chuyển sang đã công bố |

**Ba quyết định thiết kế cần giải thích:**

1. **Khóa theo lần đăng ký, không chỉ mã học phần:** DK-001 là kết quả của lần học này; khi học lại, DK-101 có hồ sơ riêng. Nhờ đó không trộn KT1 của lần cũ với CK của lần mới.
2. **Gắn phiên bản và giữ cả tổng thô lẫn kết quả quyết định:** có thể tái dựng vì sao 7,16 thành 7,2/B, thay vì phụ thuộc vào cấu hình hiện tại hoặc chỉ lưu một số 7,2.
3. **Tách tính, duyệt và công bố:** người tính không mặc nhiên có quyền công bố. Kết quả xuất cho sinh viên phải khớp phiên bản được duyệt, không phải bản tính gần nhất chưa kiểm tra.

Bộ tiêu chí nghiệm thu đi cùng sản phẩm:

| Mã | Given: điều kiện ban đầu | When: sự kiện | Then: kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | DK-001 hợp lệ; điểm và quy tắc như hồ sơ trên | Tính điểm, kiểm tra phiên bản đầu vào trước lưu | Lưu T_thô 7,16; T 7,2; đạt/B; kèm gói bằng chứng và trạng thái chờ duyệt |
| AC-02 | Cùng toàn bộ đầu vào và phiên bản như AC-01 | Chạy lại cùng yêu cầu tính | Trả cùng kết quả; không tạo thêm một kết quả hiện hành trùng lặp |
| AC-03 | SV-02 có QT 10; DA 10; CK 2,8 theo cùng phương án | Tính và áp dụng điều kiện CK | Tổng kết 6,4 nhưng không đạt/F; lưu lý do CK dưới 3,0, không đổi tổng thành 0 |
| AC-04 | Đang tính DK-001 nhưng CK đổi phiên bản trước lúc lưu | Kiểm tra lại phiên bản đầu vào | Từ chối lưu bản tính cũ như kết quả hiện hành và yêu cầu tính lại; không công bố bản không khớp |
| AC-05 | Có KQ-DK001-v1 nhưng còn chờ duyệt | Người có quyền công bố yêu cầu xuất bảng điểm chính thức | Chặn công bố đến khi đủ bước duyệt; việc có quyền công bố không thay thế điều kiện duyệt |

AC-03 và AC-04 là hai nhánh ngoại lệ độc lập, không cộng dữ liệu của chúng vào DK-001. Khi CK của DK-001 được sửa sau phúc khảo theo quyết định đã duyệt, tạo phiên bản thay thế với 7,6/B như mục 8.3; chỉ công bố lại sau quy trình cho phép, vẫn giữ v1 và căn cứ thay đổi.

## 6. Dữ liệu thiếu, vắng thi và miễn đánh giá

### 6.1. Không dùng một ô trống cho nhiều ý nghĩa

| Tình trạng dữ liệu | Ý nghĩa | Xử lý trong tình huống |
|---|---|---|
| Có điểm 0 đã duyệt | Có kết quả bằng 0 hợp lệ | Đưa số 0 vào công thức |
| Chưa nhập điểm | Chưa có dữ liệu | Chờ hoàn thiện, không tính kết quả chính thức |
| Đã nhập nhưng chưa duyệt | Có dữ liệu nháp | Chỉ được tạm tính nếu quy trình cho phép |
| Hoãn thi được chấp thuận | Chưa có CK do được thi ở đợt khác | Chờ thi bù; chưa kết luận trượt |
| Vắng không phép đã có quyết định xử lý | Có căn cứ học vụ cụ thể | Ví dụ quy chế này quy định ghi CK = 0 kèm quyết định |
| Miễn một thành phần | Được miễn theo quyết định | Cần nhánh phương án hợp lệ, không tự chia lại trọng số |
| Công nhận tín chỉ | Học phần được công nhận từ kết quả khác | Lưu quyết định công nhận, không tính công thức điểm lớp thông thường |

Điểm số và tình trạng đánh giá cần được lưu riêng. Số 0 không biểu diễn được lý do sinh viên chưa có điểm.

Ví dụ SV-03 có KT1 = 7, KT2 = 8, DA = 70/100 nhưng đang hoãn thi có phép. Hệ thống biết QT = 7,5 và DA = 7,0, nhưng kết quả vẫn là **chờ đủ điểm**, không phải điểm 3,6 hay không đạt.

Nếu người dùng muốn xem mức đóng góp đã có, có thể hiển thị 1,5 + 2,1 = 3,6 với nhãn “đóng góp của các thành phần đã có”. Không gọi 3,6 là điểm tổng kết.

### 6.2. Vì sao không được tự phân bổ lại trọng số?

Với SV-03, hai thành phần đã có chiếm 50%. Việc tính:

```text
(7,5 × 0,20 + 7,0 × 0,30) / 0,50 = 7,2
```

sẽ tạo ra một phương án mới chỉ có QT và DA. Đây không phải tổng kết hợp lệ của PA-CSDL-261-v3.

Nếu một sinh viên thật sự được miễn CK, cơ sở phải có quyết định và phương án thay thế xác định:

- Điều kiện và đối tượng được miễn.
- Thành phần thay thế hoặc quy tắc phân bổ lại.
- Điều kiện đạt và chuyển điểm chữ cho trường hợp đó.
- Người duyệt, phiên bản và phạm vi hiệu lực.

Không dùng một dấu chọn “miễn thi” để âm thầm sửa công thức cho cả lớp.

## 7. Quản lý phương án đã duyệt và phiên bản kết quả

### 7.1. Phương án là một cấu hình nghiệp vụ có phê duyệt

Hồ sơ phương án cần thể hiện tối thiểu:

| Nhóm dữ liệu | Nội dung cần chốt |
|---|---|
| Nhận diện | Mã phương án, phiên bản, học phần, cơ sở đào tạo |
| Phạm vi | Khóa, chương trình, kỳ, lớp hoặc nhóm đối tượng được áp dụng |
| Cấu trúc đánh giá | Thành phần, nhóm con, thang điểm, trọng số |
| Điều kiện | Thành phần bắt buộc, ngưỡng CK, điều kiện không đạt, quy tắc xử lý ngoại lệ |
| Số học | Quy đổi, độ chính xác đầu vào, làm tròn, thứ tự áp dụng |
| Lần thi | Loại lần thi được dùng và căn cứ chọn hoặc thay thế |
| Quản trị | Trạng thái, người duyệt, thời điểm duyệt và quyết định hiệu lực |

Nếu phương án chưa được duyệt, hệ thống phải ngăn việc dùng nó tạo kết quả chính thức.

### 7.2. Thay đổi phương án không đồng nghĩa thay đổi mọi kết quả cũ

Giả sử PA-CSDL-261-v4 được tạo với QT 30%, DA 20%, CK 50%. Việc v4 mới hơn không làm v3 hết giá trị đối với những lần đăng ký đã được gán v3.

Trước khi tính lại theo v4, phải có căn cứ xác định:

1. v4 áp dụng cho khóa, kỳ, lớp và sinh viên nào?
2. Có được hồi tố không?
3. Kết quả đã công bố có nằm trong phạm vi sửa không?
4. Ai phê duyệt và người học được thông báo theo quy trình nào?
5. Kết quả cũ được giữ và đánh dấu thay thế như thế nào?

Lỗi phổ biến là tra “phương án có ngày cập nhật mới nhất” mỗi lần mở bảng điểm. Khi đó cùng một bộ điểm có thể đổi kết quả mà không có quyết định học vụ.

### 7.3. Gói bằng chứng của một lần tính

Một phiên bản kết quả nên lưu hoặc tham chiếu bất biến đến:

- Bộ điểm nguồn và phiên bản của từng bản ghi.
- Lần thi được chọn, lý do chọn và quyết định liên quan.
- Mã, phiên bản quy chế, phương án và chương trình.
- QT, DA, CK, các đóng góp trọng số, T_thô, T.
- Kết quả kiểm tra từng điều kiện, điểm chữ và lý do không đạt nếu có.
- Người hoặc tác vụ thực hiện, thời điểm, trạng thái duyệt.
- Quan hệ với phiên bản kết quả trước và lý do tính lại.

Không bắt buộc lưu trùng toàn bộ dữ liệu, nhưng phải đủ khả năng tái dựng kết quả cũ sau khi dữ liệu hiện tại đã thay đổi.

## 8. Học lại, lần thi mới, phúc khảo và công nhận tín chỉ

### 8.1. Học lại là lần đăng ký khác

Nếu SV-01 học lại CSDL ở kỳ 2027-HK1:

- Tạo hoặc sử dụng lần đăng ký mới, ví dụ DK-101.
- Lấy điểm của lớp mới và phương án được gán hợp lệ cho lần đăng ký mới.
- Giữ DK-001 với điểm 7,2 cùng lịch sử của nó.
- Áp dụng quy tắc chọn kết quả tích lũy trong một bước riêng.

“Lấy điểm cao nhất”, “lấy lần gần nhất” hoặc “giới hạn điểm học cải thiện” đều cần quy chế của cơ sở. Không đưa bất kỳ cách chọn nào thành mặc định chỉ vì đang tính tổng kết.

### 8.2. Lần thi mới không tự trở thành điểm CK mới

Trong trường hợp hoãn thi được chấp thuận của ví dụ:

- Lần thi ban đầu được ghi nhận hoãn, không có điểm số.
- Lần thi bù có kết quả được duyệt và được quyết định sử dụng làm CK.
- Hai bản ghi được giữ; chỉ kết quả thi bù được chọn làm CK.

Nếu có hai lần thi đã có điểm, hệ thống không được tự lấy điểm cao hơn, mới hơn hoặc trung bình của hai điểm. Cần căn cứ riêng cho thi lại, hủy kết quả thi, thi thay thế hoặc sửa sai.

Một lần nhập lại điểm của cùng bài thi cũng không phải là một lần thi mới. Đó là thay đổi phiên bản bản ghi điểm.

### 8.3. Phúc khảo làm thay đổi đầu vào, không xóa dấu vết

Với DK-001, kết quả ban đầu dùng CK = 6,4 cho T = 7,2. Sau phúc khảo, quyết định đã duyệt sửa CK thành 7,2:

```text
T_thô_mới = 7,5 × 0,20 + 8,2 × 0,30 + 7,2 × 0,50
          = 1,50 + 2,46 + 3,60
          = 7,56
T_mới = 7,6
```

Kết quả mới là đạt, điểm chữ B. Kết quả cũ 7,2 vẫn được giữ trong lịch sử, có quan hệ bị thay thế bởi kết quả mới 7,6.

Một đơn phúc khảo mới nộp chưa phải căn cứ đổi điểm. Phải phân biệt:

- Điểm hiện hành.
- Yêu cầu đang xem xét.
- Điểm sửa theo quyết định đã duyệt.
- Trạng thái sử dụng kết quả trong thời gian chờ, theo quy chế cơ sở.

### 8.4. Công nhận tín chỉ không phải một bộ điểm bị thiếu

Giả sử SV-06 được công nhận CSDL, 3 tín chỉ, theo quyết định QD-CN-006. Quy chế giả định ghi ký hiệu P, công nhận tín chỉ và không đưa kết quả này vào điểm trung bình.

Hệ thống không tạo KT1 = 0, KT2 = 0, DA = 0, CK = 0 rồi kết luận F. Cũng không tự đổi P thành 10.

Nếu cơ sở thực tế cho phép quy đổi điểm chuyển đến thành điểm số, cần dùng bảng quy đổi và phiên bản chính sách công nhận đã được duyệt. Kết quả đó vẫn phải nhận diện là kết quả công nhận, không giả mạo lịch sử học tại lớp CSDL-261-A.

## 9. Quan hệ với chương trình của khóa và các bước học vụ sau

Điểm tổng kết là đầu vào cho nhiều quyết định, nhưng một điểm “đạt” không tự chứng minh mọi điều kiện khác đều đạt.

Ví dụ trong CT-CNTT-K26-v1, học phần CSDL nâng cao có điều kiện tiên quyết: CSDL đã đạt và điểm tổng kết được sử dụng từ 7,5 trở lên.

- Trước phúc khảo, DK-001 có 7,2: đạt CSDL nhưng chưa đạt ngưỡng tiên quyết này.
- Sau quyết định phúc khảo và công nhận kết quả mới 7,6: đáp ứng phần điều kiện về điểm CSDL của chương trình đó.
- Một khóa khác có thể áp dụng chương trình hoặc ngưỡng khác; không dùng CT-CNTT-K26-v1 cho tất cả sinh viên.

Kết quả mới cần được chuyển tới quy trình đánh giá lại điều kiện liên quan. Không tự khôi phục một lần đăng ký học phần đã bị từ chối trước đó hoặc tự hủy quyết định học vụ cũ nếu chưa có quy tắc xử lý hồi tố.

Các vấn đề trùng lịch, tranh suất cuối hay danh sách chờ thuộc quá trình đăng ký lớp học phần. Chúng xác định việc sinh viên có lần đăng ký hợp lệ hay chưa; không làm thay đổi công thức điểm. Một sinh viên chỉ ở danh sách chờ không được tạo điểm tổng kết như đã học chính thức nếu chưa có quyết định chuyển trạng thái hợp lệ.

Tương tự, công nhận tín chỉ, chọn kết quả học lại, tính điểm trung bình, cảnh báo học vụ và xét tốt nghiệp là các bước tiếp theo có bộ quy tắc riêng. Không suy ra “đủ điều kiện tốt nghiệp” chỉ từ điểm đạt của một học phần.

## 10. Tổ chức quy trình tính và lưu kết quả

### 10.1. Luồng nghiệp vụ đề xuất

```mermaid
flowchart TD
    A["Nhận yêu cầu tính cho lần đăng ký"] --> B["Chọn quy chế và phương án đã duyệt đúng phạm vi"]
    B --> C["Chọn phiên bản điểm nguồn và lần thi CK"]
    C --> D{"Dữ liệu và cấu hình hợp lệ?"}
    D -->|Không| E["Trả lỗi cụ thể; không tạo điểm chính thức"]
    D -->|Có| F{"Đủ thành phần bắt buộc đã duyệt?"}
    F -->|Chưa đủ| G["Chờ đủ điểm; chỉ tạm tính nếu được phép"]
    F -->|Đủ| H["Chuẩn hóa và cộng trọng số"]
    H --> I["Làm tròn; xét điều kiện đạt; gán điểm chữ"]
    I --> J{"Phiên bản đầu vào còn khớp khi lưu?"}
    J -->|Không| K["Từ chối bản tính cũ và yêu cầu tính lại"]
    J -->|Có| L["Lưu phiên bản kết quả và gói bằng chứng"]
    L --> M["Duyệt kết quả đúng thẩm quyền"]
    M --> N["Khóa và công bố phiên bản đã duyệt"]
```

“Tính xong”, “đã duyệt” và “đã công bố” là các mốc khác nhau. Một tác vụ tính điểm thành công không được tự thông báo sinh viên rằng điểm đã chính thức nếu bước duyệt còn thiếu.

### 10.2. Quyền và trách nhiệm trong tình huống

- Giảng viên hoặc người chấm được phân công nhập và xác nhận điểm thành phần trong phạm vi quyền.
- Đơn vị chuyên môn duyệt phương án và thay đổi thuộc thẩm quyền.
- Bộ phận học vụ quản lý điều kiện sử dụng kết quả, đợt duyệt và khóa bảng điểm.
- Người có thẩm quyền xử lý phúc khảo phê duyệt điểm sửa theo quy trình.
- Hệ thống tính theo bộ quy tắc đã được chọn; không tự quyết định ngoại lệ học vụ.

Tên vai trò và phân quyền cụ thể có thể khác giữa các cơ sở. Yêu cầu quan trọng là phân biệt quyền nhập, quyền sửa sau khóa, quyền duyệt và quyền công bố.

### 10.3. Tính lặp, thay đổi đồng thời và xử lý theo lô

**Tính lặp:** cùng đầu vào, cùng phiên bản quy tắc và cùng trạng thái hợp lệ phải cho cùng kết quả. Chạy lại cùng tác vụ không tạo hai kết quả hiện hành giống nhau.

**Thay đổi đồng thời:** nếu điểm CK được sửa sau lúc tác vụ đã đọc nhưng trước lúc lưu, không được lưu kết quả như thể đã dùng điểm mới. Cần kiểm tra phiên bản đầu vào, từ chối bản tính đã cũ hoặc tính lại.

**Theo lô:** khi tính cho cả lớp, từng lần đăng ký cần có kết quả xử lý riêng. Có thể chọn cho phép lưu các bản ghi hợp lệ và giữ các bản ghi thiếu điểm ở trạng thái chờ, hoặc chặn cả đợt theo quy trình. Cách nào cũng phải được đặc tả rõ; không báo “cả lớp hoàn tất” khi còn người bị bỏ qua.

**Dữ liệu lỗi:** điểm 11/10, rubric 105/100, trọng số 110% phải được chặn hoặc đưa về quy trình sửa có căn cứ. Không tự ép 11 về 10 để che lỗi.

Đối với tính toán thập phân, cần chọn cách lưu và tính biểu diễn đúng các ngưỡng đã đặc tả. Hành vi mặc định của công cụ làm tròn không phải căn cứ học vụ; phải kiểm chứng các giá trị như 4,95 theo đúng kiểu nửa lên đã duyệt.

## 11. Bảng quy tắc và tình huống nghiệm thu

### 11.1. Quy tắc cốt lõi

| Mã | Quy tắc của tình huống |
|---|---|
| QD-01 | Chỉ phương án được duyệt và đúng phạm vi mới được dùng tính kết quả chính thức |
| QD-02 | QT gồm đủ KT1 và KT2; DA quy đổi từ thang 100; CK lấy một kết quả thi hợp lệ đã được chọn |
| QD-03 | Thiếu thành phần bắt buộc thì chờ đủ điểm, không mặc định thành 0 |
| QD-04 | Không làm tròn trung gian; T làm tròn nửa lên đến 1 chữ số |
| QD-05 | Đạt khi T từ 5,0 và CK từ 3,0; CK dưới ngưỡng ưu tiên kết luận F |
| QD-06 | Mọi sửa điểm hoặc thay phương án làm thay đổi kết quả đều phải giữ căn cứ và lịch sử |
| QD-07 | Học lại không ghi đè lần đăng ký cũ; công nhận tín chỉ không dùng công thức điểm lớp thông thường |

### 11.2. Các ca cần kiểm tra

Các ca dưới đây độc lập, cùng dùng PA-CSDL-261-v3 trừ khi nêu khác.

| Ca | Đầu vào hoặc điều kiện | Kết quả mong đợi |
|---|---|---|
| Đủ điểm thông thường | KT1 8; KT2 7; DA 82/100; CK 6,4 | QT 7,5; T_thô 7,16; T 7,2; đạt, B |
| Không đạt điều kiện CK | QT 10; DA 10; CK 2,8 | T 6,4; không đạt, F; giữ lý do CK dưới 3,0 |
| Đúng ngưỡng CK | QT 10; DA 10; CK 3,0 | T 6,5; đạt, C |
| Sát ngưỡng làm tròn | QT 5; DA 5; CK 4,9 | T_thô 4,95; T 5,0; đạt, D |
| Có điểm 0 thực sự | QT 7; DA 8; CK 0 đã duyệt | T 3,8; không đạt, F |
| Hoãn thi có phép | QT 7,5; DA 7; CK chưa có | Chờ đủ điểm, không có tổng kết chính thức |
| Thiếu KT2 | KT1 có; DA có; CK có; KT2 chưa nhập | Không lấy KT1 thay QT, không bỏ KT2 |
| Ngoài thang | DA 105/100 | Báo dữ liệu không hợp lệ, không tạo kết quả chính thức |
| Sai cấu hình | Tổng trọng số 110% | Không tính chính thức, yêu cầu sửa cấu hình theo thẩm quyền |
| Sai phiên bản | v4 mới hơn nhưng lần đăng ký gán v3 | Tiếp tục dùng v3 khi chưa có quyết định đổi |
| Nhiều lần thi | Hai điểm CK đều còn hiệu lực, thiếu quy tắc chọn | Không tự lấy điểm cao hơn; cần phân giải |
| Có yêu cầu phúc khảo | Yêu cầu mới nộp, chưa có quyết định | Không tự sửa điểm hiện hành |
| Phúc khảo đã duyệt | CK của DK-001 đổi từ 6,4 sang 7,2 | Kết quả mới 7,6, B; giữ lịch sử kết quả cũ 7,2 |
| Công nhận tín chỉ P | Có quyết định đúng phạm vi | Lưu kết quả công nhận, không tính 0 hoặc 10 |
| Chạy lặp cùng dữ liệu | Điểm và bộ quy tắc không đổi | Cùng kết quả, không nhân đôi kết quả hiện hành |
| Điểm đổi trong lúc lưu | Phiên bản đầu vào không còn hiện hành | Không nhận bản tính cũ như kết quả mới nhất |

Ngoài các ca số học, cần kiểm tra cả quyền sửa sau khóa, khả năng xem giải thích phép tính và việc kết quả công bố khớp với phiên bản đã duyệt.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Luôn lấy phương án cập nhật gần nhất | Nhầm ngày cập nhật với phạm vi hiệu lực; cùng DK-001 có thể đổi điểm mà không có quyết định | Sai: thấy v4 thì tính lại tất cả. Đúng: giữ v3 đã gán; chỉ dùng v4 cho đối tượng có quyết định áp dụng, lưu căn cứ chuyển |
| Điền 0 cho mọi ô chưa có điểm hoặc tự bỏ KT2 | Gộp thiếu dữ liệu với điểm 0 thực sự; làm sinh viên trượt hoặc đổi trọng số ngoài phương án | Giữ trạng thái chưa nhập/chưa duyệt/hoãn riêng. Chặn tổng kết chính thức khi thiếu KT2; chỉ dùng 0 khi đó là điểm hợp lệ có căn cứ |
| Đưa rubric 82 vào công thức thang 10 | Không chuẩn hóa thang nguồn; tổng điểm bị phóng đại và vượt thang | Kiểm tra miền 0–100 rồi tính DA = 82/10 = 8,2 theo phương án; điểm 105/100 phải trả lỗi, không tự ép về 100 |
| Làm tròn CK hoặc từng đóng góp trước khi cộng | Dùng số hiển thị thay số tính; gây sai ở các ngưỡng quyết định | Giữ CK 5,25 trong Ca A, không thay bằng 5,3; chỉ làm tròn T_thô một lần theo quy tắc nửa lên |
| Tra bảng chữ trước điều kiện CK | Coi đủ tổng điểm là đủ đạt; SV-02 bị gán C dù CK 2,8 | Áp dụng điều kiện CK trước kết luận cuối: giữ T 6,4 nhưng không đạt/F, kèm lý do CK dưới 3,0 |
| Tự chọn CK cao nhất trong mọi lần thi | Không phân biệt thi bù, thi lại và sửa điểm; chọn kết quả không có quyền sử dụng | Liên kết CK với đúng lần thi và quyết định chọn/thay thế. Nếu hai lần đều còn hiệu lực mà thiếu quy tắc chọn, chặn để phân giải |
| Ghi đè điểm cũ sau học lại hoặc phúc khảo | Thiết kế chỉ có một ô điểm cho sinh viên–học phần; mất lịch sử và căn cứ tiên quyết | Học lại tạo kết quả dưới lần đăng ký mới; phúc khảo tạo phiên bản kết quả thay thế trong cùng lần đăng ký, giữ cả bản cũ và quyết định |

## Bài thực hành

### Đề bài

Dùng đúng hồ sơ GD-MAU, QC-GD-MAU-2026.1 và PA-CSDL-261-v3 ở mục 3. Các ca độc lập, không cộng dữ liệu giữa các sinh viên.

**Bài 1 (Ca A): Tính điểm thông thường**

SV-A có lần đăng ký hợp lệ, KT1 = 6,0; KT2 = 9,0; đồ án = 76/100; CK = 5,25/10. Tất cả điểm đã được duyệt. Điểm CK đầu vào được phép có 2 chữ số thập phân.

Yêu cầu:

1. Tính QT, DA, các đóng góp, T_thô, T và điểm chữ.
2. Cho biết sinh viên đạt hay không đạt và căn cứ.
3. Nêu dữ liệu cần lưu để giải thích phép tính.

**Bài 2 (Ca B): Chưa đủ dữ liệu**

SV-B có KT1 = 9,0; KT2 chưa nhập; đồ án = 90/100; CK = 7,0. Giảng viên đề nghị lấy QT = 9,0 và tính trước điểm chính thức.

Yêu cầu: quyết định có thể tính chính thức hay không; nêu lý do và cách xử lý.

**Bài 3 (Ca C): Hai lần học**

SV-C có lần đăng ký cũ DK-C01, kết quả 4,8/F. Ở lần đăng ký mới DK-C02 thuộc cùng chương trình, phương án được gán hợp lệ vẫn là PA-CSDL-261-v3. Dữ liệu mới: KT1 = 6; KT2 = 8; đồ án = 85/100; CK = 6,0. Tất cả điểm đã duyệt.

Yêu cầu:

1. Tính kết quả DK-C02.
2. Nêu dữ liệu nào phải được giữ.
3. Có đủ căn cứ kết luận kết quả nào sẽ được dùng tính điểm trung bình tích lũy không?

**Bài 4 (Ca D): Phúc khảo và điều kiện tiên quyết**

DK-001 có kết quả ban đầu 7,2/B. Quyết định phúc khảo đã duyệt làm CK đổi từ 6,4 thành 7,2; các điểm khác giữ nguyên. CT-CNTT-K26-v1 yêu cầu học phần CSDL đạt và điểm được sử dụng từ 7,5 để thỏa điều kiện điểm của CSDL nâng cao.

Yêu cầu: tính kết quả mới, đánh giá điều kiện điểm và xác định có được tự đăng ký thêm CSDL nâng cao cho sinh viên hay không. Thiết kế thêm hai tiêu chí nghiệm thu: một cho việc lưu lịch sử phúc khảo và một cho việc chuyển kết quả mới sang quy trình kiểm tra đăng ký, không bỏ qua trùng lịch hay tranh suất cuối.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1 (Ca A)**

```text
QT = (6,0 + 9,0) / 2 = 7,5
DA = 76 / 10 = 7,6

T_thô = 7,5 × 0,20 + 7,6 × 0,30 + 5,25 × 0,50
      = 1,50 + 2,28 + 2,625
      = 6,405
T = 6,4
```

SV-A đạt vì T = 6,4 từ 5,0 và CK = 5,25 từ 3,0. Điểm chữ C. Không làm tròn CK thành 5,3 trước khi cộng.

Gói giải thích cần có lần đăng ký, điểm nguồn và phiên bản, lần thi, phương án v3, quy chế, công thức, T_thô, quy tắc làm tròn, T và các điều kiện đạt.

**Bài 2 (Ca B)**

Chưa đủ KT2 nên không được tính kết quả chính thức. Lấy KT1 làm QT sẽ bỏ một thành phần bắt buộc và làm KT1 chiếm toàn bộ trọng số QT. Cần hoàn thiện hoặc xử lý KT2 theo quyết định hợp lệ. Nếu chỉ xem trước, phải thể hiện dữ liệu còn thiếu và không coi đó là điểm tổng kết.

**Bài 3 (Ca C)**

```text
QT = (6 + 8) / 2 = 7
DA = 85 / 10 = 8,5
T_thô = 7 × 0,20 + 8,5 × 0,30 + 6 × 0,50
      = 1,40 + 2,55 + 3,00
      = 6,95
T = 7,0
```

DK-C02 đạt, điểm chữ B. Giữ nguyên DK-C01 với 4,8/F và toàn bộ lịch sử; lưu kết quả mới dưới DK-C02.

Chưa đủ căn cứ chọn kết quả tích lũy vì đề chưa quy định chính sách chọn giữa các lần học. Phải tra đúng quy chế áp dụng, không tự suy ra “luôn lấy điểm cao nhất”.

**Bài 4 (Ca D)**

T_thô mới = 7,56; T mới = 7,6; đạt, B. Kết quả mới đáp ứng phần điều kiện điểm của CSDL nâng cao trong CT-CNTT-K26-v1.

Không tự đăng ký thêm lớp. Còn phải xét quy trình đăng ký, thời hạn, chỗ trống, trùng lịch và các điều kiện khác. Kết quả cũ và quyết định phúc khảo được giữ để giải thích vì sao điều kiện điểm thay đổi.

Hai tiêu chí nghiệm thu gợi ý:

- **Given** DK-001 có 7,2/B và quyết định phúc khảo đã duyệt, **When** tính lại từ CK 7,2, **Then** lưu phiên bản mới 7,6/B, giữ bản cũ cùng quan hệ thay thế và căn cứ quyết định. Cách này cho phép tái dựng cả điều kiện tiên quyết trước và sau sửa điểm.
- **Given** kết quả mới 7,6/B đã được phép sử dụng theo CT-CNTT-K26-v1, **When** đánh giá lại yêu cầu học CSDL nâng cao, **Then** chỉ xác nhận phần điều kiện điểm đạt và chuyển qua kiểm tra thời hạn, trùng lịch, sức chứa, tranh suất cuối theo cơ chế đăng ký của cơ sở; không tự cấp chỗ hay đưa người đang ở danh sách chờ thành đã đăng ký. Vì điểm hợp lệ không đồng nghĩa còn chỗ hoặc lịch hợp lệ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thay đổi số tín chỉ của CSDL không tự làm thay đổi công thức tổng kết ở PA-CSDL-261-v3?
2. Một sinh viên học ở lớp khác trong cùng kỳ có chắc dùng cùng phương án đánh giá không? Cần kiểm tra gì?
3. Hai lần nhập điểm sửa của cùng một bài thi khác hai lần thi ở điểm nào?
4. Vì sao phải lưu T_thô khi trên bảng điểm chỉ hiển thị T đến một chữ số thập phân?
5. Một quyết định công nhận tín chỉ ký hiệu P có thể được đưa vào công thức như CK = 10 không? Vì sao?
6. Nếu tính lại theo lô còn ba sinh viên hoãn thi hợp lệ, thông báo kết quả đợt tính nên thể hiện điều gì thay vì nói cả lớp đã hoàn tất?

<details>
<summary>Mở đáp án câu hỏi 1–6</summary>

1. **Số tín chỉ và trọng số đánh giá là hai đại lượng khác nhau.** Tổng kết ở đây chỉ dùng QT 20%, DA 30%, CK 50%; số tín chỉ được dùng trong nghiệp vụ tích lũy hoặc điểm trung bình theo quy chế, không phải hệ số tự thêm vào công thức này.
2. **Không chắc.** Cần kiểm tra phạm vi gán theo cơ sở, lớp, chương trình của khóa, kỳ và quyết định hiệu lực. Cùng học phần và cùng kỳ chưa chứng minh hai lớp có cùng cấu hình đã duyệt.
3. **Sửa điểm giữ cùng định danh lần thi nhưng đổi phiên bản điểm và căn cứ sửa; lần thi mới có định danh và tình trạng tổ chức thi riêng.** Phân biệt này ngăn việc coi sửa lỗi nhập là thêm một cơ hội thi rồi tự chọn điểm cao hơn.
4. **T_thô giúp tái dựng phép tính và kiểm chứng làm tròn.** Hai tổng thô có thể cùng hiển thị một T; chỉ lưu T sẽ không đủ giải thích đóng góp thành phần hay phát hiện làm tròn trung gian sai.
5. **Không.** P là kết quả công nhận theo quyết định, không phải điểm thi của lớp; phải lưu theo nhánh công nhận và chính sách chuyển đổi tương ứng, không tự tạo điểm thành phần 10 để tính tổng kết.
6. **Phân tách số lần đăng ký đã tính, chờ đủ điểm và bị lỗi, kèm lý do và trạng thái duyệt/công bố.** Hoãn thi được chấp thuận là chờ xử lý hợp lệ, không phải đã trượt; đợt tính không được che khuất các hồ sơ còn chờ.

</details>

## 13. Những câu hỏi phải chốt với cơ sở đào tạo

Trước khi đưa tính năng vào sử dụng, cần có câu trả lời rõ cho các điểm sau:

- Phương án được gán theo học phần, lớp, khóa hay một tổ hợp các đối tượng?
- Có nhiều chương trình cùng học chung lớp thì điều kiện nào dùng chung, điều kiện nào riêng?
- Điểm thành phần phải được duyệt đến mức nào trước khi tính?
- Vắng thi, hoãn thi, miễn đánh giá, vi phạm thi được biểu diễn và xử lý ra sao?
- Lần thi nào được dùng khi có thi bù, thi lại hoặc hủy kết quả?
- So ngưỡng trước hay sau làm tròn? Làm tròn bao nhiêu chữ số và theo cách nào?
- Có điều kiện không đạt hoặc trần điểm độc lập với tổng trọng số không?
- Khi học lại, kết quả của từng lần học được giữ và chọn cho tích lũy thế nào?
- Ai có quyền sửa sau khóa và tính lại sau phúc khảo?
- Khi kết quả thay đổi, các quyết định học vụ phía sau được xem xét lại theo quy trình nào?

Mỗi câu trả lời cần gắn với cơ sở đào tạo, văn bản hoặc quyết định, phiên bản và phạm vi áp dụng. “Trường thường làm như vậy” không đủ để biến thành quy tắc tính điểm.

## Checklist nghiệm thu

- [ ] Mỗi kết quả truy được cơ sở, sinh viên, học phần, lớp, kỳ và đúng lần đăng ký; không dùng hồ sơ danh sách chờ như lần đăng ký chính thức.
- [ ] Hồ sơ lưu chương trình áp dụng cho khóa, quy chế và phương án đã duyệt đúng phạm vi; bản v4 mới hơn không tự thay bản v3 đang gán.
- [ ] KT1 và KT2 đều đủ điều kiện; đồ án được chuẩn hóa đúng thang; có đúng một CK được chọn kèm căn cứ lần thi.
- [ ] Tổng trọng số bằng 100%; điểm ngoài thang bị chặn, không tự co trọng số hoặc ép về giá trị lớn nhất.
- [ ] Phân biệt điểm 0 đã duyệt, chưa nhập, nháp, hoãn thi, miễn thành phần và công nhận tín chỉ; mỗi trạng thái đi đúng nhánh xử lý.
- [ ] Tái tính được T_thô từ điểm nguồn và đóng góp; không làm tròn trung gian; ca 4,95 cho T = 5,0 theo quy tắc giả định.
- [ ] Kiểm tra độc lập ngưỡng CK: ca tổng 6,4 nhưng CK 2,8 phải không đạt/F với lý do, không bị gán C.
- [ ] Lưu gói bằng chứng và kiểm tra phiên bản đầu vào khi ghi; chạy lặp không nhân đôi kết quả hiện hành, thay đổi đồng thời không lọt bản tính cũ.
- [ ] Học lại giữ lần đăng ký cũ; phúc khảo giữ kết quả cũ và quyết định thay thế; công nhận tín chỉ không tạo bộ điểm lớp giả.
- [ ] Tách quyền và trạng thái tính, duyệt, khóa, công bố; bảng điểm công bố khớp đúng phiên bản được duyệt.
- [ ] Kết quả sửa được chuyển sang đánh giá lại điều kiện tiên quyết đúng chương trình; không tự vượt qua thời hạn, trùng lịch, tranh suất cuối hay quy trình danh sách chờ.
- [ ] Báo cáo theo lô liệt kê các hồ sơ hoàn tất, chờ và lỗi cùng lý do; không coi tất cả hồ sơ đã chính thức khi còn thiếu bước duyệt hoặc thiếu điểm.

## 14. Tóm tắt

Một kết quả điểm đáng tin cậy cần trả lời được bốn câu hỏi: **tính cho lần đăng ký nào, dùng dữ liệu nào, theo phương án nào và vì sao đạt hoặc không đạt**.

Tính đúng trọng số nhưng chọn sai lần thi, dùng sai phiên bản, tự đổi điểm thiếu thành 0 hoặc làm tròn sai thứ tự vẫn tạo ra quyết định học vụ sai. Đặc tả tốt phải giữ được cả phép tính, căn cứ chính sách, trạng thái và lịch sử thay đổi.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu khung đánh giá và căn cứ xây dựng quy chế. Khi triển khai, phải xác minh văn bản còn áp dụng, phạm vi đào tạo và quy chế cụ thể của cơ sở; không coi các ngưỡng, ký hiệu hoặc công thức GD-MAU là trích dẫn từ các nguồn này.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học** — Tra cứu nội dung đánh giá, tính điểm học phần và cách cơ sở cụ thể hóa quy định trong quy chế đào tạo; tìm theo số văn bản trên [cổng Bộ GDĐT](https://moet.gov.vn/).
2. **Bộ Giáo dục và Đào tạo, Thông tư 17/2021/TT-BGDĐT về chuẩn chương trình đào tạo; xây dựng, thẩm định và ban hành chương trình đào tạo các trình độ của giáo dục đại học** — Tra cứu yêu cầu liên kết đánh giá kết quả học tập với chương trình và chuẩn đầu ra, làm căn cứ kiểm tra phương án đánh giá được thiết kế cho học phần; tìm theo số văn bản tại [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
3. **European Commission, ECTS Users’ Guide (2015)** — Tra cứu các phần về đánh giá, phân bố điểm và công nhận tín chỉ để phân biệt điểm học phần, tín chỉ và kết quả được công nhận; tìm tài liệu trên [cổng European Education Area](https://education.ec.europa.eu/). Không áp dụng máy móc thang điểm ECTS thành bảng chữ của GD-MAU.

