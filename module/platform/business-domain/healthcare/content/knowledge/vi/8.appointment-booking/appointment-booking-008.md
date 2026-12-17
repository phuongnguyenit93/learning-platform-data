# Đặt lịch nhiều dịch vụ với thứ tự và khoảng chờ được cơ sở quy định

> **Trọng tâm bài học:** Kiểm chứng một hành trình nhiều dịch vụ bằng cả tổ hợp chỗ, thứ tự, khoảng chờ và sức chứa của từng nguồn lực, thay vì chọn từng giờ trống riêng lẻ. **Nguyên tắc cốt lõi:** Chỉ cam kết phương án người đặt đã chấp nhận sau khi tái kiểm tra toàn nhóm; khi thất bại hoặc chưa rõ kết quả, phục hồi theo mã giao dịch và nguồn có thẩm quyền để không đặt trùng, thu trùng hoặc hoàn trùng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt hồ sơ, yêu cầu dịch vụ, nhóm hẹn, lịch con, lượt phục vụ, kết quả và giao dịch tiền trong hành trình nhiều dịch vụ.
2. Tính đủ các khoảng `start(sau) - end(trước)`, loại tổ hợp sai và xếp hạng phương án theo `OPS-SEQ-v4`.
3. Đặc tả giữ chỗ, cam kết toàn nhóm và chuyển từ PA-1 mất B2 sang PA-3 mà không giữ dư suất.
4. Thiết kế tiêu chí nghiệm thu cho thất bại đã biết, hết hạn giữ, kết quả chưa rõ và đồng bộ sai phiên bản.
5. Đối chiếu tiền của từng bên trước và sau hủy C, tính số phải hoàn 180.000 và phân biệt hoàn chờ với hoàn thành công.
6. Kiểm chứng quyền truy cập và dấu vết khi có hồ sơ trùng hoặc kết quả đã tồn tại, không biến thao tác đặt lịch thành quyền sửa nghiệp vụ khác.

## 1. Bài toán vận hành và giới hạn của bài học

Một người có thể cần đặt nhiều dịch vụ trong cùng một lần đến cơ sở. Mỗi dịch vụ còn chỗ riêng không có nghĩa là cả hành trình có thể đặt được: lịch của người đó có thể chồng nhau, nguồn lực dùng chung có thể hết sức chứa, và khoảng cách giữa hai hẹn có thể nằm ngoài quy tắc vận hành đang áp dụng. Đối tượng cần tìm là **một tổ hợp lịch khả thi**, không chỉ là ba dòng lịch độc lập.

> **Giới hạn bắt buộc:** A, B, C trong bài là các dịch vụ ký hiệu của một cơ sở giả lập. Thứ tự, thời lượng chiếm chỗ và khoảng chờ chỉ phục vụ bài toán điều phối quầy, bàn giao phiếu và phân bổ nguồn lực trong mô phỏng. Chúng không đại diện cho dịch vụ thực tế, điều kiện chẩn đoán, chỉ định, trình tự điều trị hay thời gian thực hành y tế. Không áp dụng các số dưới đây cho người bệnh thật.

BA cần làm rõ được bốn câu hỏi:

1. Những lịch, nguồn lực và đối tượng nghiệp vụ nào phải được kiểm tra cùng nhau?
2. Tổ hợp nào thỏa thứ tự, khoảng chờ, sức chứa và giới hạn của người đặt?
3. Nếu một chỗ bị lấy mất trước khi xác nhận, chuyển phương án thế nào mà không đặt trùng hoặc thu tiền hai lần?
4. Khi đổi hoặc hủy một phần, từng hệ thống biết phiên bản nào và mỗi bên còn chịu bao nhiêu tiền?

Bài tập trung vào nghiệp vụ đặt lịch trong cơ sở y tế. Không nhắc lại quy trình phân tích yêu cầu chung đã có trong BUSINESS_ANALYSIS. Mọi mã hồ sơ, thời gian, giá tiền, phân bổ bên trả và chính sách hoàn dưới đây đều là dữ liệu học tập do tình huống tự định nghĩa, không phải quy định pháp luật hoặc quyền lợi bảo hiểm thực tế.

## 2. Không gộp hồ sơ, nhóm đặt lịch và lượt phục vụ thành một đối tượng

### 2.1. Mô hình nghiệp vụ tối thiểu

| Đối tượng | Vai trò trong bài | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh `P-008` | Định danh người được đặt; có mã cơ sở, trạng thái xác minh và lịch sử liên kết định danh | Cùng tên hoặc số điện thoại không chứng minh hai hồ sơ là một |
| Yêu cầu dịch vụ `REQ-A`, `REQ-B`, `REQ-C` | Đầu vào đã được cung cấp bởi bên có thẩm quyền, chỉ ra dịch vụ cần sắp lịch và trạng thái còn hiệu lực | Bộ đặt lịch không tự tạo hoặc thay đổi nội dung chỉ định chuyên môn |
| Nhóm đặt lịch `G-008` | Gom ba lịch con thành một hành trình; lưu phương án được chấp nhận và phiên bản quy tắc | Có nhóm không có nghĩa mọi lịch con đều đã được xác nhận |
| Lịch hẹn con `APT-A`, `APT-B`, `APT-C` | Cam kết một dịch vụ, người được đặt, khung giờ và tập nguồn lực cụ thể | Một hẹn không đồng nhất với hồ sơ hoặc một kết quả |
| Lịch nguồn lực và chỗ đặt | Biểu diễn khoảng mở, đóng, số chỗ và phần đã bị giữ/đặt | Chỗ hiển thị trống tại lúc tìm kiếm không bảo đảm còn trống lúc ghi nhận |
| Phiếu giữ chỗ `HOLD-*` | Giữ tạm đúng sức chứa cho một lần thử, có hạn và chủ sở hữu | Giữ chỗ không phải hẹn đã xác nhận, không chứng minh đã thu tiền |
| Lượt phục vụ/lượt khám | Theo dõi hoạt động tiếp nhận và thực hiện theo quy tắc tổ chức lượt của cơ sở | Ba hẹn không mặc nhiên phải tạo ba lượt; đặt lịch cũng không chứng minh người đó đã đến |
| Kết quả | Đối tượng riêng, gắn với yêu cầu dịch vụ và ngữ cảnh thực hiện, có phiên bản nếu sửa | Đổi giờ hẹn không cho phép sửa nội dung hoặc xóa lịch sử kết quả |
| Dòng phí và giao dịch tiền | Ghi phí của từng dịch vụ, phần từng bên chịu, đã nhận, đã hoàn và còn phải xử lý | `BOOKED` không có nghĩa `PAID`; phần dự kiến bên bảo hiểm chịu không phải tiền đã nhận |

Trong một triển khai có thể có lượt ở trạng thái dự kiến trước ngày đến. Cơ sở phải định nghĩa sự kiện tạo lượt và cách liên kết nhiều hẹn với lượt; không lấy quy ước “một hẹn = một lượt” làm mặc định. Sự phân biệt giữa kế hoạch hẹn và vòng đời lượt cũng xuất hiện trong tài liệu [HL7 FHIR R4 Appointment](https://hl7.org/fhir/R4/appointment.html) và [Encounter](https://hl7.org/fhir/R4/encounter.html).

`BookingGroup`, `Hold`, `RuleSet` và các trạng thái viết hoa trong bài là mô hình nội bộ được đề xuất cho tình huống. Chúng không phải các trường hoặc mã trạng thái chuẩn sẵn có của FHIR R4. Nếu tích hợp FHIR, cần lập ánh xạ riêng, thống nhất phiên bản và kiểm tra khả năng của hệ thống nhận.

### 2.2. Các liên kết phải theo được khi tra soát

```text
P-008
  └─ G-008, bookingVersion=1
       ├─ APT-A → REQ-A → dịch vụ A → dòng phí A
       ├─ APT-B → REQ-B → dịch vụ B → dòng phí B
       └─ APT-C → REQ-C → dịch vụ C → dòng phí C

Mỗi APT-* → chỗ đặt + nguồn lực + thời gian + lịch sử trạng thái
Mỗi giao dịch thu/hoàn → chứng từ gốc + dòng phí + bên trả + mã giao dịch
Mỗi kết quả, nếu có → yêu cầu dịch vụ + lượt thực hiện + phiên bản kết quả
```

Đổi phương án không tạo một hồ sơ người bệnh mới. Hủy một hẹn không xóa yêu cầu, chứng từ hoặc kết quả đã tồn tại. Việc có được hủy hoặc phải chuyển sang quy trình điều chỉnh phụ thuộc trạng thái thực tế và quyền của người thao tác.

## 3. Đặc tả quy tắc thứ tự và khoảng chờ

### 3.1. Bộ quy tắc giả lập `OPS-SEQ-v4`

Cơ sở giả lập ban hành bộ quy tắc để điều phối phiếu qua ba quầy. Bộ này có người duyệt, ngày hiệu lực, phiên bản và phạm vi cơ sở áp dụng. Nó không chứa quyết định chuyên môn.

| Thành phần | Quy tắc trong mô phỏng |
|---|---|
| Dịch vụ được yêu cầu | A, B, C, mỗi dịch vụ một chỗ cho cùng `P-008` |
| Quan hệ trước/sau | A trước B; B trước C, theo luồng bàn giao phiếu giả lập |
| Khoảng A → B | Tính từ kết thúc chỗ A đến bắt đầu chỗ B: từ 15 đến 45 phút, kể cả hai biên |
| Khoảng B → C | Tính từ kết thúc chỗ B đến bắt đầu chỗ C: từ 20 đến 60 phút, kể cả hai biên |
| Đặt ban đầu | Chỉ xác nhận nhóm khi cả ba lịch con và toàn bộ nguồn lực đều được giữ/đặt thành công |
| Sức chứa | Mỗi chỗ trong dữ liệu mẫu có một suất; không cho phép đặt vượt |
| Phạm vi thời gian | Cùng ngày mô phỏng D, múi giờ `Asia/Ho_Chi_Minh`; hành trình kết thúc không sau 11:00 |
| Giới hạn người đặt | Có thể tham gia toàn bộ hành trình; không có hẹn khác trong cửa sổ của bộ dữ liệu mẫu |
| Xếp hạng phương án hợp lệ | Kết thúc sớm hơn; nếu bằng nhau thì tổng khoảng chờ ngắn hơn; nếu vẫn bằng nhau thì bắt đầu sớm hơn |
| Thay phương án | Phải hiển thị lại giờ và phí; người đặt xác nhận trước khi cam kết phương án khác |

Các giá trị phút là quy tắc hành chính **chỉ của bộ dữ liệu mô phỏng**. Nếu tài liệu cấu hình thực tế thiếu khoảng chờ, BA ghi nhận thiếu dữ kiện và chuyển chủ sở hữu quy trình làm rõ; không tự suy ra từ ví dụ hoặc nguồn trên mạng.

### 3.2. Chọn đúng mốc để tính

Với hai lịch con liên tiếp `i`, `j`:

```text
gap(i,j) = start(j) - end(i)

Thỏa quan hệ i → j khi:
  minGap(i,j) <= gap(i,j) <= maxGap(i,j)

Không có lịch trùng người/nguồn lực khi mọi khoảng chiếm dụng liên quan
không giao nhau và tổng phần sử dụng không vượt sức chứa.
```

Các khung chiếm dụng được quy ước là `[start, end)`: có đầu, không có cuối. Hai khung sát nhau có thể không chồng thời gian nhưng vẫn sai nếu quy tắc yêu cầu một khoảng chờ dương. Không lấy `start(B) - start(A)` thay cho khoảng chờ.

Nếu cơ sở mô phỏng có thêm thời gian di chuyển hoặc bàn giao riêng, phải chỉ rõ chúng đã nằm trong `minGap` hay là ràng buộc độc lập. Không vừa cộng vào thời gian chiếm chỗ vừa cộng lại vào khoảng chờ. Bài này đã bao gồm mọi đệm vận hành trong các giá trị cấu hình, không cộng thêm.

Trong lịch thực tế, sức chứa có thể lớn hơn một. Kiểm tra phải đếm cả phần đặt đã xác nhận và phần giữ tạm còn hiệu lực, tránh đếm một phiếu giữ và hẹn chuyển đổi từ chính phiếu đó thành hai suất. FHIR phân biệt [Schedule](https://hl7.org/fhir/R4/schedule.html), là lịch nguồn lực, với [Slot](https://hl7.org/fhir/R4/slot.html), là chỗ thời gian có thể phân bổ; sức chứa một suất ở đây là giả định tình huống, không phải giới hạn chung của chuẩn.

### 3.3. Phân biệt điều kiện bắt buộc và tiêu chí ưu tiên

**Điều kiện bắt buộc:** định danh đã được xác minh theo quy trình; yêu cầu dịch vụ còn hiệu lực; thứ tự và khoảng chờ đúng; người và nguồn lực không xung đột; chỗ chưa bị khóa; phiên bản áp dụng còn được phép dùng; người đặt có quyền.

**Tiêu chí ưu tiên:** hành trình kết thúc sớm, chờ ít, hoặc ít đổi quầy hơn nếu cơ sở có quy định. Chỉ dùng tiêu chí ưu tiên để xếp hạng các phương án đã qua toàn bộ điều kiện bắt buộc. Không vì phương án “thuận tiện nhất” mà bỏ qua sức chứa hoặc quyền truy cập.

Nếu quy tắc trước/sau được mở rộng thành đồ thị nhiều dịch vụ, cấu hình phải không có chu trình. Cấu hình đồng thời yêu cầu A trước B và B trước A là lỗi cấu hình, không phải lý do để bộ đặt lịch tự bỏ một điều kiện.

## 4. Kiểm chứng cả tổ hợp bằng bộ dữ liệu cụ thể

### 4.1. Chỗ còn trống tại ảnh chụp tìm kiếm `Q17`

Tất cả giờ trong bảng là giờ hành chính giả lập ngày D. Thời lượng 20/20/15 phút chỉ là phần chiếm chỗ trong bộ dữ liệu điều phối, không mô tả thời gian thực hiện y tế. Mỗi chỗ có một suất. A sử dụng quầy `K-A` và nhóm trực `N-A`; B sử dụng `K-B`, `N-B`; C sử dụng `K-C`, `N-C`. Tại `Q17`, cả quầy và nhóm trực tương ứng đều còn khả dụng cho các khung được liệt kê.

| Dịch vụ | Mã chỗ | Bắt đầu | Kết thúc | Bộ nguồn lực |
|---|---|---|---|---|
| A | A1 | 08:00 | 08:20 | K-A, N-A |
| A | A2 | 08:30 | 08:50 | K-A, N-A |
| A | A3 | 09:00 | 09:20 | K-A, N-A |
| B | B1 | 08:30 | 08:50 | K-B, N-B |
| B | B2 | 09:10 | 09:30 | K-B, N-B |
| B | B3 | 09:40 | 10:00 | K-B, N-B |
| C | C1 | 09:00 | 09:15 | K-C, N-C |
| C | C2 | 10:00 | 10:15 | K-C, N-C |
| C | C3 | 10:30 | 10:45 | K-C, N-C |

Ngoài chỗ dịch vụ, hệ thống phải kiểm tra lịch bận của từng nguồn lực và của `P-008` trên mọi kênh đặt mà cơ sở quản lý. Không dùng một cờ “dịch vụ B còn chỗ” thay cho việc kiểm tra `K-B` và `N-B`. Nếu một nhóm trực dùng chung cho hai quầy, hai lịch quầy riêng không làm nhóm trực có thêm sức chứa.

### 4.2. Vì sao chọn từng chỗ sớm nhất sẽ sai?

- A1 → B1: `08:30 - 08:20 = 10 phút`, dưới mức tối thiểu 15 phút.
- A1 → B2: `09:10 - 08:20 = 50 phút`, vượt mức tối đa 45 phút.
- A1 → B3: khoảng 80 phút, cũng vượt mức tối đa.
- A2 → B2 hợp lệ: `09:10 - 08:50 = 20 phút`.
- Với B2, C1 đã bắt đầu trước khi B2 kết thúc nên không thể dùng; C2 có khoảng 30 phút, C3 có khoảng 60 phút, đều hợp lệ.
- A3 → B3 hợp lệ với khoảng 20 phút; B3 → C2 chỉ có 0 phút nên sai; B3 → C3 có 30 phút nên đúng.

Để không bỏ sót tổ hợp, đối chiếu **mọi cặp** dưới đây. Mỗi ô ghi số phút và kết luận theo đúng cạnh; dấu âm nghĩa là chỗ sau bắt đầu trước khi chỗ trước kết thúc, không phải một khoảng chờ được phép.

| A → B, yêu cầu 15–45 phút | B1 bắt đầu 08:30 | B2 bắt đầu 09:10 | B3 bắt đầu 09:40 |
|---|---|---|---|
| A1 kết thúc 08:20 | 10: dưới tối thiểu | 50: vượt tối đa | 80: vượt tối đa |
| A2 kết thúc 08:50 | -20: sai thứ tự thời gian | 20: đạt | 50: vượt tối đa |
| A3 kết thúc 09:20 | -50: sai thứ tự thời gian | -10: sai thứ tự thời gian | 20: đạt |

| B → C, yêu cầu 20–60 phút | C1 bắt đầu 09:00 | C2 bắt đầu 10:00 | C3 bắt đầu 10:30 |
|---|---|---|---|
| B1 kết thúc 08:50 | 10: dưới tối thiểu | 70: vượt tối đa | 100: vượt tối đa |
| B2 kết thúc 09:30 | -30: sai thứ tự thời gian | 30: đạt | 60: đạt tại biên trên |
| B3 kết thúc 10:00 | -60: sai thứ tự thời gian | 0: dưới tối thiểu | 30: đạt |

Chỉ nối những cạnh cùng đạt: A2 → B2 nối được C2 hoặc C3; A3 → B3 chỉ nối được C3. Mọi tổ hợp còn lại đều chứa ít nhất một cạnh bị loại. Kết luận này vẫn phụ thuộc giả định lịch người, nguồn lực, quyền và thời hạn ở Q17 đều đạt; bảng khoảng chờ không thay kiểm tra sức chứa tại lúc giữ chỗ.

Do đó, “A1 là giờ sớm nhất nên chọn A1 trước rồi tìm tiếp” sẽ bỏ lỡ các phương án khả thi. Phải xét tổ hợp và có thể quay lại chọn A2 hoặc A3.

### 4.3. Toàn bộ phương án khả thi của bộ dữ liệu

Với các giả định nêu trên, chỉ có ba tổ hợp thỏa quy tắc:

| Phương án | Bộ chỗ | Chờ A → B | Chờ B → C | Tổng chờ | Cả hành trình | Xếp hạng |
|---|---|---:|---:|---:|---|---:|
| PA-1 | A2, B2, C2 | 20 phút | 30 phút | 50 phút | 08:30–10:15, 105 phút | 1 |
| PA-2 | A2, B2, C3 | 20 phút | 60 phút | 80 phút | 08:30–10:45, 135 phút | 3 |
| PA-3 | A3, B3, C3 | 20 phút | 30 phút | 50 phút | 09:00–10:45, 105 phút | 2 |

Tổng thời gian chiếm chỗ của ba dịch vụ là `20 + 20 + 15 = 55 phút`. Vì vậy PA-1 và PA-3 đều có tổng hành trình `55 + 50 = 105 phút`. PA-2 có `55 + 80 = 135 phút`. Đây là cách đối chiếu để phát hiện tính sai khoảng chờ hoặc nhầm tổng thời gian.

PA-1 đứng đầu vì kết thúc sớm nhất. PA-3 đứng trên PA-2 vì cùng kết thúc 10:45 nhưng ít chờ hơn. Không cần mở một chỗ vượt sức chứa để đạt thứ hạng tốt hơn.

Khi bổ sung lịch bận cá nhân, quầy đóng đột xuất hoặc nguồn lực bị chặn, tập khả thi có thể ít hơn. Kết quả ở bảng không được mang sang một ảnh chụp dữ liệu khác mà không kiểm tra lại.

## 5. Từ phương án đề xuất đến lịch được cam kết

### 5.1. Những điểm cần tái kiểm tra

Không có một lần kiểm tra duy nhất bảo đảm đúng cho cả quá trình. Ít nhất phải kiểm tra tại các điểm sau:

| Điểm kiểm tra | Cần kiểm tra lại | Nếu không còn đúng |
|---|---|---|
| Trước tìm phương án | Định danh, yêu cầu dịch vụ, quyền đặt, phiên bản quy tắc, giới hạn người đặt | Chặn hoặc yêu cầu xử lý dữ kiện; không tự tạo phương án bằng đầu vào đoán |
| Khi lập tổ hợp | Toàn bộ cạnh trước/sau, khoảng chờ, lịch bận người và từng nguồn lực | Loại tổ hợp và nêu lý do theo quy tắc |
| Khi giữ chỗ | Sức chứa hiện hành, phiên bản chỗ, quyền của lần thử, thời hạn giữ | Không coi ảnh chụp Q17 là bằng chứng còn suất |
| Khi xác nhận | Giữ chỗ còn hiệu lực, chủ sở hữu, mọi lịch con, phạm vi chấp nhận và báo giá | Không xác nhận một phần trái chính sách; giải phóng phần giữ của lần thử |
| Khi đổi/hủy | Trạng thái từng lịch con, thực hiện thực tế, phí đã phát sinh, phiên bản hiện hành | Chuyển nhánh xử lý có phê duyệt, không xóa dấu vết |
| Khi tiếp nhận | Đúng người, đúng phiên bản hành trình, dịch vụ còn hiệu lực, trạng thái đồng bộ | Không dùng bản in hoặc thông báo cũ để ghi đè lịch mới |

HL7 cũng lưu ý rằng thấy giờ khả dụng chưa bảo đảm tạo hẹn thành công; còn các điều kiện và nguồn lực phải kiểm tra tại lúc đặt. Bài áp dụng nguyên tắc này thành các điểm kiểm chứng vận hành cụ thể, không coi FHIR là bộ giải thứ tự và khoảng chờ thay cho cơ sở. [Nguồn: FHIR R4 Appointment](https://hl7.org/fhir/R4/appointment.html).

### 5.2. Giữ tạm và xác nhận khác nhau

Ví dụ hợp đồng nghiệp vụ của cơ sở giả lập quy định giữ tạm tối đa 120 giây theo đồng hồ của hệ thống sở hữu chỗ. Đây là thời hạn kỹ thuật giữ suất, không liên quan đến thời gian y tế.

Mỗi phiếu giữ phải có mã nhóm, mã lần thử, mã chỗ, nguồn lực, lượng sức chứa, thời điểm hết hạn và phiên bản. Khi hết hạn, phần giữ không còn được dùng để xác nhận; người dùng phải kiểm tra lại chỗ. Quy trình giải phóng cũng chỉ được giải phóng phiếu giữ của đúng lần thử, không mở chỗ đã được người khác đặt.

Trong **một hệ thống sở hữu toàn bộ chỗ**, nghiệp vụ yêu cầu thao tác cam kết ba hẹn phải nhất quán: hoặc đủ ba hẹn với sức chứa tương ứng, hoặc không hẹn nào của lần thử được coi là đã xác nhận. Bản ghi sự kiện chờ phát đi cần gắn với chính lần cam kết này để không có hẹn đã ghi nhưng hoàn toàn mất thông báo đồng bộ.

Trong **nhiều hệ thống cùng sở hữu chỗ**, không giả định một giao dịch cục bộ có thể khóa tất cả. Cần thỏa thuận khả năng giữ chỗ, xác nhận, truy vấn kết quả và bù trừ với từng bên. Nếu một bên chưa trả lời, nhóm ở `CONFIRMING` hoặc `RECOVERY_REQUIRED`, không được nói “đã đặt đủ”. Nếu phải hủy phần đã đặt để bù trừ, phải giữ lịch sử và theo dõi việc bên đó xác nhận đã hủy, không chỉ xóa dòng ở giao diện tổng.

Các trạng thái trên là nội bộ. Nếu chọn FHIR transaction để gom thao tác trên một máy chủ có hỗ trợ, vẫn phải kiểm tra khả năng cụ thể, kiểm soát phiên bản và quy tắc sức chứa. Chuẩn mô tả transaction và conditional create nhưng không tự biến một chuỗi hệ thống độc lập thành giao dịch nguyên tử. [Nguồn: FHIR R4 RESTful API](https://hl7.org/fhir/R4/http.html).

### 5.3. Luồng chuyển phương án có kiểm soát

```mermaid
flowchart TD
    A["Nhận ba yêu cầu dịch vụ và định danh đã kiểm chứng"] --> B["Lấy quy tắc vận hành và lịch nguồn lực"]
    B --> C["Tìm toàn bộ tổ hợp hợp lệ từ dữ liệu hiện hành"]
    C --> D{"Có phương án?"}
    D -- Không --> E["Giải thích điều kiện không thỏa và xin đổi phạm vi tìm"]
    D -- Có --> F["Hiển thị hành trình và phân bổ phí"]
    F --> G{"Người đặt chấp nhận?"}
    G -- Không --> X["Dừng lần thử, không cam kết hoặc thu tiền"]
    G -- Có --> H["Giữ chỗ và kiểm tra lại sức chứa"]
    H --> I{"Đủ ba chỗ và giữ còn hiệu lực?"}
    I -- Không --> J["Giải phóng phần giữ đúng chủ sau khi xác định chưa cam kết"]
    J --> B
    I -- Có --> K["Tái kiểm tra quy tắc và yêu cầu cam kết ba hẹn"]
    K --> L{"Kết quả tại nguồn sở hữu?"}
    L -- "Thất bại chắc chắn" --> J
    L -- "Chưa rõ" --> M["Tra kết quả theo mã cũ, không tạo giao dịch mới"]
    M --> P{"Đã xác định được?"}
    P -- Có --> L
    P -- Không --> R["Đưa vào đối soát có người phụ trách, không báo đã đặt đủ"]
    L -- "Đủ ba hẹn" --> N["Phát phiên bản hành trình đã xác nhận"]
    N --> O["Đồng bộ tiếp nhận và tài chính, theo dõi phản hồi"]
```

Nếu không có phương án, có thể đề xuất đổi ngày hoặc mở rộng cửa sổ giờ rồi xin người đặt chấp nhận. Không tự đổi dịch vụ, đảo thứ tự hay nới khoảng chờ bắt buộc. Nếu muốn thay quy tắc vận hành, phải đi theo quy trình cấu hình và phê duyệt, không dùng quyền sửa lịch để lách quy tắc.

## 6. Sản phẩm mẫu: mất B2 rồi chuyển sang PA-3

### 6.1. Diễn biến và trạng thái mong đợi

Bộ đặt lịch giả lập `S` là nơi sở hữu có thẩm quyền đối với toàn bộ chỗ trong ca này. Ứng dụng tiếp nhận và tài chính là các hệ thống nhận dữ liệu đồng bộ. Không có hệ thống bên ngoài nào giữ một phần chỗ trong ca chính.

1. Nhân viên được phân quyền xác minh `P-008`, chọn ba yêu cầu còn hiệu lực và nhận PA-1, PA-3, PA-2 từ ảnh chụp Q17.
2. Người đặt chọn PA-1, đã nhìn thấy giờ A2/B2/C2 và bảng giá ở mục 8. Hệ thống tạo lần thử `TRY-01` cho nhóm nháp `G-008`.
3. Khi `TRY-01` giữ chỗ, kênh khác vừa đặt thành công B2. Kiểm tra sức chứa hiện hành thất bại ở B2. Mọi phần A2/C2 đã giữ bởi `TRY-01` được giải phóng. Không tạo ba hẹn xác nhận, không thu tiền và không hủy hẹn B2 của kênh kia.
4. Khi tìm lại ở Q18, PA-1 và PA-2 đều bị loại vì cùng cần B2. PA-3 còn hợp lệ nếu A3/B3/C3 và các nguồn lực vẫn trống. Hệ thống kiểm tra lại toàn tổ hợp, không chỉ thay B2 bằng B3.
5. Người đặt được thông báo hành trình mới 09:00–10:45 thay cho 08:30–10:15; phí giả lập giữ nguyên nhưng vẫn được hiển thị lại. Chỉ sau khi người đặt đồng ý mới tạo `TRY-02`.
6. `TRY-02` giữ đủ A3/B3/C3, kiểm tra quy tắc `OPS-SEQ-v4`, rồi cam kết `APT-A`, `APT-B`, `APT-C`. Nhóm `G-008` có `bookingVersion=1`, `bookingStatus=BOOKED`.
7. Sự kiện xác nhận phiên bản 1 được gửi đến ứng dụng tiếp nhận và tài chính. Cả hai phản hồi đã nhận cùng bộ ba hẹn. Chứng từ thu phần người bệnh ở mục 8 chỉ được tạo một lần theo yêu cầu thu hợp lệ.

**Vì sao không thay riêng B?** Nếu giữ A2 nhưng thay B2 bằng B3, khoảng A2 → B3 là `09:40 - 08:50 = 50 phút`, vượt mức tối đa 45 phút. Thay C2 bằng C3 cũng không sửa được vi phạm A → B. Cần đổi cả tổ hợp thành A3/B3/C3.

### 6.2. Phân biệt mất chỗ với không biết kết quả

- **Đã biết thất bại:** B2 hết suất và `TRY-01` chưa cam kết. Giải phóng phần giữ đúng chủ, lập phương án khác.
- **Không biết kết quả:** yêu cầu cam kết `TRY-02` bị hết thời gian chờ phản hồi. Có thể hệ thống S đã ghi thành công. Trước khi thử một giao dịch mới, phải truy vấn S theo mã yêu cầu cũ. Không suy ra thất bại chỉ từ lỗi mạng.
- **Đã biết thành công nhưng giao diện chưa cập nhật:** đọc lại `G-008/version=1`, không tạo thêm `G-009` cho cùng lần bấm.

Mã chống lặp phải gắn với một thao tác và nội dung đã gửi. Gửi lại cùng mã, cùng nội dung trả cùng kết quả; dùng cùng mã cho phương án khác phải bị từ chối hoặc được xử lý theo hợp đồng đã định nghĩa, không âm thầm ghi đè. `TRY-01` và `TRY-02` là hai lần thử có liên kết, không phải hai lần thu tiền.

### 6.3. Bộ đầu ra nghiệm thu và lý do thiết kế

Đầu vào là `P-008`, ba yêu cầu `REQ-A/B/C`, Q17/Q18, `OPS-SEQ-v4`, `PRICE-v2` và việc người đặt chấp nhận PA-3. Bộ đầu ra hoàn chỉnh của ca đặt thành công phải đọc lại được như sau:

| Thành phần | Giá trị/bằng chứng đầu ra |
|---|---|
| Lần thử cũ | `TRY-01` thất bại do B2 hết suất; không có hẹn cam kết, không thu tiền, không còn giữ A2/C2 của lần thử này |
| Nhóm xác nhận | `G-008`, phiên bản 1, `BOOKED`, `OPS-SEQ-v4`, `PRICE-v2`, liên kết `TRY-02` và bằng chứng chấp nhận PA-3 |
| Lịch con A | `APT-A`, `REQ-A`, A3, 09:00–09:20 ngày D, `Asia/Ho_Chi_Minh`, K-A/N-A, một suất |
| Lịch con B | `APT-B`, `REQ-B`, B3, 09:40–10:00 cùng ngày/múi giờ, K-B/N-B, một suất |
| Lịch con C | `APT-C`, `REQ-C`, C3, 10:30–10:45 cùng ngày/múi giờ, K-C/N-C, một suất |
| Kiểm chứng thời gian | Khoảng chờ 20/30 phút, tổng chờ 50, chiếm chỗ 55, hành trình 105 phút, kết thúc trước 11:00 |
| Hội tụ dữ liệu | Tiếp nhận và tài chính cùng xác nhận `G-008/version=1`, cùng ba lịch con, không dòng phí hoặc hẹn lặp |
| Tài chính sau thu hợp lệ | Một khoản thu người bệnh 400.000; bảo hiểm thực nhận 0, phần dự kiến 600.000; tham chiếu chứng từ gốc, không coi dự kiến là tiền mặt |
| Lưu vết | Người/nguồn thao tác, trạng thái trước/sau, hai lần thử, lý do mất B2, phiên bản quy tắc và báo giá, người chấp nhận, thời điểm có múi giờ |

Bốn lựa chọn thiết kế cần giải thích được:

1. **Nhóm có phiên bản nhưng lịch con vẫn có định danh riêng:** kiểm tra được cả hành trình và truy vết hủy riêng C; không đánh mất A/B khi một phần thay đổi.
2. **Tách ảnh chụp tìm kiếm khỏi cam kết:** Q17 phục vụ đề xuất, còn sức chứa tại nguồn quyết định kết quả. Nhờ vậy hai kênh không được cùng thắng B2 chỉ vì đã nhìn thấy ô trống.
3. **Giải phóng theo chủ lần thử và tái tính toàn tổ hợp:** bảo vệ hẹn của kênh khác; ngăn cách sửa riêng B làm A2 → B3 vượt 45 phút.
4. **Tách chỗ, đồng bộ và tiền:** chỗ có thể đã đặt trong khi quầy chưa nhận hoặc hoàn tiền chưa xong. Mỗi trục có bằng chứng riêng, không dùng một cờ xanh che lỗi của trục khác.

### 6.4. Tiêu chí chấp nhận Given–When–Then

| Mã | Given: điều kiện đầu | When: thao tác/sự kiện | Then: kết quả phải kiểm chứng |
|---|---|---|---|
| AC-01 | Q17, ba yêu cầu hợp lệ, mọi nguồn lực trống | Tìm và xếp hạng | Đúng ba phương án, thứ tự PA-1 → PA-3 → PA-2; không đề xuất A1 |
| AC-02 | Đã chọn PA-1, B2 vừa bị kênh khác đặt | `TRY-01` kiểm tra giữ | Thất bại toàn lần thử; chỉ giải phóng giữ của mình, không hẹn xác nhận và không thu |
| AC-03 | Q18 chỉ còn PA-3 hợp lệ | Người đặt chưa chấp nhận giờ mới | Không tự đặt PA-3; hiển thị 09:00–10:45 và phân bổ 400.000/600.000, chờ chấp nhận hoặc dừng |
| AC-04 | PA-3 được chấp nhận, đủ giữ còn hạn | `TRY-02` cam kết thành công | Đúng bộ đầu ra ở mục 6.3; không đồng thời chiếm A2/C2; gửi sự kiện gắn với lần cam kết |
| AC-05 | Gửi cam kết nhưng hết thời gian chờ | Giao diện yêu cầu thử lại | Tra nguồn theo mã cũ; nếu đã thành công thì trả bộ hẹn cũ, nếu chưa rõ thì đối soát, không đặt/thu mới |
| AC-06 | Nguồn xác nhận đã từ chối toàn cam kết, hoặc giữ đã hết hạn trước cam kết | Phục hồi lần thử | Không báo `BOOKED`; xác minh và giải phóng phần giữ còn lại đúng chủ, tìm lại và xin chấp nhận khi phương án đổi |
| AC-07 | Người bệnh đã trả 400.000, A/B hoàn tất, C chưa bắt đầu, hủy được duyệt theo mục 8 | Hủy C và xử lý hoàn | Giữ lịch sử A/B, giảm phí C, phải hoàn 180.000; chỉ sau xác nhận hoàn mới có tiền ròng 220.000; bảo hiểm dự kiến còn 280.000, không hoàn tiền cho bảo hiểm |

Nhánh AC-07 là phần tiếp nối tài chính được triển khai đầy đủ ở mục 8, không cộng thêm một lần thu 400.000 vào ca đặt. Các tiêu chí là sản phẩm đặc tả của cơ sở mô phỏng, không phải yêu cầu mặc định do FHIR quy định.

## 7. Đồng bộ, thay lịch và phục hồi

### 7.1. Không chỉ có một cờ “thành công”

Nên theo dõi ít nhất ba trục độc lập:

| Trục | Ví dụ trạng thái nội bộ | Ý nghĩa |
|---|---|---|
| Đặt lịch | `DRAFT`, `HELD`, `CONFIRMING`, `BOOKED`, `PARTIALLY_CANCELLED`, `CANCELLED` | Phản ánh cam kết chỗ và tình trạng các lịch con |
| Đồng bộ | `PENDING`, `CONVERGED`, `ATTENTION` | Các bên cần dùng dữ liệu đã nhận đúng phiên bản hay chưa |
| Tài chính | `NOT_COLLECTED`, `PARTIALLY_COLLECTED`, `COLLECTED`, `REFUND_PENDING`, `REFUNDED` | Theo dõi khoản tiền thực nhận/hoàn; khi triển khai phải xác định rõ áp dụng cho nhóm, bên trả hay giao dịch |

Trong ca chính, S xác nhận đủ chỗ thì nhóm có thể `BOOKED` trong khi tiếp nhận còn `PENDING`. Người dùng phải thấy thông tin đúng: “Chỗ đã xác nhận; dữ liệu quầy đang đồng bộ”, không phải “đang giữ tạm”, cũng không che giấu việc quầy chưa nhận lịch. Chỉ đánh dấu `CONVERGED` khi các bên bắt buộc xác nhận đúng phiên bản. Với bên ngoài sở hữu chỗ, quy tắc xác nhận nhóm khác như đã nêu ở mục 5.

### 7.2. Hợp đồng sự kiện và phản hồi

Tối thiểu phải có mã sự kiện, nhóm và phiên bản nhóm, danh sách lịch con cùng phiên bản, mã yêu cầu nguồn, mã dịch vụ, mã cơ sở, thời gian có múi giờ, trạng thái, mã quy tắc và mã tham chiếu tài chính được phép chia sẻ. Không gửi kết quả, thông tin chi tiết hồ sơ hay dữ liệu thừa cho một bên chỉ cần lịch.

Bên nhận cần:

- Nhận lại cùng sự kiện thì không sinh lịch con, dòng phí hoặc thông báo thứ hai.
- Nhận phiên bản cũ sau phiên bản mới thì không ghi đè hành trình mới. Nếu thấy thiếu một phiên bản cần thiết, yêu cầu bản chụp hiện hành từ nguồn có thẩm quyền theo hợp đồng đồng bộ.
- Trả lại mã nhóm và phiên bản đã áp dụng, không chỉ trả một mã “đã nhận” chung chung.
- Có hàng đợi lỗi, người phụ trách và cơ chế đối soát để xử lý sự kiện bị kẹt; lỗi gửi thông báo không được biến thành một lần đặt mới.

Bằng chứng hội tụ cho `G-008/version=1` phải xác nhận cùng A3/B3/C3, cùng trạng thái và không có phí lặp. Thông báo ra ngoài chỉ dùng hành trình đã xác nhận. Nếu bản thông báo cũ đã được gửi trước một lần thay đổi sau đó, thông báo mới phải ghi rõ đã thay thế phiên bản nào.

### 7.3. Đổi lịch sau khi đã đặt

Đổi một lịch con có thể làm hỏng cả hai cạnh phụ thuộc quanh nó. Khi đổi B, phải xét A → B và B → C; khi đổi A, phải xét các lịch phía sau và mọi lịch bận khác của người đó. Cần phân biệt:

- **Chưa cam kết phương án mới:** lịch cũ vẫn là lịch có hiệu lực; phương án mới chỉ là đề nghị hoặc phần giữ tạm.
- **Đã cam kết thay thế:** phát phiên bản nhóm mới; lịch cũ được đánh dấu thay thế/hủy theo hợp đồng, không để cả hai cùng giữ suất ngoài khoảng chuyển đổi được kiểm soát.
- **Đang ở trạng thái không rõ kết quả:** tra nguồn trước khi giải phóng chỗ cũ hoặc thu bổ sung.
- **Đã có dịch vụ hoàn tất:** không đổi ngược thời gian lịch sử để làm đẹp hành trình. Bộ phận điều phối quyết định phương án cho phần còn lại theo chính sách vận hành đã duyệt.

Quy trình chuyển đổi phải nói rõ có được giữ tạm cả lịch cũ và mới hay không, trong bao lâu và cách chống việc chiếm nhiều suất trái chính sách. Không giả định mọi bên ngoài đều hỗ trợ đổi lịch nguyên tử.

## 8. Trách nhiệm tài chính theo từng dịch vụ và từng bên

### 8.1. Báo giá giả lập `PRICE-v2`

Đơn vị: đồng Việt Nam. Tình huống **giả định** một hợp đồng thanh toán mô phỏng phân bổ cố định như bảng; không suy ra tỷ lệ từ tên dịch vụ. Phần “bên bảo hiểm” chỉ là trách nhiệm dự kiến theo dữ liệu bài tập, còn tiền thực nhận được theo dõi riêng. Quy trình đặt lịch không tự xác nhận quyền lợi thực tế.

| Dịch vụ | Phí giả lập | Người bệnh chịu | Bên bảo hiểm dự kiến chịu |
|---|---:|---:|---:|
| A | 200.000 | 100.000 | 100.000 |
| B | 300.000 | 120.000 | 180.000 |
| C | 500.000 | 180.000 | 320.000 |
| **Tổng** | **1.000.000** | **400.000** | **600.000** |

Kiểm tra từng dòng và toàn nhóm: `phí = người bệnh chịu + bên bảo hiểm dự kiến chịu`. Trong mô phỏng, đặt chỗ thành công xong mới thu đủ phần người bệnh là 400.000. Đến thời điểm này chưa nhận tiền nào từ bên bảo hiểm, vì vậy:

- Tiền thực nhận: 400.000 từ người bệnh, 0 từ bên bảo hiểm.
- Phần người bệnh còn cần thu theo báo giá: 0.
- Phần bên bảo hiểm dự kiến cần xử lý: 600.000; chưa được coi là tiền đã nhận hoặc một khoản đã được chấp thuận chi trả.

Không thu lại khi chuyển từ PA-1 thất bại sang PA-3 vì PA-1 chưa có giao dịch thu. Nếu thiết kế thực tế có đặt cọc hoặc khoản giữ tiền trước khi đặt, phải mô hình riêng mã giao dịch, trạng thái, giải tỏa/hoàn và đối soát; không lấy quy tắc đơn giản của ca này áp dụng ngược.

### 8.2. Nhánh hủy C sau khi đã thu phần người bệnh

Đây là nhánh tiếp theo của ca chính, không phải một bộ tiền mới để cộng thêm. Sau đó A, B đã được ghi nhận hoàn tất trong mô phỏng; C chưa bắt đầu. Bộ phận có quyền chấp nhận yêu cầu hủy C. Chính sách học tập quy định hủy C chưa thực hiện thì không thu phí C và không có phí hủy. Việc này không chứng minh cả hành trình ban đầu đã hoàn tất: nhóm trở thành `PARTIALLY_CANCELLED`, giữ nguyên lịch sử A/B.

| Chỉ tiêu sau điều chỉnh | A + B còn hiệu lực | C bị hủy | Toàn nhóm sau điều chỉnh |
|---|---:|---:|---:|
| Phí còn tính | 500.000 | 0 | 500.000 |
| Người bệnh còn chịu | 220.000 | 0 | 220.000 |
| Bên bảo hiểm dự kiến còn chịu | 280.000 | 0 | 280.000 |

Người bệnh đã trả 400.000, phần còn chịu là 220.000, nên số phải hoàn là `400.000 - 220.000 = 180.000`. Bên bảo hiểm chưa trả khoản nào: **không có tiền để hoàn cho bên này**; chỉ điều chỉnh giảm phần dự kiến của C là 320.000, còn 280.000 cho A/B.

Sau khi giao dịch hoàn thực sự thành công:

```text
Tiền nhận từ người bệnh:         400.000
Trừ tiền hoàn cho người bệnh:    180.000
Tiền mặt ròng của nhóm:          220.000
Phần bảo hiểm dự kiến chưa nhận: 280.000
Phí còn tính:                   500.000 = 220.000 + 280.000
```

Nếu lệnh hoàn còn đang chờ, không được trình bày 180.000 là “đã hoàn”. Phải tách số phải hoàn, số đã hoàn và số còn chờ. Hủy chỗ C và hoàn tiền là hai chuỗi có liên kết nhưng không đồng nghĩa; việc chỗ đã được mở lại không chứng minh hoàn tiền thành công.

Dòng phí C và chứng từ gốc được giữ lại, có bản điều chỉnh cùng lý do và người duyệt. Nếu báo giá hoặc quyền lợi dự kiến thay đổi khi chuyển phương án, cần hiển thị phần chênh của từng bên và xin chấp nhận lại; không tự chuyển khoản bị từ chối của bên bảo hiểm thành nợ người bệnh.

### 8.3. Khi hủy hoặc hoàn không đi hết luồng

Sau khi xác nhận hủy C tại nguồn, nhóm phát phiên bản 2 với `PARTIALLY_CANCELLED`; tiếp nhận và tài chính cần áp dụng bản này, trong khi bản 1 vẫn được giữ để tra lịch sử. Trước khi có bằng chứng hủy ở nguồn, không chỉ xóa C trên màn hình rồi coi chỗ đã được mở lại. Nếu hủy bị từ chối vì trạng thái thực hiện đã thay đổi, dừng nhánh hoàn tự động và chuyển người có quyền xem xét, không áp chính sách “chưa thực hiện” cho dịch vụ đã hoàn tất.

Với nghĩa vụ hoàn C đã được duyệt, dùng mã nghĩa vụ riêng gắn chứng từ thu gốc, ví dụ `RF-G008-C-01`. Theo dõi lệnh gửi, phản hồi và đối soát, không dùng mã nhóm đơn thuần thay cho mã giao dịch tiền.

| Kết quả xử lý hoàn | Sổ tiền và giao diện | Hành động kế tiếp |
|---|---|---|
| Chưa gửi hoặc đang chờ xử lý | Phải hoàn 180.000, đã hoàn 0, còn chờ 180.000; thực nhận ròng vẫn 400.000 | Ghi người phụ trách và hạn xử lý nội bộ; không hiển thị “đã hoàn” |
| Bị từ chối chắc chắn, chưa chuyển tiền | Phải hoàn còn 180.000, đã hoàn 0; lưu mã/lý do thất bại | Người có quyền sửa dữ kiện hoặc chọn cách hoàn được duyệt; kiểm tra lệnh cũ đã dừng trước khi tạo lần thử liên kết mới |
| Hết thời gian chờ, chưa rõ kết quả | Chưa đủ bằng chứng ghi đã hoàn hoặc ghi chắc chắn thất bại | Tra cứu nhà cung cấp/sổ giao dịch theo mã cũ; giữ trạng thái đối soát, không gửi lệnh độc lập mới |
| Đã xác nhận thành công và đối soát | Đã hoàn 180.000, còn chờ 0; thực nhận ròng 220.000 | Lưu mã giao dịch thành công và thời điểm, cập nhật tình trạng tài chính; phản hồi lặp không tạo bút toán mới |

Tổng hoàn thành công cho nghĩa vụ này không vượt 180.000; nếu lần thử trước thành công thì chặn lần hoàn tiếp theo. Trong mọi nhánh chờ/thất bại, phần bảo hiểm dự kiến sau điều chỉnh vẫn 280.000 và thực nhận bảo hiểm vẫn 0. Khoản 180.000 còn phải trả lại không được cộng thành doanh thu, không phải khoản nợ mới cần thu từ người bệnh. Nếu chưa xác định được kết quả sau thời hạn đối soát đã thỏa thuận, chuyển bộ phận tài chính xử lý có lưu vết, không tự đóng hồ sơ hoàn.

## 9. Quyền truy cập, định danh và lưu vết

### 9.1. Quyền phải phù hợp hành động

| Vai trò trong mô phỏng | Phạm vi cần thiết | Không mặc nhiên có quyền |
|---|---|---|
| Người bệnh/người đại diện đã được xác minh | Xem và chấp nhận hành trình của mình, xem phần phí được phép | Xem danh sách người khác ở cùng chỗ hoặc toàn bộ lịch nhân sự |
| Nhân viên đặt lịch | Xem định danh tối thiểu, khả dụng nguồn lực và yêu cầu đủ để đặt; đề xuất đổi lịch | Sửa chỉ định, kết quả; tự gộp hồ sơ; sửa chính sách phân bổ bên trả |
| Điều phối được phân quyền | Xử lý thiếu chỗ, đổi/hủy phần lịch trong phạm vi duyệt | Tự nới quy tắc bắt buộc hoặc ghi đè hoạt động đã hoàn tất |
| Thu ngân/tài chính | Dòng phí, phần từng bên, chứng từ thu và yêu cầu hoàn theo quyền | Tự sửa giờ hoặc trạng thái thực hiện để hợp thức hóa số tiền |
| Quản trị cấu hình | Quản lý phiên bản quy tắc qua phê duyệt | Sửa lặng lẽ cấu hình đã dùng trong giao dịch cũ |
| Dịch vụ tích hợp | Gửi/nhận dữ liệu đúng mục đích và cơ sở được cấp | Có toàn bộ quyền nghiệp vụ chỉ vì là tài khoản hệ thống |

Tìm chỗ trống chỉ cần thông tin khả dụng, không phải danh sách định danh người đang giữ các chỗ khác. Quyền đối với nhóm không tự động cho phép xem mọi kết quả của người bệnh.

### 9.2. Hai nhánh dễ làm sai dữ liệu

**Nghi ngờ đặt trùng do hồ sơ trùng:** cùng tên ở hai hồ sơ chỉ tạo cảnh báo. Dừng thao tác gây trùng khi cần và chuyển người có quyền kiểm chứng định danh. Nếu sau đó được phê duyệt liên kết/gộp, phải lưu mã trước/sau và quyết định phê duyệt; kiểm tra lại các hẹn tương lai có thể trùng trên định danh đã hợp nhất. Không tự hủy hẹn hoặc xóa hồ sơ nguồn chỉ vì thuật toán so khớp tên.

**Đã có kết quả rồi mới đổi/hủy lịch:** kiểm tra trạng thái thực hiện và thẩm quyền. Không dùng thao tác “hủy lịch” để xóa kết quả hoặc đảo phí của dịch vụ đã thực hiện. Nếu có điều chỉnh kết quả theo quy trình riêng, giữ liên kết bản cũ/bản thay thế và quyền truy cập; lịch hẹn chỉ tham chiếu, không sao chép rồi chỉnh nội dung kết quả.

### 9.3. Dấu vết tối thiểu

Mỗi thay đổi cần truy được người hoặc hệ thống thực hiện, vai trò, thời điểm, nguồn thao tác, mã nhóm/lịch con, trạng thái trước/sau, mã yêu cầu chống lặp, phiên bản quy tắc, lý do và mã phê duyệt nếu có. Thu/hoàn còn phải truy được bên trả, số tiền, chứng từ gốc, mã giao dịch và kết quả đối soát.

Nhật ký truy cập có quyền xem riêng, không bày toàn bộ cho nhân viên đặt lịch. Không ghi nội dung hồ sơ hoặc thông tin tài chính thừa vào thông báo lỗi. Tài liệu [FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html) là nguồn tham khảo cho việc ghi sự kiện phục vụ giám sát an ninh và truy cập; bảng quyền và các trường vận hành chi tiết của bài vẫn là thiết kế của cơ sở giả lập, không phải một ma trận quyền FHIR mặc định.

## 10. Các tình huống cần đưa vào tiêu chí nghiệm thu

| Tình huống | Kết quả nghiệp vụ cần quan sát được |
|---|---|
| Chọn A1/B1 vì đều còn chỗ | Bị loại với lý do khoảng A → B chỉ 10 phút, dưới mức 15 phút |
| Chọn A1/B2 để tránh chờ quá ngắn | Vẫn bị loại vì khoảng 50 phút vượt mức 45 phút |
| Chọn A2/B2/C3 | Được coi khả thi vì khoảng B → C bằng đúng biên tối đa 60 phút, nếu các kiểm tra khác cùng đạt |
| Chọn A3/B3/C2 | Bị loại vì khoảng B → C bằng 0, dù hai khung không chồng nhau theo quy ước nửa mở |
| Một nguồn lực của B bận nhưng chỗ B còn ghi trống | Không cam kết; hiển thị lý do nguồn lực không khả dụng, không tiết lộ người đang dùng |
| Hai kênh cùng lấy B2 có một suất | Chỉ một kênh cam kết; kênh còn lại không để dư hẹn con hoặc giữ chỗ mồ côi |
| B2 bị lấy mất, thay riêng bằng B3 | Không được chấp nhận với A2; phải đánh giá lại cả tổ hợp |
| Giữ chỗ hết hạn trước xác nhận | Không dùng phiếu hết hạn để cam kết; kiểm tra lại chỗ và xin xác nhận khi phương án thay đổi |
| Hết thời gian chờ sau khi gửi cam kết | Tra kết quả theo mã cũ trước khi tạo lần đặt mới |
| Sự kiện xác nhận được gửi lại hai lần | Chỉ có một bộ hẹn và một bộ dòng phí cho cùng giao dịch |
| Bản hành trình cũ đến sau bản mới | Không ghi đè bản mới; bên nhận phản hồi phiên bản thực đã áp dụng |
| Hủy C trong nhánh mục 8 | A/B không bị xóa; C có lịch sử hủy; phí còn 500.000; cơ sở phải hoàn 180.000 cho người bệnh; bảo hiểm dự kiến còn 280.000 |
| Lệnh hoàn chưa phản hồi | Ghi số phải hoàn/chờ hoàn, không đánh dấu đã hoàn và không phát lệnh mới thiếu kiểm tra chống lặp |
| Nhân viên đặt lịch yêu cầu xem kết quả ngoài quyền | Bị từ chối và ghi dấu vết phù hợp, dù người đó được phép xem hành trình |
| Quy tắc cấu hình thay đổi giữa tìm kiếm và cam kết | Áp dụng chính sách phiên bản đã phê duyệt; nếu bắt buộc dùng bản mới thì tính lại và xin chấp nhận lại khi thay đổi hành trình |

Khi nghiệm thu, không chỉ nhìn màn hình “đặt thành công”. Cần đối chiếu ba hẹn với sức chứa thực ở nguồn có thẩm quyền, phiên bản mà từng bên đã áp dụng, cùng sổ thu/hoàn theo từng bên trả. Một hành trình hợp lệ về giờ nhưng thu tiền hai lần hoặc quầy tiếp nhận vẫn dùng bản cũ chưa phải kết quả vận hành đạt yêu cầu.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chọn A1 vì bắt đầu sớm nhất rồi ép ghép B | A1 không có cạnh A → B đạt 15–45 phút; từng chỗ trống không bảo đảm có tổ hợp | Sinh và lọc tổ hợp trước khi xếp hạng; Q17 phải trả PA-1, PA-3, PA-2 |
| Tính khoảng A2 → B2 bằng 09:10 - 08:30 = 40 phút | Đã tính từ đầu A, làm lẫn thời gian chiếm chỗ với chờ | Dùng 09:10 - 08:50 = 20 phút; đối chiếu tổng hành trình bằng chiếm chỗ + tổng chờ |
| Chấp nhận A3/B3/C2 vì B3 kết thúc đúng lúc C2 bắt đầu | Không chồng theo khung nửa mở nhưng khoảng chờ 0 vi phạm tối thiểu 20 | Kiểm tra cả không giao nhau và khoảng chờ; C3 cho khoảng 30 mới đạt cạnh này |
| B2 mất thì thay riêng bằng B3, giữ A2/C2 | A2 → B3 thành 50 phút; B3 → C2 thành 0 phút, cả hai cạnh đều sai | Tính lại toàn nhóm; Q18 dùng A3/B3/C3 nếu còn khả dụng và đã được chấp nhận |
| Cam kết bằng Q17 hoặc giải phóng mọi giữ theo mã chỗ | Không tái kiểm sức chứa hoặc không kiểm chủ, có thể chiếm/hủy suất của kênh khác | Kiểm tra phiên bản tại nguồn, chủ và hạn giữ; thất bại chỉ giải phóng phần thuộc lần thử của mình |
| Mất phản hồi thì tạo nhóm mới, hoặc đồng bộ lỗi thì đặt lại | Chưa rõ kết quả bị xem như thất bại, gây hẹn và phí lặp | Tra theo mã thao tác cũ; sau khi biết đã đặt chỉ phát lại sự kiện cùng định danh/phiên bản, không tạo hẹn mới |
| Hủy C là lập tức ghi đã hoàn, hoặc hoàn cả 320.000 cho bảo hiểm | Nhầm nghĩa vụ với tiền đã chuyển; bảo hiểm chưa trả gì | Tách phải hoàn/đã hoàn/còn chờ; cơ sở phải hoàn 180.000 cho người bệnh, bảo hiểm chỉ giảm dự kiến 320.000; đối soát trước khi ghi thành công |
| Nhân viên sửa lịch đồng thời gộp hồ sơ, xóa kết quả hoặc sửa phí gốc | Quyền đặt hẹn bị mở rộng, mất bằng chứng và sai trách nhiệm từng bên | Tách quyền, chuyển quy trình phê duyệt định danh/điều chỉnh tương ứng; giữ liên kết bản cũ và chứng từ điều chỉnh |

## Bài thực hành

Năm bài độc lập, không nối số tiền hoặc phương án giữa các bài. Tất cả là điều phối hành chính giả lập, không phải thứ tự hay thời gian y tế. Trừ thay đổi nêu rõ, dùng khoảng A → B 15–45 phút, B → C 20–60 phút, kể cả hai biên, cùng ngày D/múi giờ của bài và hạn kết thúc 11:00; người, quyền và nguồn lực đều hợp lệ.

### Bài 1. Tính và xếp hạng hai hành trình

Đầu vào độc lập: A có chỗ X là 08:00–08:20; B có Y là 08:35–08:55 và Z là 09:05–09:25; C có W là 09:25–09:40 và V là 10:25–10:40. Mỗi chỗ một suất, mọi chỗ trống; không có lựa chọn khác. Yêu cầu: lập bảng bốn tổ hợp X/Y/W, X/Y/V, X/Z/W, X/Z/V với hai khoảng chờ, kết luận và lý do; xếp hạng mọi tổ hợp hợp lệ theo quy tắc bài. Không suy ra tổ hợp hợp lệ chỉ vì mỗi cạnh riêng không chồng nhau.

### Bài 2. Chỗ hết hạn và kết quả không rõ

Đầu vào độc lập: `TRY-T2` giữ đủ một tổ hợp đã kiểm chứng hợp lệ, hết hạn tại 10:00:00 theo đồng hồ S; hợp đồng quy định phải còn hạn tại cam kết, tức `commitTime < expiresAt`. Nhánh a: chưa gửi cam kết cho đến đúng 10:00:00. Nhánh b độc lập: gửi trước hạn tại 09:59:55, sau đó mất phản hồi; chưa biết S cam kết lúc nào và kết quả gì. Yêu cầu: cho trạng thái được phép thông báo ở mỗi nhánh, ít nhất ba bước phục hồi của nhánh b và điều kiện mới được thử giao dịch mới. Không tự mặc định gửi trước hạn là đã cam kết.

### Bài 3. Mất nguồn lực thay vì mất ô chỗ

Đầu vào độc lập: dùng đúng Q17 ở mục 4.1 và ba PA; trước lúc giữ, nhóm trực N-B bận toàn khung 09:10–09:30 nhưng khả dụng ở 09:40–10:00. B2 vẫn hiển thị “trống”; mọi nguồn lực khác và B3 vẫn trống. `P-008` chưa có hẹn, chưa thu tiền, đã chọn PA-1. Yêu cầu: liệt kê phương án còn hợp lệ, nêu lý do không sửa riêng B và viết bốn bước xử lý cả khi người đặt chấp nhận lẫn từ chối hành trình mới. Không tự thay người/nhóm trực chưa được cơ sở cho phép.

### Bài 4. Hoàn thất bại sau hủy một phần

Đầu vào độc lập: đúng `PRICE-v2`, người bệnh đã trả 400.000 và bảo hiểm chưa trả; A/B hoàn tất, C chưa bắt đầu, hủy C đã được duyệt và xác nhận ở nguồn, không có phí hủy. Lệnh hoàn 180.000 bị từ chối chắc chắn và chưa chuyển tiền. Yêu cầu: lập bảng phí còn tính, phần từng bên còn chịu/dự kiến, tiền thực nhận, phải hoàn/đã hoàn/còn chờ và tiền ròng ở hai thời điểm: ngay sau từ chối và sau lần hoàn được đối soát thành công. Nêu cách cho phép thử hoàn lại mà không hoàn trùng, và những bản ghi không được xóa.

### Bài 5. Thiết kế gói nghiệm thu đồng bộ sai phiên bản

Đầu vào độc lập: S đã có `G-T5/version=2`, A/B hoàn tất, C chưa bắt đầu và đã được xác nhận hủy có phê duyệt, không phí hủy. Người bệnh đã trả 400.000, bảo hiểm chưa trả; sau điều chỉnh còn phí 500.000, người bệnh chịu 220.000 và bảo hiểm dự kiến 280.000. Số phải hoàn là 180.000, chưa gửi hoàn; version 1 là lúc cả ba hẹn còn hiệu lực với bảo hiểm dự kiến 600.000. Tiếp nhận đã áp dụng v2; tài chính đang ở v1 rồi nhận v2 hai lần, tiếp đó nhận v1 muộn. Hợp đồng bên nhận dùng phiên bản tăng đơn điệu, phát hiện thiếu phiên bản thì lấy bản chụp có thẩm quyền; sự kiện có định danh ổn định. Một nhân viên đặt lịch đồng thời yêu cầu xem nội dung kết quả ngoài quyền. Yêu cầu: viết ít nhất năm tiêu chí Given–When–Then bao phủ bản lặp, bản cũ, xác nhận hội tụ, quyền và hoàn tiền; chỉ ra các mã bằng chứng tối thiểu, cách xử lý nếu tài chính không phản hồi, và điều kiện được đóng xử lý. Không coi sự kiện hủy là bằng chứng đã hoàn tiền.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Bảng kết quả:

| Tổ hợp | A → B | B → C | Kết luận |
|---|---:|---:|---|
| X/Y/W | 15 phút | 30 phút | Đạt, kể cả biên dưới A → B; hành trình 08:00–09:40, 100 phút |
| X/Y/V | 15 phút | 90 phút | Loại: B → C vượt 60 phút |
| X/Z/W | 45 phút | 0 phút | Loại: B → C dưới 20 phút dù A → B đạt biên trên |
| X/Z/V | 45 phút | 60 phút | Đạt cả hai biên trên; hành trình 08:00–10:40, 160 phút |

X/Y/W đứng trước X/Z/V vì kết thúc sớm hơn. Chiếm chỗ đều là 20 + 20 + 15 = 55 phút; tổng chờ lần lượt 45 và 105 phút, khớp hành trình 100 và 160 phút. Không dùng quy tắc “chờ ít” trước tiêu chí kết thúc đã được quy định.

**Bài 2.** Nhánh a đã hết hạn vì thời điểm bằng hạn không thỏa `<`; không được cam kết dựa trên giữ cũ hay báo `BOOKED`. Xác minh phần giữ còn lại đúng chủ, tìm và giữ lại; xin chấp nhận nếu phương án đổi. Nhánh b báo đang xác minh kết quả, không kết luận thành công/thất bại: (1) tra S bằng mã cam kết của `TRY-T2`; (2) nếu đã thành công thì đọc lại bộ hẹn và đồng bộ đúng phiên bản, không đặt mới; (3) nếu nguồn xác nhận đã thất bại toàn bộ thì dọn giữ đúng chủ, tái kiểm và lập thử mới theo hợp đồng; (4) nếu chưa rõ thì giữ trong đối soát có người phụ trách. Chỉ tạo giao dịch mới khi kết quả cũ đã được xác định và không thể tạo cam kết muộn ngoài kiểm soát; thao tác gửi lại cùng yêu cầu phải theo cơ chế chống lặp. Thời điểm gửi không chứng minh thời điểm cam kết ở S.

**Bài 3.** PA-1 và PA-2 cùng dùng N-B tại B2 nên bị loại dù ô B2 hiện trống; còn PA-3 nếu toàn bộ kiểm tra tại nguồn đạt. A2/B3/C2 có hai lỗi: khoảng 50 phút ở A → B và 0 phút ở B → C; A2/B3/C3 vẫn sai cạnh A → B. Bốn bước: (1) xác định thất bại nguồn lực, không cam kết/thu và giải phóng phần giữ thuộc lần thử; (2) tải khả dụng hiện hành, tính lại toàn tổ hợp và trình PA-3 với giờ/phí; (3) nếu đồng ý thì tạo lần thử mới, giữ đủ và cam kết sau tái kiểm; nếu từ chối thì dừng, không tự đặt; (4) thành công mới đồng bộ/thu theo hợp đồng, còn thất bại hoặc chưa rõ thì phục hồi như mục 6.2. Nguồn lực bắt buộc là một phần sức chứa cần kiểm tra, không được thay lặng lẽ.

**Bài 4.** Đơn vị đồng:

| Chỉ tiêu | Sau từ chối chắc chắn | Sau hoàn thành công được đối soát |
|---|---:|---:|
| Phí còn tính A+B | 500.000 | 500.000 |
| Người bệnh còn chịu | 220.000 | 220.000 |
| Bảo hiểm dự kiến còn chịu | 280.000 | 280.000 |
| Thu gốc người bệnh / bảo hiểm | 400.000 / 0 | 400.000 / 0 |
| Tổng nghĩa vụ phải hoàn | 180.000 | 180.000 |
| Đã hoàn / còn chờ | 0 / 180.000 | 180.000 / 0 |
| Tiền thực nhận ròng | 400.000 | 220.000 |

Ngay sau từ chối, 400.000 tiền đang giữ gồm 220.000 thuộc phần phải chịu và 180.000 còn phải trả lại; không phải phí còn tính 400.000. Bảo hiểm chỉ giảm dự kiến 320.000, không có khoản nhận để hoàn. Người có quyền xử lý nguyên nhân từ chối, xác minh lệnh cũ đã dừng và liên kết lần thử mới với cùng nghĩa vụ hoàn/chứng từ gốc, chặn tổng hoàn vượt 180.000. Giữ lịch sử A/B, hẹn và dòng phí C bị hủy, bản điều chỉnh, phê duyệt, lệnh thất bại và lệnh thành công để chứng minh không hoàn trùng.

**Bài 5.** Một gói chấp nhận có thể gồm:

1. Given tài chính ở v1, When nhận v2, Then áp dụng C hủy và nghĩa vụ hoàn 180.000 đúng một lần, phản hồi `G-T5/version=2`.
2. Given đã áp dụng v2, When nhận lại cùng sự kiện v2, Then không tạo thêm dòng điều chỉnh/nghĩa vụ hoàn, trả kết quả đã áp dụng. Chống lặp ở sự kiện và nghĩa vụ tiền vì gửi lại không phải yêu cầu tài chính mới.
3. Given tài chính ở v2, When v1 đến muộn, Then không khôi phục C hoặc nâng phần dự kiến trở lại 600.000; giữ trạng thái v2 và dấu vết bản cũ bị bỏ qua.
4. Given tiếp nhận đã phản hồi v2 còn tài chính chưa phản hồi, When kiểm tra hội tụ, Then vẫn `PENDING` hoặc `ATTENTION` theo hạn hợp đồng, đối soát bản thực áp dụng, gửi lại cùng sự kiện khi thích hợp, giao người phụ trách; không sửa lịch tại S hoặc đặt lại.
5. Given nhân viên đặt lịch không có quyền xem kết quả, When yêu cầu đọc nội dung, Then từ chối, chỉ cho xem hành trình được phép và ghi sự kiện truy cập phù hợp; quyền nhóm không thay quyền đối với kết quả.
6. Given chỉ có sự kiện hủy, When tài chính cập nhật v2, Then vẫn đã hoàn 0/còn chờ 180.000; chỉ sau giao dịch hoàn và đối soát thành công mới ghi đã hoàn 180.000 và tiền ròng 220.000.

Bằng chứng tối thiểu: mã sự kiện, `G-T5` và phiên bản đã áp dụng của từng bên, mã lịch con/yêu cầu, mã chỗ và nguồn lực liên quan, mã quy tắc/báo giá, tham chiếu chứng từ thu–điều chỉnh–nghĩa vụ/lệnh hoàn, mã phản hồi, thời điểm và người/nguồn thao tác. Đóng việc đồng bộ khi hai bên xác nhận đúng v2, không dữ liệu/tiền lặp; chỉ đóng toàn bộ xử lý khi nghĩa vụ hoàn cũng đã đối soát xong, quyền được thực thi và không còn lỗi cần người xử lý. Có thể đóng riêng tác vụ đồng bộ trong khi giữ tác vụ hoàn mở nếu phân công rõ, nhưng không báo toàn ca hoàn tất.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một nhóm ba lịch hẹn không quyết định luôn số lượt phục vụ hoặc số kết quả?
2. Khoảng chờ bằng đúng mức tối đa có hợp lệ không? Hai khung sát nhau có bảo đảm hợp lệ không?
3. Vì sao không dùng PA-3 làm “phương án dự phòng đã đặt sẵn” khi người đặt chỉ chấp nhận PA-1?
4. `BOOKED` tại S nhưng tiếp nhận chưa phản hồi có phải là mất chỗ không? Cần nói gì với người dùng?
5. Mã theo dõi yêu cầu có tự bảo đảm chống lặp không? Một mã có dùng để gửi cả PA-1 lẫn PA-3 được không?
6. Khi hủy C, vì sao 600.000 dự kiến của bảo hiểm không trở thành khoản phải hoàn hoặc tự chuyển thành nợ người bệnh?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Hẹn là kế hoạch đặt, lượt phản ánh hoạt động tổ chức tiếp nhận/thực hiện và kết quả gắn với yêu cầu/ngữ cảnh thực hiện. Cơ sở quyết định sự kiện tạo lượt và cách gom; nhóm hẹn không chứng minh người đó đã đến hoặc dịch vụ đã có kết quả.
2. Có nếu quy tắc ghi bao gồm biên và mọi điều kiện khác đạt, như B2 → C3 bằng 60 phút. Hai khung sát nhau có thể không giao nhau nhưng khoảng chờ 0 vẫn sai khi yêu cầu tối thiểu dương; phải kiểm tra cả hai loại ràng buộc.
3. Chấp nhận một hành trình không bao gồm tự ý cam kết hành trình khác. Giữ hai tổ hợp còn chiếm suất trái chính sách nếu không được phép; PA-3 phải được tái kiểm, hiển thị giờ/phí và chấp nhận lại theo quy tắc trước khi đặt.
4. Không: nếu S sở hữu toàn bộ chỗ và đã xác nhận đủ, chỗ đã cam kết; thiếu phản hồi là vấn đề hội tụ. Hiển thị “Chỗ đã xác nhận; dữ liệu quầy đang đồng bộ”, theo dõi bản quầy đã áp dụng và xử lý lỗi, không tạo một nhóm mới để chữa đồng bộ.
5. Không: mã chỉ hữu ích nếu nguồn thực thi hợp đồng chống lặp gắn thao tác, nội dung và kết quả được lưu. Hai phương án khác nội dung phải có lần thử/mã thao tác phù hợp riêng; dùng lại mã cũ để ghi đè là lỗi. Mã tương quan trong nhật ký cũng không tự là khóa chống lặp nghiệp vụ.
6. 600.000 là phần dự kiến trước điều chỉnh, không phải tiền nhận hoặc quyền lợi đã được chấp thuận. Hủy C giảm dự kiến 320.000, còn 280.000 cho A/B; bảo hiểm chưa trả nên không có tiền để hoàn. Thay đổi phân bổ cần chính sách/thẩm quyền và chấp nhận thích hợp, không được đẩy tự động phần của bên này sang người bệnh.

</details>

## Checklist trước khi xuất bản

- [ ] Tách được hồ sơ, yêu cầu, nhóm, lịch con, lượt, kết quả và giao dịch; không suy “một hẹn = một lượt”.
- [ ] Ghi phiên bản `OPS-SEQ-v4`, hai khoảng 15–45/20–60 phút gồm biên, ngày/múi giờ, quy ước `[start,end)` và hạn kết thúc 11:00.
- [ ] Tính đúng toàn bộ 18 khoảng ở hai ma trận, chỉ có ba tổ hợp Q17 và xếp hạng PA-1 → PA-3 → PA-2.
- [ ] Đối chiếu từng hành trình bằng thời gian chiếm chỗ 55 phút cộng tổng chờ; không lẫn mốc bắt đầu với kết thúc khi tính khoảng.
- [ ] Kiểm tra cả lịch người và từng quầy/nhóm trực, đặt đã cam kết và giữ còn hiệu lực; không chỉ đọc cờ ô trống.
- [ ] Tái kiểm chủ, hạn giữ và sức chứa tại nguồn trước cam kết; khi B2 mất chỉ dọn giữ của lần thử và không hủy hẹn kênh khác.
- [ ] Có bằng chứng chấp nhận PA-3 sau khi hiện lại 09:00–10:45 và phí; từ chối thì không tự đặt hoặc thu.
- [ ] Tách thất bại chắc chắn khỏi chưa rõ kết quả, có truy vấn mã cũ và người phụ trách đối soát; không thử lại gây đặt/thu lặp.
- [ ] Sự kiện lặp/bản cũ không làm phát sinh phí hay hẹn mới; tiếp nhận và tài chính phản hồi đúng phiên bản áp dụng trước khi đánh dấu hội tụ.
- [ ] Hủy C có duyệt và nguồn xác nhận, giữ lịch sử A/B và chứng từ; còn phí 500.000, người bệnh 220.000, bảo hiểm dự kiến 280.000.
- [ ] Đối soát hoàn 180.000: tách phải hoàn/đã hoàn/còn chờ, không hoàn cho bên chưa trả, không ghi tiền ròng 220.000 trước khi hoàn thực sự thành công.
- [ ] Quyền gộp hồ sơ, sửa kết quả và điều chỉnh tài chính được kiểm tra riêng; lưu vết, giới hạn dữ liệu chia sẻ và giữ toàn bộ tình huống ở phạm vi hành chính giả lập.

## Tài liệu tham khảo

Các trang chính thức sau đã được mở để đối chiếu mô hình. Bài cố định tham chiếu ở **FHIR R4, phiên bản 4.0.1**; không trộn trường hoặc mã của phiên bản khác vào thiết kế mà không có ánh xạ.

- [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html): phân biệt lịch hẹn, phản hồi và việc kiểm tra khả dụng trước khi đặt; không thay thế bộ quy tắc thứ tự của cơ sở.
- [HL7 FHIR R4 — Schedule](https://hl7.org/fhir/R4/schedule.html): lịch của nguồn lực và việc có thể cần kiểm tra nhiều lịch liên quan.
- [HL7 FHIR R4 — Slot](https://hl7.org/fhir/R4/slot.html): chỗ thời gian, trạng thái và khả năng phân bổ; không mặc định mọi chỗ chỉ có một suất.
- [HL7 FHIR R4 — Encounter](https://hl7.org/fhir/R4/encounter.html): đối chiếu phạm vi lượt và vòng đời, tránh đồng nhất lượt với một hẹn.
- [HL7 FHIR R4 — RESTful API](https://hl7.org/fhir/R4/http.html): tham khảo kiểm soát phiên bản, giao dịch và tạo có điều kiện khi hệ thống có hỗ trợ.
- [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo lưu dấu sự kiện an ninh/truy cập và giới hạn người xem nhật ký.

Không nguồn nào ở trên ban hành các khoảng chờ, mức phí, tỷ lệ phân bổ hoặc chính sách hoàn của tình huống. Đây là dữ liệu giả lập nhằm kiểm chứng quy trình nghiệp vụ đặt nhiều dịch vụ, không phải hướng dẫn chẩn đoán hoặc điều trị.
