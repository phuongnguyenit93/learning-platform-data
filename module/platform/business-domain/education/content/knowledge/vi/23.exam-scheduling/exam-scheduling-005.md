# Kiểm tra trùng lịch thi của từng sinh viên

> **Trọng tâm bài học:** Kiểm tra lịch trên từng nghĩa vụ dự thi có hiệu lực của sinh viên, bao gồm cả thi lại, thành phần thi và thời lượng cá nhân. **Nguyên tắc cốt lõi:** Chỉ kết luận sau khi đã kiểm tra giao nhau, chuyển tiếp và ngưỡng học vụ trên đúng chương trình áp dụng cho khóa, phiên bản chính sách và bộ dữ liệu sẽ công bố.

## Mục tiêu học tập

- Phân biệt trùng thời gian, thiếu thời gian chuyển địa điểm và quá tải số bài thi trong ngày.
- Xác lập tập sinh viên thực sự phải dự từng thành phần thi từ lần đăng ký, lần thi và quyết định có hiệu lực.
- Gắn kết quả kiểm tra với chương trình áp dụng cho khóa và phiên bản chính sách của cơ sở đào tạo.
- Xác định phạm vi cần kiểm tra lại khi đổi ca, chuyển nhóm thi, có đăng ký bổ sung hoặc thay đổi điều kiện dự thi.
- Lập bằng chứng đủ rõ để phòng đào tạo xử lý mà không che khuất xung đột còn tồn tại.

## 1. Mục tiêu và phạm vi

Một kế hoạch thi có thể không trùng phòng, không trùng cán bộ coi thi nhưng vẫn khiến một sinh viên phải dự hai bài thi cùng lúc. Vì vậy, kiểm tra lịch thi theo sinh viên phải xuất phát từ **nghĩa vụ dự thi cụ thể của từng người**, không chỉ từ danh sách học phần hay các lớp học phần.

Bài này tập trung vào việc xác định ai phải dự ca thi nào, phát hiện các nghĩa vụ không thể thực hiện đồng thời và đánh giá lịch sau mỗi thay đổi. Nội dung thuộc nghiệp vụ quản lý đào tạo của `BUSINESS_DOMAIN_EDUCATION`, ở điểm nối giữa đăng ký học phần, điều kiện dự thi, kế hoạch thi và xử lý kết quả học tập. Kiểm tra phòng, cán bộ coi thi hoặc bảo mật đề thi là các kiểm tra liên quan nhưng không thay thế kiểm tra theo sinh viên.

**Lưu ý về chính sách:** mọi mã trường, chương trình, ngưỡng và tình huống dưới đây đều là ví dụ học tập giả định. Không coi chúng là quy chế chung cho mọi cơ sở đào tạo hoặc là quy định pháp luật hiện hành.

## 2. Những đối tượng không được đánh đồng

| Đối tượng | Ý nghĩa trong kiểm tra lịch thi |
|---|---|
| Học phần | Đơn vị học thuật, ví dụ Cơ sở dữ liệu. Một học phần có thể được mở nhiều lớp và tổ chức nhiều đợt thi. |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ học. Nhiều lớp có thể thi chung hoặc được chia thành nhiều nhóm thi. |
| Kỳ học | Ngữ cảnh đào tạo của lần mở lớp và đăng ký. Ngày thi có thể nằm ngoài khoảng giảng dạy của kỳ hoặc trùng đợt thi của kỳ khác. |
| Lần đăng ký học phần | Việc một sinh viên đăng ký một lớp học phần cụ thể. Học lại tạo lần đăng ký mới; không sửa lần đăng ký cũ thành lần mới. |
| Lần thi | Một lần đánh giá gắn với lần đăng ký và loại thi tương ứng theo chính sách, như lần đầu, thi lại hoặc thi bổ sung. |
| Ca thi | Khoảng thời gian và hình thức tổ chức thi. Một ca có thể phục vụ nhiều lớp học phần, nhiều phòng hoặc nhiều nhóm. |
| Nghĩa vụ dự thi | Việc một sinh viên phải có mặt ở thành phần thi xác định của một lần thi. Đây là đơn vị trung tâm để đối chiếu thời gian. |
| Thành phần thi | Phần viết, thực hành, vấn đáp hoặc phần đánh giá khác. Một lần thi có thể có nhiều thành phần diễn ra ở các thời điểm khác nhau. |

Ví dụ, sinh viên học lại Cơ sở dữ liệu có `REG-2027-021`, khác với lần đăng ký không đạt `REG-2026-118`. Lần thi đầu của đăng ký học lại có thể mang số thứ tự 1 trong lần đăng ký mới, dù sinh viên đã từng thi học phần này trước đó. Phải lưu khóa định danh lần đăng ký và lần thi; cụm từ “thi lần 2 môn Cơ sở dữ liệu” không đủ chính xác.

Quan hệ khái niệm nên được hiểu như sau:

```mermaid
flowchart TD
    SV["Sinh viên"] --> DK["Lần đăng ký học phần"]
    DK --> LHP["Lớp học phần"]
    LHP --> HP["Học phần"]
    LHP --> KY["Kỳ học"]
    DK --> LT["Lần thi"]
    LT --> NV["Nghĩa vụ dự thi theo thành phần"]
    NV --> NHOM["Nhóm được phân"]
    NHOM --> CA["Ca thi trong phiên bản kế hoạch"]
```

Hai sinh viên học cùng học phần chưa chắc dự cùng ca. Ngược lại, hai lớp học phần khác nhau có thể được ghép vào một ca chung. Không nhân mọi sinh viên đăng ký học phần với mọi ca thi của học phần đó vì sẽ tạo ra xung đột giả.

## 3. Chốt phạm vi chính sách trước khi kết luận

### 3.1. Chính sách thuộc về cơ sở đào tạo và phiên bản

Một kết quả “không trùng lịch” chỉ có nghĩa khi biết đã kiểm tra theo bộ quy tắc nào. Hồ sơ áp dụng cần thể hiện:

- Cơ sở đào tạo, đơn vị tổ chức kỳ thi và cơ sở học tập liên quan.
- Mã, phiên bản, thời gian hiệu lực và đối tượng áp dụng của quy định thi.
- Chương trình đào tạo áp dụng cho từng khóa và các quyết định chuyển chương trình có hiệu lực đối với sinh viên.
- Phiên bản kế hoạch thi, mốc dữ liệu đăng ký, danh sách dự thi và quyết định miễn hoặc hoãn thi được dùng.
- Múi giờ, cách tính thời lượng thi, thời điểm phải có mặt và nguyên tắc tính thời gian chuyển địa điểm.

Chương trình áp dụng cho khóa giúp xác định nghĩa vụ học tập và căn cứ công nhận tín chỉ, học lại hoặc học phần thay thế. Quy chế thi quyết định điều kiện dự thi và cách xử lý lịch. Không mặc nhiên lấy chương trình mới nhất của trường thay cho chương trình đang áp dụng cho sinh viên; cũng không mặc nhiên lấy phiên bản quy chế hiện tại áp ngược cho mọi khóa.

Nếu thiếu quy tắc để xác định phiên bản áp dụng, kết quả phải là **chưa đủ căn cứ**, không tự chọn phiên bản thuận tiện để lịch vượt qua kiểm tra.

### 3.2. Bộ quy tắc minh họa

Trong ví dụ xuyên suốt, dùng cơ sở giả định `CSĐT-MH`, quy định `THI-2027.1`, chương trình `CT-CNTT-K25-v2` áp dụng cho khóa 2025:

| Quy tắc | Nội dung minh họa |
|---|---|
| R1 | Một sinh viên không được có hai khoảng bắt buộc có mặt giao nhau. |
| R2 | Giữa hai nghĩa vụ liên tiếp, cần đủ thời gian di chuyển theo hướng đi và thêm 15 phút chuẩn bị. Cùng cơ sở có thời gian di chuyển bằng 0. |
| R3 | Trên hai lần thi khác nhau trong một ngày địa phương là cảnh báo quá tải, không tự động coi là trùng thời gian. Các thành phần của cùng một lần thi được tính là một lần cho quy tắc này. |
| R4 | Chỉ các phương án ca thi được chọn trong cùng một phiên bản kế hoạch mới được kiểm tra như những nghĩa vụ đồng thời tồn tại. |
| R5 | Không công bố khi còn xung đột bắt buộc hoặc dữ liệu ảnh hưởng kết luận chưa được xác minh. Cảnh báo quá tải phải có xử lý theo thẩm quyền. |

Ở cơ sở khác, số bài thi tối đa mỗi ngày có thể là điều kiện bắt buộc thay vì cảnh báo. Thời gian chuẩn bị có thể được thể hiện bằng giờ tập trung trước thi, không phải cộng cố định sau mỗi bài. Phải chốt cách mô hình hóa để không cộng một yêu cầu hai lần.

## 4. Dữ liệu đầu vào phải đủ đến mức từng nghĩa vụ dự thi

| Nhóm dữ liệu | Thông tin tối thiểu | Lỗi cần phát hiện |
|---|---|---|
| Sinh viên | Mã định danh ổn định, cơ sở, khóa, chương trình đang áp dụng | Dùng họ tên thay mã; không xác định được chương trình áp dụng |
| Đăng ký | Mã lần đăng ký, lớp học phần, kỳ học, trạng thái và thời điểm hiệu lực | Gộp đăng ký học lại với đăng ký cũ; lấy danh sách chờ thành đăng ký đã được chấp nhận |
| Điều kiện dự thi | Quyết định đủ điều kiện, chưa chốt, miễn, hoãn hoặc bị đình chỉ theo chính sách | Coi chưa chốt là chắc chắn không thi |
| Lần thi | Mã lần thi, mã lần đăng ký, loại thi, thành phần bắt buộc | Gộp thi lại với thi lần đầu hoặc bỏ sót phần thực hành |
| Phân nhóm | Nghĩa vụ nào được phân vào nhóm nào, nhóm thay thế hay nhóm bắt buộc bổ sung | Gán đồng thời mọi nhóm lựa chọn; một người chưa được phân nhóm |
| Ca thi | Mã ca, ngày giờ đầy đủ, múi giờ, hình thức, địa điểm, trạng thái | Chỉ có giờ mà thiếu ngày; ca trực tuyến không có căn cứ về thời gian bắt buộc tham gia |
| Ngoại lệ | Quyết định đã duyệt, hiệu lực, người có thẩm quyền, phạm vi được thay đổi | Dùng đơn xin hoãn chưa duyệt để loại người khỏi ca |
| Phiên bản | Phiên bản kế hoạch và mốc chốt danh sách, chính sách, dữ liệu liên quan | Trộn ca cũ đã hủy với ca mới; dùng kết quả kiểm tra trước khi danh sách đổi |

### 4.1. Xác định ai thực sự phải thi

Danh sách đăng ký học phần là nguồn ban đầu, không phải kết luận cuối về danh sách dự thi. Cần đối chiếu với điều kiện dự thi và quyết định có hiệu lực:

- Đăng ký đã hủy hoặc rút hợp lệ: xử lý nghĩa vụ thi theo quy định và ngày hiệu lực; không chỉ nhìn trạng thái hiện tại mà bỏ qua lịch sử.
- Danh sách chờ: chưa tạo nghĩa vụ thi chính thức chỉ vì có tên trong hàng đợi. Nếu được nhận vào học phần muộn, phải phát sinh bước đánh giá lại lịch thi.
- Học lại: kiểm tra lần đăng ký mới và lần thi của lần đăng ký đó. Không đưa các ca thi cũ đã kết thúc vào lịch tương lai.
- Thi lại hoặc thi bổ sung: có thể xuất hiện cùng đợt thi của học kỳ sau nên không được lọc duy nhất theo kỳ học hiện tại.
- Công nhận tín chỉ: chỉ loại nghĩa vụ thi khi có quyết định có hiệu lực và chính sách xác định quyết định đó thực sự miễn nghĩa vụ tương ứng. Không suy ra miễn thi từ một hồ sơ đang chờ xét.
- Phúc khảo: việc nộp đơn chưa tự động hủy nghĩa vụ thi lại. Nếu kết quả phúc khảo làm thay đổi nghĩa vụ, phải có quyết định và cập nhật danh sách thi rõ ràng.
- Điều chỉnh hỗ trợ cá nhân: thời lượng kéo dài hoặc giờ bắt đầu riêng có thể làm phát sinh trùng lịch dù ca chuẩn không trùng. Chỉ dùng thông tin thời gian cần thiết; không đưa lý do sức khỏe vào báo cáo phổ thông.

### 4.2. Chưa chốt danh sách không đồng nghĩa lịch đã an toàn

Trong giai đoạn lập kế hoạch, có thể kiểm tra cả tập đủ điều kiện đã xác nhận và tập có khả năng phải thi nhưng còn chờ quyết định. Hai tập cần được gắn nhãn riêng:

- **Đã xác nhận:** dùng để kết luận xung đột chính thức tại mốc dữ liệu.
- **Tạm tính:** dùng để phát hiện rủi ro cần xác minh; chưa được công bố như một kết luận đầy đủ cho toàn bộ sinh viên.
- **Đã được loại có căn cứ:** lưu quyết định và hiệu lực để giải thích vì sao không còn nghĩa vụ.

Nếu còn người chưa được phân ca hoặc chưa có quyết định điều kiện dự thi, phải báo thiếu dữ liệu. Một danh sách kiểm tra rỗng không chứng minh cả đợt thi không trùng.

## 5. Các loại vấn đề và cách nhận diện

### 5.1. Giao nhau về thời gian

Biểu diễn khoảng bắt buộc có mặt bằng `[bắt đầu, kết thúc)`: có tính thời điểm bắt đầu, không tính thời điểm kết thúc. Hai khoảng A và B giao nhau khi:

```text
A.bắt_đầu < B.kết_thúc
và
B.bắt_đầu < A.kết_thúc
```

Khoảng 08:00–09:30 và 09:30–11:00 không giao nhau theo định nghĩa này. Tuy nhiên, chúng vẫn có thể vi phạm thời gian chuẩn bị hoặc di chuyển.

Phải phân biệt giờ làm bài với khoảng bắt buộc có mặt. Nếu ca 09:30 yêu cầu tập trung lúc 09:15 thì khoảng kiểm tra có thể bắt đầu từ 09:15 theo chính sách. Tương tự, phần nộp bài bắt buộc hoặc thời lượng được điều chỉnh cần được đưa vào khoảng tương ứng. Không dùng thời lượng chuẩn của học phần thay cho thời lượng đã phê duyệt của từng người.

Các ca trực tuyến có thời gian tham gia bắt buộc vẫn gây trùng như ca trực tiếp. Với bài làm không đồng bộ trong một cửa sổ nhiều ngày, không coi toàn bộ cửa sổ là thời gian chiếm dụng liên tục; cần mô hình hóa thời lượng, hạn nộp và quy tắc lựa chọn giờ làm nếu cơ sở đào tạo yêu cầu kiểm tra khả năng bố trí.

### 5.2. Thiếu thời gian chuyển tiếp

Sau khi xác định hai nghĩa vụ liên tiếp không giao nhau, tính:

```text
Khoảng trống = B.bắt_đầu - A.kết_thúc
Thời gian cần = Di_chuyển(A.địa_điểm, B.địa_điểm, thời_điểm)
                 + Phần_đệm_theo_chính_sách
Vi phạm khi Khoảng trống < Thời gian cần
```

Thời gian đi từ A đến B có thể khác B đến A. Không tự suy thời gian đi từ khoảng cách đường thẳng. Nếu chưa biết địa điểm dự thi trực tuyến hoặc dữ liệu chuyển cơ sở, ghi nhận chưa đủ dữ liệu thay vì gán bằng 0.

Với bộ quy tắc minh họa, hai ca cùng cơ sở nối nhau lúc 09:30 vẫn thiếu 15 phút chuẩn bị. Nếu giờ tập trung đã được đưa vào khoảng bắt buộc có mặt, chỉ bổ sung phần đệm còn lại được quy định, không cộng lại chính khoảng tập trung đó.

### 5.3. Quá tải nhưng chưa chắc trùng lịch

Ba lần thi ở 08:00, 13:00 và 17:00 có thể không giao nhau nhưng vượt mức số bài/ngày của cơ sở. Báo cáo phải tách:

- Xung đột thời gian bắt buộc xử lý.
- Thiếu thời gian chuyển tiếp bắt buộc xử lý theo quy định áp dụng.
- Cảnh báo khối lượng thi hoặc nhịp nghỉ theo chính sách.
- Lỗi hoặc thiếu dữ liệu làm chưa thể kết luận.

Không đổi nhãn “trùng lịch” thành “cảnh báo” chỉ để được công bố. Một phê duyệt chấp nhận quá tải không khiến hai khoảng cùng lúc trở nên khả thi.

### 5.4. Xung đột giả do dữ liệu

Các trường hợp thường gặp:

- Một ca thi có hai phòng nhưng sinh viên chỉ được phân một phòng; báo cáo nhân đôi cùng một nghĩa vụ.
- Một lần thi có hai nhóm lựa chọn nhưng hệ thống coi cả hai là bắt buộc.
- Ca cũ đã hủy vẫn được ghép với ca thay thế.
- Cùng một sinh viên có hai mã hồ sơ chưa được đối soát; hệ thống không nhìn thấy xung đột thật.
- Cùng một nghĩa vụ bị nhập hai lần; hệ thống báo người đó trùng với chính mình.

Cần hợp nhất bản ghi dựa trên định danh nghĩa vụ và thành phần, không hợp nhất theo tên học phần. Hai thành phần bắt buộc thật sự vẫn phải được kiểm tra riêng, kể cả khi cùng thuộc một lần thi.

## 6. Sản phẩm mẫu: tìm đúng người, đúng ca, đúng phiên bản

### 6.1. Bối cảnh và dữ kiện

Dùng quy định `THI-2027.1` ở mục 3, lịch theo `Asia/Ho_Chi_Minh`. Các ca có mặt bắt buộc dưới đây đều trong ngày **12/06/2027**; không có yêu cầu tập trung bổ sung ngoài khoảng ghi trong bảng. Đi từ cơ sở A sang B mất 30 phút. Cùng cơ sở mất 0 phút. Phần đệm là 15 phút.

Kế hoạch cần kiểm tra là `KH-THI-07`, phiên bản 3. Những ca không thuộc phương án được chọn hoặc đã hủy không tạo nghĩa vụ đồng thời với các ca được chọn.

| Ca | Thời gian | Cơ sở | Nghĩa vụ và người được phân | Trạng thái trong dữ liệu |
|---|---|---|---|---|
| E01 | 08:00–09:30 | A | SV01: lần đăng ký R11, lần thi T11; SV02: R21, T21 | Được chọn, đủ điều kiện |
| E02 | 09:15–10:45 | A | SV01: R12, T12 | Được chọn, đủ điều kiện |
| E03 | 09:30–11:00 | B | SV02: R22, T22 | Được chọn, đủ điều kiện |
| E04 | 14:00–15:30 | A | SV01: R13, T13 | Được chọn, đủ điều kiện |
| E02-CU | 11:00–12:30 | A | Bản phân ca cũ của T12 | Đã hủy và được thay bằng E02 |
| E03-PA-B | 16:00–17:30 | B | Phương án khác cho T22 | Không được chọn trong phiên bản 3 |
| E07 | 08:45–09:45 | A | Hồ sơ cũ có SV03; quyết định QD-CN-03 đã có hiệu lực, miễn đúng nghĩa vụ này | Không còn nghĩa vụ theo quyết định |

T11, T12, T13 là ba lần thi của ba học phần khác nhau của SV01. T21 và T22 là hai lần thi khác nhau của SV02. R22 là lần đăng ký học lại, nhưng T22 là lần thi đầu của chính R22. SV03 còn ở danh sách chờ một lớp khác có thi E02; chưa được nhận vào lần đăng ký mới đó.

Cả ba sinh viên đang được quản lý theo `CT-CNTT-K25-v2`; dữ liệu tình huống đã xác nhận các học phần, lần đăng ký và quyết định liên quan thuộc đúng chương trình áp dụng. Không cần suy từ chương trình đang tuyển sinh mới.

### 6.2. Chuẩn hóa thành tập nghĩa vụ

Sau khi áp dụng quyết định và phiên bản kế hoạch:

```text
SV01: E01/T11, E02/T12, E04/T13
SV02: E01/T21, E03/T22
SV03: không có nghĩa vụ dự thi đang hiệu lực trong tập dữ liệu này
```

Không đưa E02-CU, E03-PA-B và E07 của SV03 vào phép so sánh. Không đưa SV03 vào E02 chỉ từ tên trong danh sách chờ. “Không có nghĩa vụ trong tập này” không phải kết luận SV03 không phải thi bất cứ học phần nào của toàn trường.

### 6.3. Kết quả kiểm tra

| Sinh viên | Vấn đề | Bằng chứng | Kết luận |
|---|---|---|---|
| SV01 | E01 và E02 giao nhau | Giao từ 09:15 đến 09:30, dài 15 phút | Xung đột bắt buộc, theo R1 |
| SV01 | Ba lần thi trong ngày | T11, T12, T13 là ba lần thi khác nhau | Cảnh báo quá tải, theo R3 |
| SV02 | E01 sang E03 thiếu chuyển tiếp | Khoảng trống 0 phút; cần 30 + 15 = 45 phút | Xung đột chuyển tiếp, thiếu 45 phút, theo R2 |
| SV03 | Không phát sinh cặp so sánh | E07 được miễn có căn cứ; lớp khác chưa nhận đăng ký | Không ghi xung đột trong phạm vi này |

Không tạo thêm một lỗi chuyển tiếp cho cùng cặp E01–E02 chỉ để đếm hai lần một tình huống đã chồng thời gian. Có thể trình bày yêu cầu chuyển tiếp như thông tin xử lý kèm theo, nhưng cần thống nhất cách đếm để báo cáo không phóng đại số vấn đề.

Nếu muốn chuyển T22 sang E03-PA-B, đó là **đề xuất thay đổi kế hoạch**, chưa phải kết quả đã giải quyết. Cần xác minh ca đích được phép dùng, đủ chỗ, không xung đột với lịch khác của SV02 và có thẩm quyền phê duyệt.

### 6.4. Sản phẩm bàn giao và quyết định cuối lượt kiểm tra

Bộ đầu vào của lượt này gồm `KH-THI-07/v3`, `DS-07/v12`, `PG-07/v8`, `CT-CNTT-K25-v2` và `THI-2027.1` của `CSĐT-MH`. Kết quả hoàn chỉnh của **lượt kiểm tra**, chưa phải lịch đã khắc phục, là:

| Mã | Đối tượng và bằng chứng | Quy tắc, mức độ | Trạng thái và việc tiếp theo |
|---|---|---|---|
| CL-0001 | SV01, R11/T11/E01 và R12/T12/E02, giao 09:15–09:30 ngày 12/06/2027 | R1, bắt buộc xử lý | Phát hiện; tổ chức thi chọn phương án tách hai khoảng có mặt |
| CL-0002 | SV02, R21/T21/E01 kết thúc 09:30 tại A; R22/T22/E03 bắt đầu 09:30 tại B, thiếu 45 phút | R2, bắt buộc xử lý | Phát hiện; xác minh E03-PA-B trước khi đề nghị chuyển |
| CL-0003 | SV01, T11/T12/T13 cùng ngày địa phương | R3, cảnh báo quá tải | Chờ xử lý theo thẩm quyền; không dùng việc chấp nhận quá tải để đóng CL-0001 |
| OUT-0001 | SV03 không có nghĩa vụ trong phạm vi này; QD-CN-03 có hiệu lực với E07, đăng ký khác còn chờ | Không tạo xung đột | Lưu căn cứ loại E07; không suy thành miễn toàn bộ lịch của SV03 |

**Tổng hợp và cổng công bố:** hai sinh viên có vấn đề, hai vấn đề bắt buộc và một cảnh báo. Các vấn đề bắt buộc liên quan ba ca đang được chọn: E01, E02, E03; E04 chỉ góp vào cảnh báo quá tải. Lượt kiểm tra kết thúc với quyết định **chưa cho công bố phiên bản 3 theo R5**, không phải “đã an toàn”. Báo cáo giao cho bộ phận tổ chức thi để sửa; mỗi sinh viên chỉ được nhận thông tin của mình.

| Tiêu chí nghiệm thu lượt kiểm tra | Kết quả mong đợi trên bộ dữ liệu này |
|---|---|
| Khi chuẩn hóa các phân ca đã chọn và quyết định có hiệu lực | Thu được đúng tập ở mục 6.2, không thêm E02-CU, E03-PA-B hoặc SV03/E02 |
| Khi so sánh nghĩa vụ từng sinh viên | Có đủ CL-0001, CL-0002, CL-0003 với bằng chứng và mức độ nêu trên |
| Khi cán bộ chỉ ghi đề xuất chuyển T22 sang E03-PA-B | CL-0002 chưa được đóng; cổng công bố vẫn bị chặn |
| Khi đầu vào kiểm tra thay đổi trước công bố | Kết quả này hết giá trị cho bộ dữ liệu mới; yêu cầu kiểm tra lại trước khi quyết định |

**Ba lựa chọn thiết kế và lý do:**

1. Dùng định danh nghĩa vụ, lần đăng ký và lần thi thay cho tên học phần để không trộn đăng ký học lại R22 với hồ sơ cũ hoặc nhân bản ca chung E01.
2. Tách hai loại bắt buộc khỏi cảnh báo để người xử lý không nhầm chấp nhận ba lần thi/ngày với cho phép thi đồng thời; không đếm thêm chuyển tiếp cho cặp đã giao nhau.
3. Gắn cổng công bố với cả kế hoạch, danh sách và phân nhóm để một bản sửa danh sách không dùng nhầm kết quả “đã kiểm tra” của bản trước.

**Nhánh ngoại lệ:** nếu khi xác minh E03-PA-B chỉ còn một chỗ và người khác đã nhận chỗ trước lúc xác nhận chuyển SV02, không thay E03 bằng E03-PA-B trong lịch hiệu lực. CL-0002 vẫn mở; SV02 giữ nghĩa vụ cũ cho đến khi có phương án hợp lệ, hoặc vào hàng chờ đổi nhóm nếu chính sách cho phép. Sau khi chuyển thật sự thành công, phải kiểm tra lại toàn bộ lịch SV02 và tài nguyên ca đích rồi mới đóng vấn đề; không được dùng một đề xuất chưa có hiệu lực làm đầu ra đã sửa xong.

## 7. Quy trình kiểm tra ở mức nghiệp vụ

### Bước 1: Chốt phạm vi kiểm tra và mốc dữ liệu

Chọn phiên bản kế hoạch cần đánh giá và hợp nhất các nghĩa vụ thi đang hiệu lực của sinh viên liên quan, kể cả thi lại hoặc thi bổ sung thuộc kỳ khác. Không chỉ kiểm tra cặp ca bên trong bản kế hoạch đang sửa nếu sinh viên còn nghĩa vụ ở đợt thi khác.

Các phương án loại trừ nhau phải được đánh giá riêng. Ví dụ, phương án A và phương án B cho cùng một lần thi không được đưa đồng thời vào một lịch giả tưởng rồi kết luận có xung đột.

### Bước 2: Xác định và kiểm tra độ đầy đủ của danh sách dự thi

Đối chiếu mỗi nghĩa vụ bắt buộc với đúng một phân nhóm có hiệu lực cho mỗi thành phần. Nếu chính sách yêu cầu nhiều buổi hoặc nhiều thành phần, phải đủ tất cả. Một người có điều kiện dự thi chưa chốt, thiếu nhóm hoặc có hai nhóm thay thế cùng được chọn phải được đưa vào danh sách cần xử lý dữ liệu.

### Bước 3: Chuẩn hóa thời gian

Giữ ngày giờ đầy đủ, múi giờ gốc và thời điểm quy đổi để so sánh. Kiểm tra kết thúc phải sau bắt đầu, kể cả ca qua nửa đêm. Khi áp dụng ngưỡng theo ngày, sử dụng ngày địa phương được chính sách xác định.

Không chia ca qua nửa đêm thành hai nghĩa vụ độc lập chỉ để đếm số bài/ngày. Cách tính ngày cho ca đó cần có quy định rõ, trong khi phép kiểm tra giao nhau vẫn dùng toàn bộ khoảng thời gian liên tục.

### Bước 4: Kiểm tra theo từng sinh viên

- Sắp xếp các nghĩa vụ theo thời điểm bắt đầu.
- Tìm mọi cặp khoảng giao nhau, không chỉ so sánh với bản ghi ngay trước.
- Với chuỗi nghĩa vụ không giao nhau, kiểm tra chuyển tiếp giữa các nghĩa vụ kế tiếp trong hành trình.
- Nếu có nhóm khoảng giao nhau, báo nhóm đó để xử lý; không kết luận có một hành trình di chuyển khả thi xuyên qua nhóm.
- Tính số lần thi/ngày và các ngưỡng khác đúng đơn vị mà chính sách sử dụng.

**Bẫy kiểm tra liền kề:** A diễn ra 08:00–11:00, B diễn ra 08:30–09:00, C diễn ra 09:30–10:00. C không trùng B nhưng vẫn trùng A. Cách chỉ so sánh C với B sẽ bỏ sót xung đột. Khi duyệt theo thời gian, cần giữ tập các khoảng còn chưa kết thúc hoặc có cơ chế tương đương để tìm đủ cặp.

### Bước 5: Gắn kết quả với bằng chứng và hướng xử lý

Mỗi vấn đề phải chỉ rõ sinh viên, nghĩa vụ, lần đăng ký, lần thi, thành phần, ca, khoảng thời gian, quy tắc, phiên bản và mức độ ảnh hưởng. Kết quả không nên chỉ ghi “SV01 bị trùng lịch” vì người xử lý không biết phải sửa bản phân ca nào.

### Bước 6: Kiểm tra lại sau khi sửa và trước công bố

Chuyển ca, đổi thời lượng, thêm người hoặc duyệt miễn thi đều làm thay đổi dữ liệu đầu vào. Sau thay đổi, kiểm tra lại sinh viên liên quan và các kiểm tra tài nguyên của ca đích. Trước công bố cần có lượt kiểm tra tổng thể trên đúng phiên bản và mốc danh sách dự thi sẽ phát hành.

## 8. Thay đổi nào làm kết quả kiểm tra mất hiệu lực?

| Sự kiện | Phạm vi cần đánh giá lại |
|---|---|
| Đổi giờ hoặc thời lượng một ca | Mọi sinh viên trong ca, kể cả người có thời lượng riêng; lịch khác của từng người |
| Chuyển sinh viên sang nhóm khác | Toàn bộ nghĩa vụ còn hiệu lực của người đó; sức chứa và điều kiện ca đích |
| Nhận đăng ký từ danh sách chờ | Điều kiện học phần theo chương trình áp dụng, nghĩa vụ thi mới và các lịch đã có |
| Nhận ca thi vào suất cuối | Việc giữ chỗ và xác nhận chỗ, đồng thời với kiểm tra lịch trên dữ liệu mới nhất |
| Có kết quả phúc khảo hoặc công nhận tín chỉ | Quyết định có làm thay đổi nghĩa vụ thi không; nếu có, cập nhật phân ca và kiểm tra lại |
| Điều chỉnh hỗ trợ cá nhân | Khoảng có mặt mới và các nghĩa vụ liền trước, liền sau |
| Đổi địa điểm hoặc hình thức thi | Khả năng chuyển tiếp, yêu cầu tham gia bắt buộc, điều kiện ca đích |
| Chính sách hoặc phạm vi áp dụng thay đổi | Những sinh viên và ca chịu tác động; không tự áp ngược ngoài phạm vi được duyệt |
| Thêm đợt thi của kỳ khác | Các sinh viên có nghĩa vụ ở cả hai đợt, không chỉ danh sách của đợt mới |

### 8.1. Tranh suất cuối và cập nhật đồng thời

Giả sử hai cán bộ cùng chuyển hai sinh viên vào một ca chỉ còn một chỗ. Việc cả hai đều nhìn thấy lịch không trùng và còn chỗ ở thời điểm đọc không bảo đảm cả hai phân ca đều hợp lệ khi ghi nhận.

Quy trình cần bảo đảm:

1. Kiểm tra trên phiên bản phân ca và sức chứa xác định.
2. Xác nhận phân ca chỉ khi chỗ còn được bảo đảm và dữ liệu chưa thay đổi theo điều kiện kiểm soát đồng thời.
3. Nếu người khác đã nhận suất cuối hoặc lịch sinh viên đã đổi, không ghi nhận “đã giải quyết”; đọc lại và đánh giá phương án mới.
4. Người chưa nhận được chỗ giữ nguyên nghĩa vụ chưa được giải quyết hoặc chuyển vào hàng chờ được chính sách cho phép, không tự loại khỏi danh sách thi.

Cần phân biệt danh sách chờ đăng ký học phần với hàng chờ đổi nhóm thi. Hai hàng chờ có mục tiêu và điều kiện chuyển trạng thái khác nhau; việc chờ nhóm thi không làm mất nghĩa vụ dự thi đã xác nhận.

### 8.2. Ràng buộc giữa kiểm tra và công bố

Một kết quả kiểm tra nên gắn với bộ phiên bản, chẳng hạn:

```text
Kế hoạch: KH-THI-07 / phiên bản 3
Danh sách dự thi: DS-07 / phiên bản 12
Phân nhóm: PG-07 / phiên bản 8
Chính sách: THI-2027.1 / phạm vi CSĐT-MH, khóa 2025
Kết quả: chưa đạt vì còn xung đột bắt buộc
```

Nếu danh sách chuyển từ phiên bản 12 sang 13 sau khi kiểm tra, không dùng dấu “đã kiểm tra” cũ để cho phép công bố dữ liệu mới. Hệ thống cần nhận diện kết quả đã lỗi thời và yêu cầu đánh giá lại. Việc phát hiện thay đổi phải bao gồm những nguồn có thể làm thay đổi nghĩa vụ hoặc thời gian, không chỉ số phiên bản của bảng lịch.

## 9. Hướng xử lý và giới hạn của ngoại lệ

Các phương án thường xem xét là chuyển sang nhóm thi hợp lệ khác, điều chỉnh ca ảnh hưởng ít người hơn hoặc tổ chức ca riêng theo chính sách. Trước khi chọn phương án cần kiểm tra:

- Sinh viên có đúng điều kiện dự lần thi hoặc thành phần ở ca mới không?
- Đề thi, hình thức, chuẩn đánh giá và quy định bảo mật có cho phép chuyển không?
- Ca đích còn sức chứa và tài nguyên không?
- Toàn bộ lịch của người được chuyển có còn hợp lệ không, kể cả thi lại ở kỳ khác?
- Việc thay đổi có làm phát sinh xung đột cho những người khác hoặc ảnh hưởng thông báo đã công bố không?
- Ai có quyền phê duyệt và khi nào thay đổi có hiệu lực?

Không tự đổi lần thi, miễn thành phần hoặc bỏ sinh viên khỏi danh sách để xóa một cảnh báo. Cũng không suy rằng sinh viên “đã đồng ý” thì hai bài thi đồng thời trở nên khả thi. Nếu được duyệt thi bù, cần ghi nhận ca và nghĩa vụ thay thế thực tế, đồng thời xử lý trạng thái nghĩa vụ cũ theo quyết định.

Luồng trạng thái của **vấn đề xung đột** nên tách khỏi trạng thái ca thi:

```mermaid
flowchart LR
    PH["Phát hiện"] --> XM["Đang xác minh"]
    XM --> CD["Chưa đủ dữ liệu hoặc chờ quyết định"]
    CD --> XM
    XM --> PA["Có phương án hợp lệ"]
    PA --> AD["Đã áp dụng"]
    AD --> KT["Kiểm tra lại trên dữ liệu mới"]
    KT -->|Còn vấn đề| XM
    KT -->|Đã đáp ứng điều kiện| DONG["Đóng vấn đề"]
```

Chỉ đóng vấn đề sau khi phương án đã có hiệu lực và lần kiểm tra mới xác nhận điều kiện tương ứng đã được đáp ứng. Một ghi chú “đã xin phép” hoặc “sẽ chuyển nhóm” chưa phải là đã giải quyết.

## 10. Đầu ra có thể dùng để xử lý và kiểm toán

Một bản ghi phát hiện có thể trình bày như sau:

```text
Mã vấn đề: CL-0001
Sinh viên: SV01
Nghĩa vụ: T11/phần viết và T12/phần viết
Lần đăng ký: R11 và R12
Ca: E01 và E02
Loại: giao nhau về thời gian
Khoảng giao: 12/06/2027 09:15–09:30, Asia/Ho_Chi_Minh
Mức độ: bắt buộc xử lý
Căn cứ: CSĐT-MH, THI-2027.1, quy tắc R1
Dữ liệu: KH-THI-07/v3, DS-07/v12, PG-07/v8
Trạng thái: phát hiện
Phương án: chưa được chọn
```

Báo cáo tổng hợp cần tách ít nhất số sinh viên bị ảnh hưởng, số vấn đề và số ca liên quan. Một người có ba cặp giao nhau không phải ba sinh viên; một ca chung có nhiều người bị ảnh hưởng cũng không phải chỉ một vấn đề cá nhân.

Khi xử lý nhóm khoảng cùng giao nhau, có thể gom theo nhóm xung đột để dễ thao tác nhưng phải giữ được các cặp và người cụ thể làm bằng chứng. Bộ phận tổ chức thi xem danh sách cần thiết cho nhiệm vụ; sinh viên chỉ xem lịch và vấn đề của chính mình. Không công khai danh sách có mã sinh viên, tình trạng đủ điều kiện hoặc thông tin hỗ trợ cá nhân cho toàn lớp.

## 11. Tình huống kiểm chứng yêu cầu

Các kết quả dưới đây sử dụng bộ quy tắc minh họa `THI-2027.1`.

| Tình huống | Kết quả mong đợi |
|---|---|
| Cùng sinh viên, hai ca khác học phần giao nhau 10 phút | Phát hiện xung đột, chỉ rõ hai nghĩa vụ |
| Hai ca chạm biên, cùng cơ sở, chưa tính đệm vào khoảng có mặt | Không giao nhau nhưng thiếu 15 phút chuẩn bị |
| Hai ca cách nhau đúng 45 phút, A sang B mất 30 phút, đệm 15 phút | Đạt điều kiện chuyển tiếp |
| Hai người khác nhau thi cùng lúc | Không tạo xung đột cá nhân chỉ vì cùng giờ |
| Một lần thi có viết và thực hành cùng bắt buộc, hai phần chồng giờ | Phát hiện xung đột dù cùng mã lần thi |
| Một nghĩa vụ có hai nhóm lựa chọn nhưng chỉ được phân một nhóm | Chỉ kiểm tra nhóm được phân; nếu chưa phân thì báo chưa đủ dữ liệu |
| Ca cũ hủy, ca mới được chọn | Không giữ nghĩa vụ ở ca cũ trong lịch hiệu lực |
| Sinh viên chỉ nằm ở danh sách chờ đăng ký học phần | Không coi là người đã được xác nhận dự thi; theo dõi khả năng nhận bổ sung |
| Hai người tranh một chỗ đổi nhóm thi cuối cùng | Chỉ một phân ca được xác nhận nếu chỉ còn một chỗ; người còn lại chưa được coi là đã giải quyết |
| Nộp đơn phúc khảo nhưng chưa có quyết định thay đổi nghĩa vụ | Không tự xóa ca thi lại đang hiệu lực |
| Quyết định công nhận tín chỉ miễn đúng nghĩa vụ đã có hiệu lực | Loại nghĩa vụ đó có căn cứ, giữ lịch sử quyết định |
| Thời lượng cá nhân kéo dài thêm 30 phút và đè lên ca sau | Phát hiện theo khoảng cá nhân, không chỉ theo ca chuẩn |
| Có ca bắt đầu trước nửa đêm và kết thúc sau nửa đêm | So sánh bằng ngày giờ đầy đủ, không cắt mất phần của ngày sau |
| Kết quả kiểm tra đạt nhưng danh sách dự thi vừa thay đổi | Đánh dấu kết quả cũ không còn đủ căn cứ cho công bố |
| Đợt thi lại của kỳ trước trùng ca kỳ hiện tại | Phát hiện khi hợp nhất các nghĩa vụ, không giới hạn theo kỳ học |
| Chưa biết thời gian di chuyển giữa hai địa điểm | Báo thiếu dữ liệu, không mặc định bằng 0 để kết luận đạt |

## Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Ghép mọi người học cùng học phần vào tất cả ca của học phần | Bỏ qua lần đăng ký và phân nhóm; tạo xung đột giả hoặc trộn học lại với lần cũ | Sai: R22 nhận cả ca lịch sử lẫn ca mới. Đúng: truy R22 → T22 → thành phần → nhóm đang có hiệu lực |
| Chỉ so hai bản ghi liền kề theo giờ bắt đầu | Khoảng dài còn diễn ra bị bỏ qua; thiếu cặp A–C ở ví dụ mục 7 | Giữ tập khoảng chưa kết thúc, tìm đủ mọi cặp giao nhau; dùng ví dụ A 08:00–11:00, B 08:30–09:00, C 09:30–10:00 để kiểm chứng |
| Hai ca chạm biên được đánh dấu đạt toàn bộ | Nhầm không giao nhau với đủ chuyển tiếp; sinh viên không kịp chuẩn bị hoặc di chuyển | Tính riêng khoảng trống so với di chuyển có hướng và đệm còn lại; chạm biên cùng cơ sở vẫn thiếu 15 phút theo R2 |
| Dùng giờ ca chuẩn cho mọi sinh viên | Không xét thời lượng hỗ trợ cá nhân hoặc giờ tập trung; bỏ sót xung đột thật | Dựng khoảng có mặt của từng người từ quyết định đã duyệt; không đưa lý do sức khỏe vào báo cáo rộng |
| Xóa lịch thi lại khi vừa có đơn phúc khảo hoặc hồ sơ công nhận tín chỉ | Nhầm hồ sơ với quyết định có hiệu lực; che mất nghĩa vụ chưa được miễn | Giữ nghĩa vụ cho tới quyết định đúng phạm vi; sau quyết định mới cập nhật và kiểm tra lại |
| Cả hai cán bộ cùng xác nhận người cuối vào một chỗ | Kiểm tra sức chứa chỉ ở lúc đọc, không bảo vệ bước ghi; ca bị vượt sức chứa | Xác nhận trên phiên bản mới nhất và bảo đảm chỗ tại lúc ghi; lượt thua giữ vấn đề mở hoặc theo hàng chờ đổi nhóm được phép |
| Đóng vấn đề sau đề xuất hoặc dùng dấu kiểm của danh sách cũ để công bố | Không tách đề xuất, áp dụng và kiểm tra lại; lịch phát hành khác lịch được kiểm tra | Chỉ đóng sau khi phương án có hiệu lực và kiểm tra mới đạt; so bộ phiên bản đầu vào ngay trước cổng công bố |

## Bài thực hành

Bốn bài dưới đây độc lập với nhau và với sản phẩm mẫu ở mục 6, không cộng dồn các ca. Mỗi bài dùng cơ sở giả định `CSĐT-MH`, chương trình `CT-CNTT-K25-v2` của khóa 2025 và bộ quy tắc `THI-2027.1` ở mục 3. Trừ dữ kiện riêng được nêu, mọi khoảng là khoảng có mặt đã xác nhận, cùng cơ sở A, múi giờ `Asia/Ho_Chi_Minh`, không có yêu cầu tập trung hoặc thời lượng riêng bổ sung.

### Bài 1. Chạm biên và khoảng đệm

Ngày 14/06/2027, SV20 có U1/R201/T201 lúc 08:00–09:30 và U2/R202/T202 lúc 09:30–10:30, hai lần thi khác nhau. Không có nghĩa vụ nào khác. Đầu ra: nêu có giao nhau không, số phút chuyển tiếp bị thiếu và kết luận cho phép công bố; sau đó đánh giá phương án chỉ lùi U2 đến 09:45–10:45, giả sử ca này được phép và còn đủ tài nguyên.

### Bài 2. Khoảng dài che xung đột

Đây là tình huống độc lập với mục 6, không cộng dồn các ca của hai ví dụ. Tiếp tục dùng cơ sở và chính sách minh họa ở mục 3. Ngày thi là **13/06/2027**, múi giờ `Asia/Ho_Chi_Minh`. Tất cả khoảng ghi trong bảng là khoảng có mặt bắt buộc, cùng cơ sở A; thời gian di chuyển bằng 0 và cần thêm 15 phút chuẩn bị. Các ca thuộc cùng một phương án đang được chọn.

| Sinh viên | Nghĩa vụ | Lần đăng ký / lần thi | Khoảng thời gian | Trạng thái |
|---|---|---|---|---|
| SV10 | X1, phần viết | R101 / T101 | 08:00–10:00 | Bắt buộc, đã xác nhận |
| SV10 | X2, phần thực hành | R102 / T102 | 09:00–09:30 | Bắt buộc, đã xác nhận |
| SV10 | X3, phần vấn đáp | R103 / T103 | 09:45–10:15 | Bắt buộc, đã xác nhận |
| SV11 | X4, phần viết | R111 / T111 | 10:00–11:00 | Bắt buộc, đã xác nhận |
| SV11 | X5, phần viết | R112 / T112 | 11:15–12:15 | Bắt buộc, đã xác nhận |

T101, T102 và T103 là ba lần thi khác nhau. SV12 chưa có lần đăng ký được chấp nhận, chỉ nằm trong danh sách chờ lớp liên quan đến X2. Không có nghĩa vụ nào khác trong phạm vi bài tập; không có quyết định ngoại lệ hoặc thời lượng riêng.

Hãy xác định:

1. Những cặp nghĩa vụ giao nhau và độ dài từng khoảng giao.
2. Người vi phạm yêu cầu chuẩn bị hoặc ngưỡng số lần thi/ngày.
3. Vì sao chỉ kiểm tra hai bản ghi đứng cạnh nhau sau khi sắp xếp là chưa đủ.
4. Có được đưa SV12 vào danh sách xung đột chính thức không? Nếu sau đó SV12 nhận được suất học cuối cùng, bước nghiệp vụ nào phải chạy lại?
5. Đề xuất đổi X3 sang 13:00–13:30 có đủ để kết luận SV10 đã hết vấn đề không?

### Bài 3. Qua nửa đêm và thời lượng cá nhân

SV30 có M1/R301/T301 bắt đầu 23:30 ngày 15/06/2027, kết thúc chuẩn lúc 00:30 ngày 16/06/2027. Quyết định hỗ trợ cá nhân đã duyệt kéo dài M1 của SV30 đến 01:00 ngày 16/06. M2/R302/T302 của cùng người diễn ra 00:45–01:45 ngày 16/06. Một hồ sơ công nhận tín chỉ cho M2 đang chờ xét, chưa có quyết định. Cả hai lần thi có hiệu lực, không có nghĩa vụ khác. Riêng cách tính R3 cho ca qua nửa đêm chưa được cơ sở xác định trong dữ kiện bài này.

Đầu ra: tính xung đột trên giờ chuẩn và giờ cá nhân; quyết định có loại M2 không; nêu kết luận nào về R3 chưa đủ căn cứ và lập một bản ghi phát hiện tối thiểu có người, lần đăng ký/lần thi, khoảng giao, căn cứ, trạng thái. Không tự đặt cách tính ngày để lấp thiếu dữ liệu.

### Bài 4. Thiết kế cổng xác nhận khi tranh suất cuối

Kế hoạch `KH-20/v4`, danh sách `DS-20/v6`, phân nhóm `PG-20/v9` đã ghi nhận hai sinh viên SV40 và SV41 đều còn vấn đề chuyển tiếp. Mỗi người cần chuyển đúng một nghĩa vụ sang ca Z vào 18/06/2027 lúc 13:00–14:00. Ca Z được phép thay thế và lịch của từng người đều đạt R1–R3 nếu chuyển thành công; tài nguyên khác hợp lệ, nhưng ca chỉ còn **một chỗ**. Hai cán bộ cùng đọc `PG-20/v9`. SV40 được xác nhận trước, làm phân nhóm thành v10; yêu cầu SV41 đến sau vẫn gửi căn cứ v9. Quy định của bài cho phép hàng chờ đổi nhóm nhưng không cho tự bỏ nghĩa vụ cũ. Sau đó có người mới được nhận từ danh sách chờ đăng ký học phần, làm `DS-20` thành v7. Chưa có dữ liệu để xác định người mới có xung đột không.

Đầu ra: lập bảng quyết định cho hai yêu cầu chuyển và việc công bố sau thay đổi DS; viết ba tiêu chí nghiệm thu dạng Given–When–Then để ngăn nhận thừa chỗ, đóng nhầm vấn đề và dùng lại kết quả kiểm tra cũ. Phân biệt hàng chờ đổi nhóm với danh sách chờ đăng ký học phần.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án 4 bài thực hành</summary>

**Bài 1.** Hai khoảng không giao nhau theo quy ước nửa mở, nhưng khoảng trống 0 phút nhỏ hơn 15 phút cần chuẩn bị: thiếu 15 phút, vi phạm R2 nên chưa cho công bố theo R5. Lùi U2 sang 09:45 tạo đúng 15 phút, đáp ứng R2; hai lần thi/ngày không vượt ngưỡng R3. Chỉ kết luận lịch mới đạt trong phạm vi dữ liệu này sau khi thay đổi có hiệu lực và kiểm tra lại, không đóng vấn đề từ đề xuất đơn thuần.

**Bài 2.** Đáp án theo năm yêu cầu:

1. SV10: X1 giao X2 từ 09:00 đến 09:30, dài **30 phút**; X1 giao X3 từ 09:45 đến 10:00, dài **15 phút**. X2 và X3 không giao nhau, khoảng trống 15 phút đáp ứng phần đệm cùng cơ sở. Tuy nhiên, cả ba không tạo thành một hành trình khả thi vì X1 còn diễn ra.
2. SV10 có ba lần thi trong ngày nên có cảnh báo quá tải. Hai cặp giao nhau phải được xử lý, không được thay bằng một phê duyệt chấp nhận quá tải. SV11 có khoảng trống đúng 15 phút giữa X4 và X5 nên đạt yêu cầu chuẩn bị; hai lần thi chưa vượt ngưỡng cảnh báo. Không tạo xung đột giữa X1 của SV10 và X4 của SV11 vì đó là hai người khác nhau. Không đếm thêm chuyển tiếp cho các cặp đã giao nhau; chưa thể xác nhận hành trình SV10 đạt cho đến khi xử lý xong nhóm khoảng giao.
3. Sắp theo giờ bắt đầu cho SV10 được X1, X2, X3. Nếu chỉ so X3 với X2, sẽ bỏ sót X1–X3 vì X1 là khoảng dài vẫn đang diễn ra.
4. SV12 chưa thuộc danh sách dự thi chính thức chỉ từ trạng thái chờ. Khi đăng ký được nhận, phải kiểm tra điều kiện và tiên quyết theo chương trình áp dụng, xác định nghĩa vụ và phân ca, sau đó kiểm tra lịch SV12 với toàn bộ nghĩa vụ hiện có. Chưa có lịch tương lai của SV12 sau khi nhận đăng ký nên không thể kết luận trước có hay không có xung đột.
5. Đổi X3 sang 13:00–13:30 chỉ có thể giải quyết cặp X1–X3 nếu phương án được phép và đã có hiệu lực. X1–X2 vẫn giao nhau, đồng thời SV10 vẫn có ba lần thi trong ngày. Phải xử lý các vấn đề còn lại và kiểm tra lại phiên bản mới.

**Bài 3.** Nếu dùng giờ chuẩn, M1 kết thúc 00:30 và M2 bắt đầu 00:45, không giao nhau, có đúng 15 phút chuyển tiếp. Nhưng giờ cá nhân đã duyệt kết thúc 01:00, nên giao M2 trong **00:45–01:00 ngày 16/06/2027, dài 15 phút**. Giữ M2 vì hồ sơ công nhận tín chỉ chưa có quyết định miễn nghĩa vụ. R1 đã vi phạm nên chưa được công bố; R3 cần bổ sung cách quy ngày cho ca qua nửa đêm trước khi kết luận. Không tách M1 thành hai lần thi vì đó vẫn là một lần đánh giá liên tục.

Bản ghi mẫu: `CL-M1; SV30; R301/T301/M1 ↔ R302/T302/M2; giao 16/06/2027 00:45–01:00 Asia/Ho_Chi_Minh; R1 của CSĐT-MH/THI-2027.1, CT-CNTT-K25-v2; bắt buộc xử lý; trạng thái phát hiện; nguồn thời lượng là quyết định hỗ trợ đã duyệt`. Bài không cấp mã phiên bản kế hoạch/danh sách nên ghi rõ cần bổ sung các mã này trước khi dùng bản ghi để nghiệm thu công bố, không tự bịa phiên bản.

**Bài 4.** Bảng quyết định:

| Yêu cầu hoặc sự kiện | Quyết định | Trạng thái và lý do |
|---|---|---|
| SV40 xác nhận trước khi ca Z hết chỗ | Ghi chuyển và PG thành v10 nếu điều kiện vẫn đạt lúc xác nhận | Giữ chỗ đúng một người; chỉ đóng vấn đề SV40 sau kiểm tra lại thành công trên dữ liệu đã ghi |
| SV41 gửi căn cứ v9 sau đó | Không xác nhận chuyển theo v9; đọc lại v10 và sức chứa | Ca đã hết chỗ; vấn đề SV41 còn mở, giữ nghĩa vụ cũ hoặc thêm hàng chờ đổi nhóm được phép |
| DS chuyển v6 → v7 vì nhận người mới | Đánh dấu kết quả dùng v6 không còn đủ căn cứ để công bố v7 | Kiểm tra điều kiện/tiên quyết của đăng ký mới, sinh nghĩa vụ và kiểm tra lại lịch; chưa biết kết quả mới nên không suy là an toàn |

Ba tiêu chí nghiệm thu:

1. **Given** Z còn một chỗ và hai yêu cầu dùng PG/v9, **When** SV40 được xác nhận trước, **Then** chỉ SV40 nhận chỗ, PG thành v10 và yêu cầu SV41 dùng v9 không được ghi vượt sức chứa; vì kiểm tra lúc đọc không bảo đảm chỗ lúc xác nhận.
2. **Given** SV41 chưa chuyển được, **When** thêm vào hàng chờ đổi nhóm, **Then** nghĩa vụ cũ và vấn đề chuyển tiếp của SV41 vẫn còn; vì hàng chờ không phải ca thay thế có hiệu lực.
3. **Given** kiểm tra cũ dùng DS/v6, **When** DS/v7 nhận thêm người, **Then** cổng công bố yêu cầu kiểm tra lại trên DS/v7 cùng PG hiện hành; vì tập nghĩa vụ đã có thể đổi. Ngoài ra R5 vẫn chặn công bố nếu vấn đề bắt buộc của SV41 chưa được xử lý.

Hàng chờ đổi nhóm áp dụng cho người đã có nghĩa vụ thi; danh sách chờ đăng ký học phần chưa tự tạo nghĩa vụ dự thi chính thức. Chuyển trạng thái ở hai hàng chờ kích hoạt các kiểm tra khác nhau, không dùng chung một nhãn “đang chờ” để quyết định miễn nghĩa vụ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một học phần hoặc một lớp học phần chưa đủ làm khóa so sánh xung đột cá nhân?
2. Hai phần viết và thực hành bắt buộc của cùng lần thi có thể trùng nhau không? R3 tính chúng thế nào trong ví dụ?
3. Vì sao không được cộng lại 15 phút tập trung nếu khoảng có mặt đã bao gồm đúng yêu cầu đó?
4. Một danh sách dự thi rỗng có chứng minh kế hoạch an toàn không? Khi nào phải kết luận chưa đủ dữ liệu?
5. Khi chuyển chương trình áp dụng cho sinh viên, vì sao không tự dùng bản chương trình mới nhất cho mọi nghĩa vụ cũ?
6. Nếu sinh viên đồng ý thi hai bài đồng thời hoặc đã được duyệt quá tải, có được đóng xung đột thời gian không?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Vì một học phần có nhiều lớp, nhiều đăng ký và ca lựa chọn; mỗi người chỉ dự các thành phần được phân theo nghĩa vụ có hiệu lực. Dùng định danh sinh viên cùng lần đăng ký/lần thi/thành phần và phân ca giúp tránh ghép ca của người khác hoặc lịch sử học lại.
2. Không được chồng thời gian có mặt bắt buộc theo R1, dù cùng mã lần thi. R3 của ví dụ đếm chúng là một lần thi/ngày; đơn vị đếm khối lượng không thay cho đơn vị so sánh thời gian.
3. Cộng lại cùng một yêu cầu làm tăng thời gian chiếm dụng giả, tạo cảnh báo không có căn cứ. Phải chốt khoảng có mặt đã bao hàm phần nào và chỉ cộng phần đệm còn lại đúng quy định áp dụng.
4. Không. Nếu còn người chưa chốt điều kiện, chưa được phân nhóm hoặc thiếu quyết định thì tập dữ liệu chưa đầy đủ, không phải mọi người đã được miễn thi. Chỉ kết luận theo phạm vi đã xác minh và nêu rõ phần chưa đủ dữ liệu.
5. Quyết định chuyển phải có phạm vi và thời điểm hiệu lực; chương trình mới có thể khác điều kiện tiên quyết, thay thế và công nhận tín chỉ. Phải truy căn cứ áp dụng cho từng nghĩa vụ thay vì áp ngược không có thẩm quyền, nếu thiếu căn cứ thì chờ xác minh.
6. Không. Ý kiến đồng ý hoặc duyệt quá tải chỉ có ý nghĩa trong phạm vi chính sách cho phép; không khiến hai khoảng có mặt cùng lúc khả thi. Cần ca thay thế thực tế có hiệu lực và kiểm tra lại đạt trước khi đóng xung đột.

</details>

## Checklist nghiệm thu

- [ ] Đã xác định cơ sở đào tạo, khóa, chương trình áp dụng và phiên bản chính sách có hiệu lực cho từng nhóm sinh viên.
- [ ] Mỗi nghĩa vụ truy được về đúng sinh viên, lần đăng ký, lần thi, thành phần và phân nhóm hiệu lực; không ghép tất cả ca của học phần.
- [ ] Đã hợp nhất nghĩa vụ thi lại, thi bổ sung ở kỳ khác; đã loại ca hủy và phương án không được chọn có căn cứ.
- [ ] Danh sách đủ điều kiện, tạm tính và loại có quyết định được tách riêng; người thiếu điều kiện hoặc phân nhóm được báo chưa đủ dữ liệu.
- [ ] Các khoảng có ngày giờ, múi giờ và thời lượng cá nhân đúng; ca qua nửa đêm không bị cắt mất phần ngày sau.
- [ ] Đã tìm mọi cặp giao nhau, gồm khoảng lồng nhau; kết quả không chỉ dựa vào hai bản ghi liền kề.
- [ ] Đã kiểm tra chuyển tiếp có hướng và đệm không trùng lặp; chạm biên hoặc thiếu thời gian di chuyển không được tự kết luận đạt.
- [ ] Cảnh báo số lần thi/ngày được đếm đúng đơn vị, tách với xung đột bắt buộc và có hướng xử lý theo thẩm quyền.
- [ ] Đổi ca có kiểm tra sức chứa tại lúc xác nhận; người mất suất cuối hoặc vào hàng chờ không bị xóa nghĩa vụ chưa giải quyết.
- [ ] Mỗi phát hiện có bằng chứng, mức độ, căn cứ và bộ phiên bản; đề xuất chưa áp dụng không được ghi là đã đóng.
- [ ] Trước công bố đã kiểm tra lại đúng kế hoạch/danh sách/phân nhóm hiện hành; thay đổi do phúc khảo hoặc công nhận tín chỉ được xét theo quyết định có hiệu lực.
- [ ] Quyền xem báo cáo chỉ gồm dữ liệu cần cho nhiệm vụ; sinh viên không nhận lịch riêng hoặc lý do hỗ trợ cá nhân của người khác.

## 13. Điểm cần ghi nhớ

Kiểm tra trùng lịch thi theo sinh viên bắt đầu từ **nghĩa vụ dự thi có hiệu lực**, được truy về đúng lần đăng ký, lần thi, thành phần và ca được phân. Kết luận phải bao phủ giao nhau, chuyển tiếp và ngưỡng học vụ theo đúng cơ sở, chương trình áp dụng cho khóa và phiên bản chính sách. Sau thay đổi, chỉ kết quả kiểm tra trên dữ liệu mới còn giá trị; một phương án sửa chưa được áp dụng không phải là một xung đột đã được giải quyết.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu mô hình và đối chiếu cách xử lý, không thay thế quy chế của cơ sở đang phân tích. Các ngưỡng R1–R5 và mã chính sách trong bài là giả định học tập, không được gán cho những tổ chức được dẫn nguồn.

1. **UniTime — Examination Timetabling, Student Conflicts**. Trang chính thức: <https://www.unitime.org/>.
   Tra cứu các loại xung đột sinh viên trong xếp lịch thi, gồm trùng trực tiếp, các kỳ thi kế tiếp nhau và nhiều kỳ thi trong ngày; đối chiếu cách phân loại chứ không sao chép ngưỡng mặc định thành chính sách trường.
2. **University of Cambridge — Cambridge Students, Examinations / Examination timetables**. Cổng sinh viên chính thức: <https://www.cambridgestudents.cam.ac.uk/>.
   Tra cứu lịch thi cá nhân và hướng dẫn của chính Cambridge về các vấn đề lịch thi; khi phân tích một cơ sở khác phải lấy hướng dẫn, đầu mối xử lý và phiên bản của cơ sở đó.
3. **IANA — Time Zone Database**. Nguồn chính thức: <https://www.iana.org/time-zones>.
   Tra cứu định danh múi giờ và thay đổi quy tắc giờ địa phương để chuẩn hóa thời điểm so sánh lịch, nhất là ca qua nửa đêm hoặc có người tham gia từ nhiều múi giờ; nguồn này không quy định điều kiện học vụ.
