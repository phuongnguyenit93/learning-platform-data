# Nghiệm thu đăng ký học cải thiện trong lúc có phúc khảo

> **Trọng tâm bài học:** Nghiệm thu cả chuỗi từ đăng ký cải thiện trên điểm còn hiệu lực đến xét lại sau phúc khảo, không chỉ thao tác đăng ký ban đầu. **Nguyên tắc cốt lõi:** Mỗi quyết định phải bám đúng chương trình theo khóa, cơ sở và phiên bản chính sách; điểm mới không cho phép xóa lịch sử, giữ thừa suất hoặc tự đổi nguyện vọng học lại.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi trong hồ sơ cải thiện có phúc khảo.
- Xác định phiên bản kết quả hợp lệ và tính lại điểm `g` từ các lần học thuộc đúng nhóm tương đương của chương trình.
- Áp dụng bảng quyết định để giữ, hủy, chờ đồng ý chuyển loại hoặc mở ngoại lệ tại các mốc thời gian.
- Kiểm chứng tiên quyết, trùng lịch, đăng ký trùng, tranh suất cuối và điều kiện cấp suất từ danh sách chờ.
- Lập bộ bằng chứng nghiệm thu đối soát được trạng thái đăng ký, suất lớp, tín chỉ và khoản phải thu/hoàn tiền.

## 1. Vấn đề cần nghiệm thu

Một sinh viên đã đạt học phần có thể vừa đăng ký học cải thiện, vừa chờ phúc khảo điểm của lần học trước. Kết quả phúc khảo có thể làm thay đổi căn cứ đăng ký: sinh viên không còn cần cải thiện, chuyển sang diện phải học lại, hoặc vẫn đủ điều kiện nhưng không còn chỗ trong lớp mong muốn.

Nghiệm thu không chỉ là kiểm tra nút **Đăng ký** có hoạt động. Cần chứng minh rằng quyết định đăng ký đúng với kết quả học tập đang có hiệu lực, chương trình của khóa, chính sách học vụ và tình trạng lớp tại thời điểm ra quyết định. Đồng thời, việc sửa điểm không được làm mất lịch sử học tập, giữ thừa suất hoặc tạo sai nghĩa vụ học phí.

Bài này tập trung vào nghiệp vụ giáo dục và đào tạo: điều kiện học cải thiện, quan hệ với phúc khảo, suất học, đăng ký và kết quả học tập. Không trình bày lại kỹ thuật BA cơ bản. Toàn bộ cơ sở đào tạo, mã và quy định trong ví dụ là **giả định phục vụ học tập**, không đại diện cho quy định chung của các trường.

## 2. Không trộn các đối tượng học vụ

| Đối tượng | Ý nghĩa trong tình huống | Điều không được suy diễn |
|---|---|---|
| Học phần | `HP-CSDL`, Cơ sở dữ liệu, 3 tín chỉ | Một học phần không phải một lớp cụ thể hay một lần học |
| Lớp học phần | `CSDL-271-A`, một lớp mở trong kỳ `2027-HK1` | Cùng học phần nhưng lớp khác có lịch và sĩ số khác |
| Kỳ học | `2027-HK1`, kỳ chứa lần đăng ký cải thiện mới | Không phải kỳ của kết quả cũ đang phúc khảo |
| Lần đăng ký học | `DK-CU-018` của kỳ `2026-HK2`; `DK-MOI-041` của kỳ `2027-HK1` | Đăng ký mới không ghi đè đăng ký cũ |
| Lần thi | `LT-018-1`, một lần dự thi gắn với lần đăng ký cũ | Học cải thiện không đồng nghĩa đăng ký thêm một lần thi của lớp cũ |
| Kết quả học phần | Điểm tổng kết của `DK-CU-018`, được tính từ các thành phần theo công thức đã áp dụng | Điểm bài thi sau phúc khảo chưa chắc là điểm tổng kết học phần |
| Hồ sơ phúc khảo | `PK-018`, yêu cầu xem lại thành phần thi của `LT-018-1` | Hồ sơ được tiếp nhận chưa có nghĩa điểm đã đổi |
| Phiên bản kết quả | `KQ-018/v3`, sau đó có thể được thay bằng `v4` đã công bố | Không xóa phiên bản trước để giả như điểm mới đã luôn tồn tại |
| Chương trình áp dụng | `CT-CNTT-K2024/v2`, chương trình gắn với khóa của sinh viên | Không lấy chương trình mới nhất cho mọi khóa |

Nếu phúc khảo một thành phần thi, phải đi hết chuỗi: quyết định phúc khảo được phê duyệt → thành phần điểm được sửa → tổng kết học phần được tính lại theo đúng công thức → phiên bản kết quả mới được công bố. Chỉ khi đó điểm tổng kết mới trở thành căn cứ xét đăng ký trong chính sách ví dụ dưới đây.

## 3. Chốt chính sách dùng để đối chiếu

### 3.1. Bộ quy định giả định

Cơ sở đào tạo **Đại học Minh Hòa** dùng chính sách `MH-HV-2027.1` cho đợt đăng ký `2027-HK1`. Sinh viên khóa 2024 ngành CNTT được xét theo `CT-CNTT-K2024/v2`. Chính sách quy định rõ phiên bản này áp dụng cho toàn bộ đợt, kể cả các đợt xét lại trong đợt; không tự chuyển sang chính sách vừa được ban hành giữa chừng nếu không có quyết định chuyển tiếp.

| Mã quy tắc | Quy định của bộ ví dụ |
|---|---|
| P01 | Thang điểm 10; từ 5,0 là đạt. Chỉ được đăng ký cải thiện nếu điểm học phần đang có hiệu lực `g` thỏa `5,0 ≤ g < 8,0` |
| P02 | `g` là điểm cao nhất trong các kết quả tổng kết hợp lệ của các lần học thuộc nhóm học phần được chương trình xác định tương đương. Kết quả đã bị thay thế, hủy hoặc chưa công bố không tham gia |
| P03 | Được đăng ký cải thiện khi đang phúc khảo. Kết quả đã công bố gần nhất vẫn có hiệu lực cho đến khi có phiên bản công bố thay thế |
| P04 | Đủ điểm chưa đủ để vào lớp. Phải còn quyền học, thỏa điều kiện của chương trình, không trùng lịch, không có đăng ký hoạt động trùng nhóm học phần và còn suất |
| P05 | Không còn suất thì được vào danh sách chờ nếu vẫn đủ điều kiện. Danh sách chờ không chiếm suất và không phải đăng ký được xác nhận |
| P06 | Trước mốc khóa đăng ký, kết quả mới làm mất điều kiện cải thiện thì phải xét lại. Nếu `g ≥ 8,0`, hủy đăng ký cải thiện. Nếu không còn kết quả đạt, cần sinh viên đồng ý chuyển sang học lại; không tự đổi loại |
| P07 | Sau mốc khóa, hệ thống không tự đổi loại hoặc hủy lớp đã xác nhận do điểm sửa muộn. Tạo hồ sơ ngoại lệ cho phòng đào tạo; kết quả điểm chính thức mới vẫn được cập nhật |
| P08 | Một học phần chỉ được tính tín chỉ tích lũy một lần. Cải thiện sử dụng kết quả có lợi nhất theo P02, không mặc định lấy điểm lần học mới nhất |
| P09 | Học phần chỉ được công nhận tín chỉ với ký hiệu `CR`, không có điểm số, không thuộc diện cải thiện trong đợt này. Không quy đổi `CR` thành 5,0, 8,0 hoặc 10,0 |
| P10 | Với trường hợp bị hủy theo P06 trước khóa, hủy toàn bộ khoản phải thu của lần đăng ký mới; nếu đã thu tiền thì tạo khoản hoàn hoặc cấn trừ theo quyết định tài chính. Tạo yêu cầu hoàn chưa có nghĩa tiền đã hoàn |

Các ngưỡng điểm, cách chọn điểm, cách xử lý sau khóa và hoàn phí là **lựa chọn của cơ sở đào tạo trong ví dụ**. Khi áp dụng tại cơ sở khác, phải thay bảng này bằng quy định được phê duyệt, ghi rõ phạm vi khóa, bậc học, chương trình, đợt đăng ký, hiệu lực và điều khoản chuyển tiếp.

### 3.2. Mốc nghiệp vụ

- Mở đăng ký: 08:00 ngày 04/01/2027.
- Khóa đăng ký: 17:00 ngày 08/01/2027, múi giờ `Asia/Ho_Chi_Minh`.
- Trước khóa nghĩa là quyết định được hoàn tất **trước** 17:00; từ 17:00 trở đi thuộc nhánh sau khóa.
- Hạn sinh viên đồng ý chuyển sang học lại: 12:00 ngày 08/01/2027. Chỉ tạo yêu cầu chuyển loại khi còn đủ thời gian trước hạn này; nếu điểm hạ được công bố từ hạn đó đến trước khóa thì hủy cải thiện và hướng dẫn đăng ký học lại theo đợt được phép.
- Yêu cầu chuyển loại chưa được đồng ý giữ suất cũ tối đa đến hạn đồng ý; không giữ quá hạn và không phát sinh thêm một suất học lại.

Ngày giờ trên chỉ là dữ kiện kiểm thử. Điểm quan trọng là biết mốc nào kiểm soát quyết định và xử lý đúng ngay tại ranh giới, thay vì so sánh ngày mà bỏ qua giờ hoặc múi giờ.

## 4. Bộ dữ liệu tình huống đủ để nghiệm thu

Đây là bộ dữ liệu riêng của bài, không phải dữ kiện của một hệ thống thực tế.

| Dữ kiện | Giá trị ban đầu |
|---|---|
| Sinh viên | `SV-A`, khóa 2024, ngành CNTT, đang được phép học |
| Chương trình | `CT-CNTT-K2024/v2`; yêu cầu CSDL là 3 tín chỉ |
| Tiên quyết | `HP-LT`, đã đạt 6,0 theo kết quả đang có hiệu lực |
| Kết quả CSDL trước đây | Chỉ có `DK-CU-018`; phiên bản `KQ-018/v3` có điểm tổng kết 6,8, đã công bố |
| Hồ sơ phúc khảo | `PK-018`, đang xử lý bài thi `LT-018-1`; chưa có kết quả tổng kết thay thế |
| Lớp cải thiện mục tiêu | `CSDL-271-A`, kỳ `2027-HK1`, thứ Ba 08:00–10:00, sĩ số tối đa 30 |
| Sĩ số ban đầu | 29 đăng ký đã xác nhận, danh sách chờ rỗng |
| Lịch khác của SV-A | Không giao nhau với bất kỳ buổi bắt buộc nào của lớp A |
| Đăng ký trùng | Không có đăng ký hoạt động của CSDL hoặc học phần cùng nhóm tương đương trong kỳ |
| Khoản phải thu | Khi xác nhận: 3 tín chỉ × 500.000 đồng = 1.500.000 đồng; danh sách chờ không phát sinh khoản này |
| Kết quả mới về sau | Chưa xác định; từng ca kiểm thử sẽ cung cấp điểm tổng kết sau phúc khảo |

Ở đây lịch lớp đã được kiểm tra trên toàn bộ buổi học bắt buộc, không chỉ nhãn “thứ Ba”. Nếu có học bù, thực hành hoặc lịch thi đã chốt mà chính sách xem là xung đột, phải đưa cả các buổi đó vào dữ liệu.

**Mỗi ca dưới đây bắt đầu lại từ bộ dữ liệu ban đầu**, trừ khi ca ghi rõ một chuỗi tiếp diễn. Không cộng dồn số sinh viên, điểm hoặc số chỗ của các ca độc lập.

## 5. Tách bốn quyết định dễ bị nhập làm một

### 5.1. Có được học cải thiện không?

Xét theo `MH-HV-2027.1`, chương trình của khóa và các kết quả học phần đang có hiệu lực. Hồ sơ `PK-018` đang mở không làm mất hiệu lực của điểm 6,8. Tuy nhiên, hồ sơ phúc khảo cũng không phải giấy bảo đảm sinh viên sẽ luôn được học cải thiện sau khi điểm thay đổi.

### 5.2. Có được vào lớp này không?

Ngoài điều kiện cải thiện, cần thỏa tiên quyết, giới hạn đăng ký, lịch và suất của lớp A. Đủ điều kiện học phần nhưng hết suất chỉ tạo quyền vào danh sách chờ theo P05, không tạo quyền được vào lớp ngay.

### 5.3. Có giữ đăng ký khi kết quả phúc khảo đổi không?

Phải tính lại `g` trên toàn bộ kết quả hợp lệ, không chỉ nhìn điểm vừa sửa. Ví dụ, điểm của lần bị phúc khảo giảm từ 6,8 xuống 4,8 nhưng sinh viên vẫn có một lần học khác đạt 7,2 thì `g = 7,2`; sinh viên vẫn ở diện cải thiện, không chuyển sang học lại.

### 5.4. Điểm và tín chỉ nào được dùng về sau?

Đăng ký cải thiện được xác nhận không làm thay đổi điểm ngay. Chỉ khi lần học mới có kết quả hợp lệ, hệ thống mới xét điểm theo P02 và P08. Không cộng thêm 3 tín chỉ cho cùng yêu cầu chương trình. Nếu kết quả mới thấp hơn điểm cũ, bảng điểm chi tiết vẫn lưu cả hai lần; kết quả được dùng để tổng hợp được xác định theo chính sách, không theo thứ tự nhập dữ liệu.

## 6. Trạng thái và bất biến học vụ

### 6.1. Hai vòng đời độc lập

Hồ sơ phúc khảo có thể đi qua:

`DA_TIEP_NHAN → DANG_XU_LY → DA_PHE_DUYET → DA_CONG_BO`

Hồ sơ cũng có thể bị rút hoặc không được chấp nhận theo quy trình của cơ sở. Không ép nó kết thúc chỉ để hoàn tất đăng ký. `DA_PHE_DUYET` chưa đồng nghĩa `DA_CONG_BO` trong bộ chính sách này.

Lần đăng ký mới có các trạng thái liên quan:

- `DA_XAC_NHAN`: chiếm một suất trong lớp; loại đăng ký là `CAI_THIEN` hoặc `HOC_LAI`.
- `DANH_SACH_CHO`: đủ điều kiện nhưng chưa có suất.
- `CHO_DONG_Y_HOC_LAI`: chỉ áp dụng cho đăng ký cải thiện đã xác nhận bị mất căn cứ đạt trước hạn đồng ý; tạm giữ đúng suất cũ, chưa trở thành đăng ký học lại.
- `DA_HUY`: không còn quyền học ở lần đăng ký này, không chiếm suất; giữ lý do hủy.
- `TU_CHOI`: yêu cầu mới không được chấp nhận, không có suất.

Một yêu cầu trên danh sách chờ bị mất điều kiện cải thiện không được chuyển sang trạng thái giữ suất. Hủy yêu cầu cải thiện; nếu sinh viên muốn học lại thì tạo yêu cầu đúng loại theo đợt được phép.

`CAN_XU_LY_NGOAI_LE` là **cờ hoặc hồ sơ xử lý gắn với đăng ký**, không phải trạng thái âm thầm xóa quyền học của đăng ký đã khóa. Trong thời gian phòng đào tạo xử lý, trạng thái học và nghĩa vụ hiện hành phải được hiển thị rõ.

### 6.2. Bất biến phải luôn giữ

1. Mỗi sinh viên có tối đa một đăng ký hoạt động trong nhóm học phần tương đương của kỳ, kể cả đăng ký đang chờ đồng ý chuyển loại.
2. Số suất đã xác nhận cộng số suất đang được giữ hợp lệ không vượt sĩ số tối đa. Danh sách chờ không nằm trong phép cộng.
3. Một lần đăng ký chỉ chiếm tối đa một suất; đổi loại trên chính đăng ký đó không cộng thêm suất.
4. Chỉ kết quả đã công bố và chưa bị thay thế mới được dùng để tính điều kiện. Bản nháp phúc khảo không được dùng.
5. Không được tự chuyển học cải thiện thành học lại khi chưa có sự đồng ý mà P06 yêu cầu.
6. Mọi quyết định phải giải thích được bằng phiên bản chính sách, chương trình, kết quả và tình trạng lớp thực tế tại thời điểm quyết định.
7. Điểm được sửa hợp lệ phải cập nhật đúng kể cả khi cần xử lý ngoại lệ đăng ký; không giữ điểm sai để tránh xử lý lớp.

### 6.3. Sơ đồ xét lại một đăng ký cải thiện đã xác nhận

Sơ đồ bắt đầu khi xác định được kết quả tổng kết công bố thay thế hợp lệ. Nó không thay bước kiểm tra nguồn điểm, không áp dụng cơ chế giữ suất này cho yêu cầu chỉ đang nằm trong danh sách chờ.

```mermaid
flowchart TD
    A["Kết quả tổng kết thay thế đã công bố"] --> B["Tính lại g theo chương trình và chính sách áp dụng"]
    B --> C{"Quyết định hoàn tất trước khóa?"}
    C -->|Không| D["Cập nhật điểm và mở hồ sơ ngoại lệ, không tự đổi đăng ký"]
    C -->|Có| E{"Vùng điểm của g?"}
    E -->|Từ 8,0| F["Hủy cải thiện và giải phóng đúng một suất"]
    E -->|Từ 5,0 đến dưới 8,0| G{"Các điều kiện khác còn đạt?"}
    G -->|Có| H["Giữ đăng ký, suất và cập nhật căn cứ"]
    G -->|Không| F
    E -->|Không còn kết quả đạt| I{"Còn trước hạn đồng ý?"}
    I -->|Không| F
    I -->|Có| J["Chờ đồng ý học lại, giữ đúng suất cũ đến hạn"]
    J --> K{"Đồng ý đúng hạn và đủ điều kiện học lại?"}
    K -->|Có| L["Đổi loại trên lần đăng ký cũ, không tăng suất"]
    K -->|Không hoặc hết hạn| F
    F --> M["Điều chỉnh khoản phải thu, xử lý tiền đã thu"]
    F --> N["Xét lại người chờ trước khi cấp suất trống"]
```

Nhánh “các điều kiện khác” kiểm tra lại quyền học, tiên quyết, đăng ký trùng và lịch theo quy định đã chốt; đây không phải quyền tùy ý đặt thêm điều kiện. Tất cả nhánh đều phải lưu phiên bản kết quả và thời điểm quyết định; hủy đăng ký không đồng nghĩa đã hoàn tất hoàn tiền. Suất đã giải phóng được xét cấp lại độc lập với thời gian hoàn tiền; không bắt người chờ đợi hoàn tiền cho sinh viên bị hủy mới được xét suất.

## 7. Bảng quyết định khi phúc khảo được công bố

Bảng này áp dụng cho kết quả tổng kết đã được công bố thay thế hợp lệ. Việc chỉ nhận thông báo “đã có kết quả” nhưng chưa xác định được phiên bản chính thức không đủ để ra quyết định cuối.

| Trạng thái đăng ký mới | Điều kiện sau khi tính lại | Thời điểm | Kết quả theo chính sách ví dụ |
|---|---|---|---|
| Chưa có đăng ký | `5,0 ≤ g < 8,0` | Đang mở đăng ký | Xét tiếp điều kiện lớp, lịch và suất |
| Chưa có đăng ký | `g ≥ 8,0` | Đang mở đăng ký | Từ chối cải thiện, chỉ rõ ngưỡng và phiên bản kết quả |
| `DA_XAC_NHAN/CAI_THIEN` | `5,0 ≤ g < 8,0` | Trước khóa | Giữ đăng ký nếu các điều kiện khác vẫn đạt; ghi nhận căn cứ mới |
| `DA_XAC_NHAN/CAI_THIEN` | `g ≥ 8,0` | Trước khóa | Hủy cải thiện, giải phóng suất, điều chỉnh khoản phải thu |
| `DA_XAC_NHAN/CAI_THIEN` | Không còn kết quả đạt | Trước hạn đồng ý | Chuyển `CHO_DONG_Y_HOC_LAI`, giữ đúng suất đang có đến hạn |
| `CHO_DONG_Y_HOC_LAI` | Sinh viên đồng ý đúng hạn và đủ điều kiện học lại | Trước hạn đồng ý | Đổi loại sang `HOC_LAI`, xác nhận trên suất cũ, không tạo thêm suất |
| `CHO_DONG_Y_HOC_LAI` | Không đồng ý, hết hạn, hoặc không đủ điều kiện | Trước khóa | Hủy, giải phóng suất và xử lý khoản phải thu theo P10 |
| `DA_XAC_NHAN/CAI_THIEN` | Không còn kết quả đạt | Từ hạn đồng ý đến trước khóa | Hủy cải thiện; không tạo một hạn đồng ý mới vượt quy định |
| `DANH_SACH_CHO` | Vẫn đủ điều kiện cải thiện | Trước khóa | Giữ hàng chờ; có suất mới phải xét lại toàn bộ điều kiện trước khi xác nhận |
| `DANH_SACH_CHO` | Không còn đủ điều kiện cải thiện | Trước khóa | Hủy yêu cầu chờ cải thiện; không có suất để “giải phóng” |
| Đăng ký đã xác nhận và đã khóa | Điều kiện cải thiện thay đổi | Từ mốc khóa | Cập nhật điểm chính thức, gắn hồ sơ ngoại lệ; không tự hủy hoặc đổi loại |
| `DA_HUY` | Điểm về sau lại thuộc vùng cải thiện | Bất kỳ | Không tự phục hồi đăng ký cũ hoặc lấy lại suất đã cấp cho người khác |

Nếu phòng đào tạo cho phép phục hồi hoặc xử lý ngoại lệ, đó là quyết định mới theo thẩm quyền và điều khoản áp dụng, có lý do, căn cứ và thời điểm riêng. Không diễn giải nó thành việc sửa ngược lịch sử để biến quyết định cũ thành chưa từng xảy ra.

## 8. Các ca nghiệm thu trọng tâm

### AC01. Phúc khảo đang mở, điểm cũ vẫn đủ điều kiện

**Cho trước:** Dữ liệu ban đầu; `PK-018` đang xử lý, `KQ-018/v3 = 6,8`; còn một suất lớp A.

**Khi:** SV-A đăng ký cải thiện và quyết định được hoàn tất trước khóa.

**Thì:** Tạo `DK-MOI-041`, loại `CAI_THIEN`, trạng thái `DA_XAC_NHAN`; sĩ số tăng từ 29 lên 30; phát sinh đúng một khoản phải thu 1.500.000 đồng. `PK-018` vẫn tiếp tục xử lý. Quyết định lưu căn cứ `v3`, chương trình `v2` và chính sách `MH-HV-2027.1`.

Không đạt nếu hệ thống từ chối chỉ vì “đang phúc khảo”, hoặc tự đóng hồ sơ phúc khảo sau khi đăng ký thành công.

### AC02. Điểm mới chưa công bố không thay thế điểm cũ

**Cho trước:** Có bản dự kiến tổng kết 8,2 trong hồ sơ phúc khảo, đã phê duyệt nội bộ nhưng chưa công bố; `v3 = 6,8` còn hiệu lực.

**Khi:** SV-A đăng ký.

**Thì:** Xét theo 6,8 như AC01. Không để kết quả nháp rò rỉ sang quyết định. Sau khi 8,2 được công bố thành `v4`, thực hiện nhánh AC03 nếu còn trước khóa.

### AC03. Đã đăng ký, phúc khảo nâng điểm vượt vùng cải thiện

**Cho trước:** AC01 đã hoàn tất; 10:00 ngày 06/01 công bố `KQ-018/v4 = 8,2`, thay thế `v3`.

**Khi:** Xét lại `DK-MOI-041` theo phiên bản mới.

**Thì:** Hủy đăng ký với lý do mất điều kiện cải thiện; sĩ số từ 30 về 29 trước khi xét người chờ; không còn khoản phải thu của đăng ký này. Nếu đã thu 1.500.000 đồng, phải thể hiện khoản đã thu và khoản cần hoàn/cấn trừ, không xóa dấu vết thanh toán. Điểm chính thức là 8,2; tín chỉ tích lũy CSDL vẫn là 3.

Thông báo cho sinh viên cần nói rõ đăng ký bị hủy do kết quả mới, lớp nào bị ảnh hưởng và trạng thái xử lý học phí. Không thông báo “đã hoàn tiền” khi mới lập yêu cầu hoàn.

### AC04. Điểm tăng nhưng vẫn thuộc vùng cải thiện

**Cho trước:** Đăng ký đã xác nhận; trước khóa công bố điểm tổng kết 7,6.

**Thì:** Giữ nguyên đăng ký và một suất đang có; không thu thêm học phí; lưu căn cứ điểm mới. Không tạo đăng ký thứ hai vì coi điểm mới là một lần học mới.

Kiểm tra thêm các biên: 5,0 được xét cải thiện; 7,9 được xét; 8,0 không được xét. Đây là điểm tổng kết chính thức sau làm tròn theo quy chế điểm áp dụng, không tự làm tròn lại ở màn hình đăng ký.

### AC05. Điểm giảm xuống không đạt, sinh viên đồng ý học lại

**Cho trước:** AC01 đã hoàn tất; 09:00 ngày 06/01 công bố `v4 = 4,8`; không còn lần học đạt nào khác.

**Khi:** Hệ thống xét lại; sinh viên đồng ý chuyển sang học lại lúc 10:00 ngày 06/01 và vẫn thỏa các điều kiện học lại của kỳ.

**Thì:** Trước khi đồng ý, đăng ký là `CHO_DONG_Y_HOC_LAI`, không giả là học lại đã xác nhận. Sau khi đồng ý, đổi loại của `DK-MOI-041` sang `HOC_LAI`, trở lại `DA_XAC_NHAN`; sĩ số vẫn là 30. Trong bộ dữ liệu này mức thu học lại bằng mức thu cải thiện nên khoản phải thu vẫn 1.500.000 đồng, không sinh thêm khoản mới.

Nếu hai loại có mức thu khác ở cơ sở thực, phải nghiệm thu riêng phần chênh lệch theo biểu phí và quyết định áp dụng; không suy rằng đổi loại luôn miễn phí.

### AC06. Không đồng ý hoặc hết hạn chuyển loại

**Cho trước:** Tương tự AC05 nhưng sinh viên từ chối; ở nhánh độc lập khác, sinh viên không trả lời đến hạn 12:00 ngày 08/01.

**Thì:** Hủy đăng ký, giải phóng một suất và xử lý khoản phải thu theo P10. Một phản hồi đồng ý lúc 12:00 hoặc muộn hơn không được làm sống lại đăng ký đã hết hạn. Thông báo chỉ rõ cần thực hiện yêu cầu học lại mới trong đợt được phép nếu vẫn có nhu cầu.

Ở một ca độc lập, nếu điểm 4,8 chỉ được công bố lúc 13:00 ngày 08/01 thì áp dụng hủy trước khóa, không giữ suất đến một hạn mới tự đặt ra.

### AC07. Điểm bị phúc khảo giảm nhưng còn một lần đạt khác

**Cho trước:** Bổ sung một lần học hợp lệ khác của cùng nhóm học phần có điểm 7,2; đăng ký cải thiện đã được xác nhận. Lần `DK-CU-018` được sửa xuống 4,8 trước khóa.

**Thì:** `g = 7,2`; giữ loại `CAI_THIEN`. Không chuyển sang học lại chỉ vì lần có phúc khảo bị điểm thấp. Bằng chứng xét lại phải liệt kê được kết quả 7,2 đã tham gia tính `g`.

### AC08. Điểm mới và yêu cầu đăng ký đến gần nhau

**Cho trước:** SV-A đã mở màn hình thấy 6,8. Kết quả 8,2 được công bố trước khi quyết định đăng ký được hoàn tất.

**Thì:** Từ chối cải thiện theo 8,2; không giữ suất và không tạo học phí. Không dùng ảnh chụp điều kiện lúc mở màn hình làm cam kết giữ quyền đăng ký.

Ở thứ tự ngược lại, nếu đăng ký hoàn tất hợp lệ trên `v3` trước khi `v4` được công bố, phải thấy hai quyết định: xác nhận trên `v3`, rồi hủy theo `v4` như AC03. Hai thứ tự có thể khác lịch sử trung gian nhưng kết quả cuối trước khóa phải phù hợp chính sách, không có đăng ký trái điều kiện bị bỏ sót.

### AC09. Hai sinh viên tranh suất cuối

**Cho trước:** Chỉ còn một suất; SV-A và SV-B đều đủ điều kiện, cùng đăng ký gần như đồng thời. SV-B có dữ liệu học tập hợp lệ và không trùng lịch.

**Thì:** Chỉ một người được xác nhận; người còn lại vào danh sách chờ nếu chọn chờ. Sĩ số không vượt 30. Chính sách ví dụ xét thứ tự yêu cầu được hệ thống tiếp nhận hợp lệ; nếu trùng thứ tự thời gian thì dùng số thứ tự tiếp nhận duy nhất của đợt để phân định, không dùng thời gian trên thiết bị sinh viên.

Nếu SV-A được suất rồi bị hủy do điểm 8,2, SV-B chỉ được vào lớp sau bước xét lại điều kiện hiện tại. SV-A không có quyền đòi lại suất nếu kết quả lại được đính chính sau đó.

### AC10. Có suất trống nhưng người đầu hàng chờ đã mất điều kiện

**Cho trước:** SV-A đang đầu danh sách chờ; lớp đầy. Điểm của A được công bố thành 8,2 trước khóa. SV-B đứng kế tiếp và còn đủ điều kiện. Sau đó lớp có một suất trống.

**Thì:** Yêu cầu chờ cải thiện của A bị hủy; cấp suất cho B sau khi kiểm tra lại. Không xác nhận A trước rồi mới hủy chỉ vì bộ phận cấp suất không biết điểm đã đổi. Không giảm sĩ số khi hủy A vì A chưa từng chiếm suất.

Nếu A vẫn đạt điều kiện điểm nhưng phát sinh trùng lịch trong thời gian chờ, cũng không tự xác nhận A. Ghi rõ lý do không được cấp suất theo quy tắc hàng chờ của đợt.

### AC11. Kiểm tra chương trình khóa, tiên quyết và trùng lịch

Ba ca độc lập cần có:

1. Chương trình mới của khóa 2026 không yêu cầu `HP-LT`, nhưng `CT-CNTT-K2024/v2` vẫn yêu cầu. SV-A chưa đạt LT thì phải bị từ chối theo chương trình của A, dù màn hình có lựa chọn chương trình mới.
2. Điểm LT trước đây đạt nhưng được đính chính hợp lệ xuống không đạt trước lúc xác nhận CSDL. Phải xét lại tiên quyết, không dựa vào kết quả kiểm tra cũ. Nếu thay đổi xảy ra sau xác nhận, trước khóa phải xét lại đăng ký; chính sách ví dụ hủy đăng ký không còn tiên quyết. Sau khóa chuyển hồ sơ ngoại lệ.
3. Lớp A có một buổi thực hành bắt buộc giao nhau với lớp đã đăng ký. Phải từ chối yêu cầu lớp A do trùng lịch; theo P05 không đưa một yêu cầu chưa đủ điều kiện vào danh sách chờ. Phúc khảo đang mở không tạo ngoại lệ miễn trùng lịch.

Trong cả ba ca, không được đổi chương trình áp dụng hoặc bỏ điều kiện tiên quyết để “giúp” yêu cầu cải thiện đi qua.

### AC12. Đăng ký trùng và học phần được công nhận tín chỉ

**Nhánh đăng ký trùng:** SV-A đã có đăng ký hoạt động của một lớp khác thuộc nhóm tương đương CSDL trong kỳ. Yêu cầu lớp A phải bị từ chối, dù lớp kia được ghi là học lại còn lớp A được ghi là cải thiện. Nếu đang đổi lớp theo quy trình riêng, chỉ được có một suất hoạt động sau khi chuyển; không coi đổi tên loại đăng ký là cách vượt kiểm soát trùng.

**Nhánh công nhận tín chỉ độc lập:** CSDL đã được công nhận bằng `CR`, không có điểm số và không có lần học đạt bằng điểm trong trường. Theo P09, từ chối yêu cầu cải thiện; không biến CR thành điểm để xét ngưỡng. Hồ sơ phúc khảo của một học phần khác không thay đổi kết luận này. Khi kiểm tra nhóm tương đương, dùng danh mục công nhận thuộc chương trình của khóa, không ghép bằng tên gần giống.

### AC13. Kết quả sửa điểm đến muộn hoặc bị gửi lặp

**Cho trước:** Đã xử lý `v4 = 8,2` và hủy đăng ký đúng một lần.

**Khi:** Nhận lại thông báo `v4`, hoặc nhận thông báo cũ về `v3 = 6,8`.

**Thì:** Không hủy thêm lần nữa, không giải phóng thêm suất, không tạo thêm khoản hoàn, không khôi phục điểm 6,8. Hồ sơ vẫn trỏ đến phiên bản có hiệu lực do nguồn kết quả có thẩm quyền xác nhận. Không chọn phiên bản chỉ theo thời điểm thông báo đến.

Nếu thông báo thiếu mã kết quả hoặc không xác định được quan hệ thay thế, ghi nhận tình trạng chưa đối chiếu được và đưa vào xử lý, không tự đoán điểm nào là chính thức. Đăng ký chưa được coi là đã nghiệm thu xong khi còn mâu thuẫn chưa xử lý.

### AC14. Công bố kết quả đúng mốc khóa và sau khóa

**Cho trước:** Đăng ký cải thiện đã xác nhận; `v4 = 8,2` được công bố lúc 17:00 ngày 08/01.

**Thì:** Đây là nhánh sau khóa. Cập nhật điểm chính thức và tạo hồ sơ ngoại lệ cho phòng đào tạo; đăng ký không tự bị hủy, suất không tự được cấp cho người chờ và khoản phải thu không tự xóa.

Kiểm tra riêng trường hợp phiên bản đã công bố lúc 16:59 nhưng thông báo xử lý chỉ đến lúc 17:01: do đã qua khóa tại lúc ra quyết định xét lại, chuyển hồ sơ ngoại lệ và ghi rõ độ trễ, không tự tạo quyết định hủy lùi thời gian. Trường hợp xử lý hoàn tất lúc 16:59 vẫn thuộc nhánh trước khóa. Bằng chứng phải có cả thời điểm công bố và thời điểm quyết định, không chỉ một nhãn ngày.

### AC15. Kết quả cải thiện về sau và số tín chỉ

**Cho trước:** Phúc khảo kết thúc với điểm 7,6, đăng ký cải thiện được giữ; về sau lần học mới có điểm tổng kết hợp lệ 6,5.

**Thì:** Lưu 7,6 ở lần học cũ và 6,5 ở lần học mới; điểm dùng tổng hợp là 7,6 theo P02, tín chỉ tích lũy CSDL là 3, không phải 6. Nếu một ca độc lập có điểm cải thiện 8,6 thì dùng 8,6, vẫn chỉ 3 tín chỉ.

Nếu học phần đã tham gia một quyết định học vụ trước đó như xét học bổng hoặc xét tốt nghiệp, phải chỉ ra quyết định nào cần được rà soát theo quy trình có thẩm quyền sau sửa điểm; không âm thầm sửa quyết định đã ban hành chỉ vì điểm tổng hợp được tính lại.

## 9. Dấu vết phải đủ để giải thích quyết định

Một dòng “đăng ký thất bại” không đủ làm bằng chứng nghiệm thu. Với mỗi quyết định xác nhận, hủy, chuyển loại hoặc không cấp suất, cần đối chiếu được:

- Sinh viên, kỳ, học phần, nhóm tương đương, lớp và mã lần đăng ký.
- Loại đăng ký trước và sau quyết định; trạng thái trước và sau.
- Cơ sở đào tạo, mã chính sách `MH-HV-2027.1`, chương trình `CT-CNTT-K2024/v2` và quy tắc đã áp dụng.
- Hồ sơ phúc khảo, lần thi và phiên bản kết quả tổng kết liên quan; các kết quả khác đã tham gia chọn `g`.
- Thời điểm công bố, thời điểm kiểm tra/ra quyết định, mốc khóa và hạn đồng ý liên quan.
- Kết quả kiểm tra tiên quyết, trùng đăng ký, trùng lịch và suất lớp tại lúc quyết định.
- Ai hoặc quy trình nào quyết định; sự đồng ý chuyển loại của sinh viên nếu có.
- Biến động suất, khoản phải thu, số tiền đã thu và trạng thái hoàn/cấn trừ nếu có.
- Thông báo nào đã gửi cho sinh viên, nội dung quyết định và trạng thái gửi.

Đây là các bằng chứng nghiệp vụ cần có, không bắt buộc tất cả nằm trên một màn hình. Đối chiếu trên hồ sơ học vụ, danh sách lớp, sổ khoản phải thu và lịch sử kết quả phải ra cùng một câu chuyện. Người có quyền xem hồ sơ học vụ không mặc nhiên có quyền xem thông tin tài chính chi tiết; bộ dữ liệu nghiệm thu nên dùng mã giả như trong bài.

## 10. Đối soát sau mỗi chuỗi xử lý

| Mặt đối soát | Ví dụ kết quả đúng | Lỗi cần phát hiện |
|---|---|---|
| Kết quả học tập | `v4` có hiệu lực, `v3` là lịch sử bị thay thế | Màn hình đăng ký dùng 6,8 còn bảng điểm dùng 8,2 mà không xét lại |
| Quyền học | Đăng ký bị hủy không còn trong danh sách được học | Đã báo hủy nhưng giảng viên vẫn thấy quyền học hoạt động |
| Suất lớp | Hủy một đăng ký đang giữ suất thì giảm đúng một | Cùng một kết quả phúc khảo làm giải phóng suất hai lần |
| Danh sách chờ | Người được cấp suất đã được xét lại điều kiện | Người hết điều kiện vẫn được đôn vì giữ thứ tự cũ |
| Học phí | Khoản phải thu và khoản điều chỉnh truy nguyên được | Xóa khoản thu cũ để che việc đã thanh toán |
| Tín chỉ | CSDL được tính một lần vào yêu cầu chương trình | Cộng cả tín chỉ lần cũ và lần cải thiện |
| Ngoại lệ | Sửa điểm sau khóa có hồ sơ, người xử lý và kết luận | Treo cờ vô thời hạn hoặc tự hủy nhưng không có thẩm quyền |

Nếu một nhánh chỉ hoàn tất một phần, ví dụ đăng ký đã hủy nhưng khoản phải thu chưa điều chỉnh, trạng thái nghiệm thu của **toàn ca** vẫn chưa đạt. Có thể ghi nhận phần đã đúng và lỗi còn lại; không đánh đồng thông báo thao tác thành công với kết quả học vụ và tài chính đã nhất quán.

## Sản phẩm mẫu: biên bản nghiệm thu đầu-cuối

### Kịch bản và đầu vào

Dùng dữ liệu mục 4 và P01–P10. Đây là **một chuỗi tiếp diễn riêng**: lúc 09:00 ngày 04/01, A được xác nhận trên `v3 = 6,8`; A thanh toán đủ 1.500.000 đồng lúc 09:05. Sau đó B đăng ký khi lớp đã đầy và chọn chờ. B thuộc cùng chương trình, có `g = 7,1`, đủ quyền học và tiên quyết, không trùng đăng ký hoặc lịch. B đứng đầu hàng chờ; không có thay đổi nào khác về lớp hoặc điều kiện của B trong chuỗi.

Ngày 06/01 lúc 10:00, `KQ-018/v4 = 8,2` được công bố thay thế `v3`; quyết định xét lại A hoàn tất lúc 10:01. Bộ phận tài chính xử lý hoàn theo P10, đến 15:00 có chứng từ xác nhận hoàn đủ cho A. Mốc hoàn này là dữ kiện giả định của riêng sản phẩm mẫu, không phải thời hạn hoàn tiền chung.

### Đầu ra hoàn chỉnh của biên bản

**Phạm vi:** Đại học Minh Hòa, khóa 2024, `CT-CNTT-K2024/v2`, `MH-HV-2027.1`, `2027-HK1`, lớp `CSDL-271-A`, học phần `HP-CSDL` 3 tín chỉ. **Kết luận:** Đạt tại điểm kiểm tra cuối 15:00 ngày 06/01, với bằng chứng sau:

| Mốc và quyết định | Đăng ký, điểm và tín chỉ của A | Suất và hàng chờ | Đối soát tài chính |
|---|---|---|---|
| 04/01 09:00: xác nhận A theo AC01 | `DK-MOI-041/CAI_THIEN/DA_XAC_NHAN`; căn cứ `v3`; điểm vẫn 6,8, tín chỉ 3 | Số suất sử dụng 29 → 30; chưa có người chờ | Một khoản phải thu của A: 1.500.000 đồng |
| 04/01 09:05: ghi nhận tiền A đã thanh toán; sau đó tiếp nhận B chờ | Không tạo lần đăng ký hoặc kết quả học tập mới cho A vì thanh toán | 30 suất; B chờ không chiếm suất | A đã thu đủ; B chưa có khoản phải thu lớp này |
| 06/01 10:01: hủy A theo AC03 | `DK-MOI-041/DA_HUY`; loại cũ được lưu; `v4 = 8,2` chính thức, `v3` còn lịch sử; tín chỉ vẫn 3 | 30 → 29 đúng một lần; A mất quyền học lớp mới | Khoản phải thu A được điều chỉnh về 0; giữ chứng từ đã thu và khoản phải hoàn 1.500.000 đồng, chưa ghi “đã hoàn” |
| Sau hủy: kiểm tra lại và xác nhận B theo AC09 | Không khôi phục A; ghi riêng căn cứ xác nhận của B | 29 → 30; B rời hàng chờ sau xác nhận hợp lệ | Tạo đúng một khoản phải thu 1.500.000 đồng cho B, không chuyển khoản tiền của A thành tiền B |
| 06/01 15:00: xác nhận hoàn tiền A và đối soát cuối | A vẫn `DA_HUY`; bảng điểm A dùng 8,2 và 3 tín chỉ | Lớp có 30 suất, trong đó có B, không có A | A đã hoàn đủ theo chứng từ; khoản phải hoàn còn 0; nghĩa vụ B độc lập |

**Bộ bằng chứng kèm biên bản:** lịch sử phiên bản `KQ-018` và hồ sơ `PK-018/LT-018-1`; căn cứ quyết định của `DK-MOI-041`; danh sách lớp trước/sau; lịch sử thứ tự hàng chờ và kết quả xét lại B; khoản thu, điều chỉnh, chứng từ hoàn của A và khoản phải thu B. Thông báo mẫu cho A phải phản ánh từng thời điểm: lúc 10:01 là “đã hủy đăng ký, đang xử lý hoàn”, chỉ sau chứng từ 15:00 mới xác nhận “đã hoàn”. Đây là nội dung cần kiểm tra, không phải việc gửi thông báo thật.

### Vì sao thiết kế như vậy và nhánh biên

1. **Tách căn cứ đăng ký khỏi vòng đời phúc khảo:** quyết định ban đầu trên `v3` đúng tại thời điểm đó; không sửa lịch sử thành “đăng ký sai từ đầu” sau khi có `v4`. Điều này giải thích được cả AC01 lẫn AC03.
2. **Tách quyền học khỏi số tiền đã thu:** hủy quyền học giải phóng đúng một suất nhưng không xóa giao dịch thanh toán. Vì vậy hồ sơ phản ánh được khoảng thời gian khoản phải thu bằng 0 nhưng tiền hoàn chưa về.
3. **Xét lại người chờ trước khi cấp suất:** thứ tự của B chỉ là ưu tiên xét, không phải bảo đảm quyền vào lớp. Lưu kiểm tra hiện tại giúp phát hiện trùng lịch hay mất tiên quyết phát sinh trong lúc chờ.
4. **Giữ một yêu cầu chương trình, nhiều lần học:** 8,2 thay thế kết quả của lần học cũ, không tạo thêm 3 tín chỉ hoặc một lần thi giả. Mã lần đăng ký mới và cũ vẫn phân biệt được.

**Nhánh biên độc lập:** nếu `v4 = 8,2` chỉ được công bố lúc 17:00 ngày 08/01 thì không dùng kết luận hủy và hoàn tự động của bảng trên. Giữ đăng ký A đã khóa, không cấp suất của A cho B, cập nhật điểm và mở hồ sơ ngoại lệ có người phụ trách theo AC14; học phí chỉ thay đổi khi có quyết định có thẩm quyền. Tương tự, thông báo lặp về `v4` sau khi hủy ở chuỗi chính không được giải phóng suất hay tạo khoản hoàn lần hai.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cấm cải thiện ngay khi hồ sơ phúc khảo đang mở, hoặc dùng điểm nháp 8,2 | Nhầm trạng thái hồ sơ với hiệu lực điểm; từ chối sai quyền đăng ký trên 6,8 | Sai: “đang phúc khảo nên khóa”. Đúng: dùng `v3` đã công bố theo P03, chỉ xét lại khi có phiên bản công bố thay thế |
| Chuyển A thành học lại vì lần bị sửa còn 4,8 dù có lần khác đạt 7,2 | Chỉ đọc một lần học; phân loại sai và có thể áp nghĩa vụ học lại không cần thiết | Tập hợp kết quả hợp lệ theo nhóm tương đương của chương trình; tính `g = 7,2`, giữ cải thiện nếu các điều kiện khác đạt |
| Tự chuyển loại hoặc tạo đăng ký học lại thứ hai | Bỏ bước đồng ý và không phân biệt đổi loại với đăng ký mới; tăng suất hoặc thu hai lần | Giữ `DK-MOI-041/CHO_DONG_Y_HOC_LAI` đến đúng hạn; chỉ đổi loại trên cùng đăng ký khi đồng ý hợp lệ và đủ điều kiện |
| Cấp suất cuối cho cả A và B, hoặc đôn người chờ bằng kết quả kiểm tra cũ | Tách quyết định cấp suất khỏi kiểm tra sức chứa/điều kiện hiện tại; lớp vượt 30 hoặc có người không đủ quyền học | Chứng minh chỉ một xác nhận chiếm suất cuối; người còn lại chờ nếu chọn; trước mỗi lần đôn phải xét lại điểm, quyền học, tiên quyết, đăng ký trùng và lịch |
| Xử lý thông báo cũ 6,8 như điểm chính thức hoặc hủy lại khi nhận `v4` lặp | Chọn theo thứ tự nhận tin thay vì quan hệ thay thế; phục hồi sai quyền học hoặc trừ hai suất | Đối chiếu mã kết quả và phiên bản với nguồn có thẩm quyền; quyết định đã áp dụng `v4` không được tác động suất/tài chính lần nữa |
| Báo “đã hoàn” ngay khi hủy khoản phải thu | Nhầm nghĩa vụ phải thu với dòng tiền đã thu; sinh viên có thể chưa nhận tiền dù màn hình báo xong | Ghi riêng khoản điều chỉnh, khoản cần hoàn và trạng thái thực hiện; chỉ xác nhận hoàn khi có chứng từ hoàn thành |
| Dùng chương trình mới cho mọi khóa, đổi `CR` thành điểm hoặc tự hủy sau khóa | Bỏ phạm vi chính sách và loại kết quả; mất căn cứ kiểm chứng học vụ, tín chỉ hoặc quyền học đã khóa | Chốt cơ sở–khóa–chương trình–phiên bản áp dụng; `CR` không có điểm nên áp P09; tại/sau khóa mở ngoại lệ theo P07, không tự hồi tố quyết định |

## Bài thực hành

Dùng P01–P10 và các mốc ở mục 3; năm bài **độc lập**, không cộng dồn đăng ký, suất hoặc tiền. Các điều kiện không nêu thay đổi giữ theo mục 4.

1. **Cơ bản, chọn căn cứ điểm:** A đã xác nhận cải thiện. Lúc 09:00 ngày 07/01, lần học cũ bị sửa thành 4,6; A còn một lần học khác cùng nhóm học phần đạt 7,0 đã công bố và chưa bị thay thế. Hãy ghi `g`, loại và trạng thái đăng ký sau xét lại, có cần đồng ý học lại không và căn cứ cần lưu.
2. **Cấp suất từ hàng chờ:** Lớp A đủ 30 người; SV-A đứng đầu hàng chờ với điểm cũ 6,8. Trước khóa công bố 7,8; đồng thời một người rút lớp. Hãy lập danh sách điều kiện cần xét lại, quyết định nếu tất cả đều đạt và biến động suất/hàng chờ. Nêu kết luận nếu phát hiện một buổi thực hành bắt buộc trùng lịch.
3. **Đối soát hoàn tiền:** A đã xác nhận và thanh toán 1.500.000 đồng. Trước khóa điểm được nâng thành 8,0; đăng ký bị hủy nhưng mới lập yêu cầu hoàn. Hãy lập ba dòng kết quả cho khoản phải thu, tiền đã thu và tiền cần hoàn; viết một câu trạng thái phù hợp gửi sinh viên và nêu bằng chứng còn thiếu để kết luận đã hoàn.
4. **Chuỗi tranh suất và tin cũ:** A và B cùng tranh suất cuối; A được xác nhận hợp lệ trên 6,8, B chọn chờ. Trước khóa A bị hủy vì `v4 = 8,2`; B được kiểm tra lại, đủ mọi điều kiện và được cấp suất. Cuối cùng nhận thông báo cũ `v3 = 6,8` của A. Hãy lập lịch sử quyết định, chỉ rõ ai có suất cuối và hai bất biến cần kiểm chứng sau thông báo cũ.
5. **Ngoại lệ tổng hợp sau khóa:** A đã xác nhận cải thiện và đã thanh toán đủ; không có lần đạt khác. Điểm 4,6 được công bố và xử lý lúc 17:01 ngày 08/01. Hãy viết kết quả nghiệm thu dự kiến cho điểm, loại/trạng thái đăng ký, suất, học phí; liệt kê nội dung tối thiểu của hồ sơ ngoại lệ và điều kiện để kết luận hồ sơ đã xử lý xong. Không giả định đã có quyết định của phòng đào tạo.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. `g = 7,0`; giữ `CAI_THIEN/DA_XAC_NHAN`, không yêu cầu đồng ý học lại vì vẫn còn kết quả đạt trong vùng cải thiện. Lưu phiên bản tổng kết mới có điểm 4,6, liên kết với phiên bản cũ đã bị thay thế và kết quả hợp lệ 7,0 đã tham gia chọn `g`, cùng chương trình và chính sách; không chỉ lưu lần bị sửa.
2. Chưa thể cấp ngay chỉ từ điểm và suất trống. 7,8 còn trong vùng cải thiện nhưng phải xét lại quyền học, chương trình khóa, tiên quyết, đăng ký trùng và toàn bộ lịch bắt buộc hiện tại. Nếu đều đạt: số suất 30 → 29 do người rút rồi 29 → 30 khi xác nhận A; hàng chờ giảm một, phát sinh đúng một khoản phải thu cho A. Nếu trùng thực hành, không xác nhận A; ghi lý do không cấp suất theo quy tắc hàng chờ của đợt, không miễn trùng lịch vì đang phúc khảo.
3. Khoản phải thu được điều chỉnh về 0 theo P10; giữ lịch sử 1.500.000 đồng đã thu; khoản cần hoàn/cấn trừ là 1.500.000 đồng và còn đang xử lý. Câu phù hợp: “Đăng ký cải thiện đã hủy do điểm mới 8,0; khoản 1.500.000 đồng đã thu đang được xử lý hoàn theo quyết định tài chính.” Chưa thể nói đã hoàn vì thiếu bằng chứng hoàn/cấn trừ hoàn tất tương ứng; hủy khoản phải thu không tự chuyển tiền về cho A.
4. Lưu bốn bước: xác nhận A trên `v3` → hủy A theo `v4` → xét lại và xác nhận B từ hàng chờ → nhận tin cũ nhưng không tạo quyết định đảo ngược. B giữ suất; A không tự phục hồi vì `v3` đã bị thay thế. Hai bất biến cần kiểm chứng: suất sử dụng vẫn 30, không tăng/giảm lần nữa; đăng ký A vẫn hủy và không có khoản hoàn lặp. Có thể đối chiếu thêm bảng điểm vẫn dùng 8,2.
5. Cập nhật kết quả chính thức 4,6 và mở hồ sơ ngoại lệ theo P07. Chưa tự chuyển A thành học lại, chưa tự hủy đăng ký cải thiện đã khóa, chưa giải phóng suất hoặc điều chỉnh/hoàn học phí. Hồ sơ phải có mã sinh viên/lần đăng ký/lần thi, liên kết phúc khảo và phiên bản kết quả, cơ sở–khóa–chương trình–chính sách, thời điểm công bố và quyết định so với mốc khóa, trạng thái quyền học/suất/tài chính, người phụ trách và vấn đề cần quyết định. Chỉ kết luận ngoại lệ đã xử lý xong khi có kết luận đúng thẩm quyền và bằng chứng thực hiện, đối soát tương ứng; việc mở hồ sơ chỉ chứng minh đã tiếp nhận ngoại lệ.

</details>

## Câu hỏi tự kiểm tra

1. Học cải thiện có phải là thêm một lần thi vào lần đăng ký cũ không? Cần dùng những mã nào để phân biệt?
2. Tại sao phúc khảo đã được phê duyệt nội bộ chưa đủ để thay căn cứ đăng ký?
3. Vì sao kiểm tra điều kiện lúc mở màn hình không phải cam kết giữ quyền vào lớp?
4. Hạn đồng ý chuyển học lại và mốc khóa đăng ký kiểm soát hai việc khác nhau như thế nào?
5. Tại sao không thể suy điểm cải thiện và cộng thêm tín chỉ từ một kết quả công nhận `CR`?
6. Một ca đã hủy đúng đăng ký nhưng học phí chưa điều chỉnh có được kết luận nghiệm thu toàn ca đạt không? Việc điểm mới liên quan quyết định tốt nghiệp đã ban hành cần xử lý ra sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Cải thiện tạo lần đăng ký học mới cho một lớp của kỳ mới; lần thi là đối tượng gắn với lần đăng ký tương ứng. Phân biệt mã học phần, lớp, kỳ, `DK-CU-018`, `DK-MOI-041`, `LT-018-1` và `PK-018` để không ghi đè lịch sử.
2. Vì P03 chọn kết quả tổng kết đã công bố, không chọn bản dự kiến hoặc chỉ mới phê duyệt. Cần sửa đúng thành phần thi, tính lại tổng kết theo công thức và công bố phiên bản thay thế; nếu chưa đủ chuỗi thì căn cứ cũ còn hiệu lực.
3. Điểm, tiên quyết, lịch, đăng ký trùng và suất có thể đổi trước khi quyết định hoàn tất. Bởi vậy quyết định phải dựa trên điều kiện hiện tại và lưu căn cứ tại lúc ra quyết định, không coi ảnh chụp màn hình trước đó là quyền đã được cấp.
4. Hạn 12:00 ngày 08/01 kiểm soát việc chấp nhận đồng ý chuyển loại và giữ suất chờ đồng ý; đúng hạn đó đã là hết hạn theo dữ liệu bài. Mốc 17:00 kiểm soát ranh giới xét lại tự động trước khóa với xử lý ngoại lệ sau khóa; còn trước 17:00 không có nghĩa được gia hạn đồng ý.
5. `CR` chứng minh công nhận tín chỉ nhưng không cung cấp điểm số để xét vùng 5,0 đến dưới 8,0; P09 không cho cải thiện trường hợp chỉ có `CR`. Tín chỉ của cùng yêu cầu chương trình chỉ tích lũy một lần, không nhân theo số lần học hoặc số quyết định công nhận.
6. Chưa đạt toàn ca vì học vụ và tài chính còn không nhất quán; phải ghi rõ phần đúng và lỗi còn lại. Với quyết định tốt nghiệp đã ban hành, xác định quyết định bị ảnh hưởng và chuyển quy trình rà soát có thẩm quyền, không âm thầm sửa quyết định cũ chỉ vì bảng điểm đã tính lại.

</details>

## Checklist nghiệm thu

Chỉ kết luận đạt khi từng tiêu chí dưới đây có bằng chứng; đây là checklist nghiệm thu nghiệp vụ của bài, không thay QA liên bài hay quyết định xuất bản.

- [ ] Đối chiếu đúng cơ sở, khóa, chương trình `CT-CNTT-K2024/v2` và phiên bản chính sách `MH-HV-2027.1`; không tự thay bằng bản mới hơn.
- [ ] Xác minh điểm dùng xét đăng ký đã công bố và chưa bị thay thế; phúc khảo đang mở hoặc mới phê duyệt không tự đổi căn cứ điểm.
- [ ] Phân biệt mã học phần, lớp, kỳ, lần đăng ký, lần thi và phiên bản kết quả; đăng ký cải thiện không ghi đè lần học cũ.
- [ ] Kiểm tra các biên 5,0; 7,9; 8,0, nhiều lần học và `CR`; chọn đúng `g`, không quy đổi `CR` thành điểm.
- [ ] Chứng minh từ chối đúng ca thiếu tiên quyết, trùng lịch bắt buộc hoặc trùng đăng ký nhóm tương đương, kể cả khi đang phúc khảo.
- [ ] Chứng minh tranh suất cuối chỉ có một xác nhận; người chờ không chiếm suất và được xét lại toàn bộ điều kiện khi cấp suất.
- [ ] Kiểm chứng chuyển sang học lại có đồng ý trước hạn, giữ đúng một suất, không thu lặp; từ chối/hết hạn giải phóng đúng suất đang giữ.
- [ ] Đối chiếu thông báo lặp hoặc đến sai thứ tự không hủy thêm, hoàn thêm hay phục hồi phiên bản kết quả đã bị thay thế.
- [ ] Chạy ca trước khóa, đúng khóa và sau khóa, cả công bố trước nhưng xử lý sau khóa; hồ sơ ngoại lệ có người phụ trách và kết luận truy nguyên được.
- [ ] Đối soát bảng điểm, danh sách lớp, 3 tín chỉ tích lũy, khoản phải thu và tiền hoàn/cấn trừ; thông báo phản ánh đúng trạng thái đã hoàn tất, không báo hoàn khi mới yêu cầu.

## Tổng kết

Nguyên tắc chốt: **được đăng ký trên căn cứ hợp lệ ở thời điểm trước không có nghĩa được bỏ qua kết quả phúc khảo mới; kết quả mới cũng không cho phép xóa lịch sử hoặc tự ý đổi nguyện vọng học tập của sinh viên.**

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu khung đào tạo, công nhận tín chỉ và quản trị phúc khảo. P01–P10, ngưỡng 8,0, mốc khóa và cách hoàn phí trong bài là quy định giả định; khi nghiệm thu thực tế phải bổ sung quy chế đào tạo, phúc khảo và biểu phí có hiệu lực của chính cơ sở, đúng khóa/chương trình và điều khoản chuyển tiếp. Dẫn trang chính thức ở cấp gốc để tra đúng tên tài liệu, không suy đoán đường dẫn văn bản.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra các nội dung về đăng ký học tập, đánh giá kết quả học tập và trách nhiệm cụ thể hóa quy định của cơ sở đào tạo để xác định căn cứ nghiệm thu cải thiện/học lại. Cổng chính thức: [Bộ GDĐT](https://moet.gov.vn/).
2. **QAA — UK Quality Code for Higher Education, Advice and Guidance: Concerns, Complaints and Appeals.** Tra nguyên tắc minh bạch quy trình khiếu nại/phúc tra học thuật và giải thích kết quả xử lý; dùng tham chiếu quản trị, không thay quy chế phúc khảo Việt Nam hoặc tự tạo quyền giữ suất. Nguồn chính thức: [QAA](https://www.qaa.ac.uk/).
3. **European Commission — ECTS Users’ Guide (2015).** Tra phần tích lũy, chuyển đổi và công nhận tín chỉ cùng hồ sơ kết quả học tập để phân biệt điểm của lần học với tín chỉ được công nhận; không suy quy tắc chọn điểm cải thiện của Minh Hòa từ ECTS. Nguồn chính thức: [European Education Area](https://education.ec.europa.eu/).

