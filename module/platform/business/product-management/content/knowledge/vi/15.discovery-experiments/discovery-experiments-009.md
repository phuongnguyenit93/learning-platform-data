# Thiết kế mẫu, thời gian và cách ghi nhận kết quả thử nghiệm

> **Trọng tâm bài học:** Thiết kế đúng người tham gia, đủ cơ hội quan sát và cách ghi nhận có thể kiểm tra lại để thử nghiệm hỗ trợ một quyết định sản phẩm cụ thể. **Nguyên tắc cốt lõi:** Chốt đơn vị đếm, mẫu số, cửa sổ thời gian và quy tắc xử lý ngoại lệ trước khi xem kết quả; không sửa lịch sử để tạo một tín hiệu thuận lợi.

## Mục tiêu học tập

- Phân biệt quần thể mục tiêu, người được mời, người bắt đầu và dữ liệu có thể phân tích để tránh dùng sai mẫu số.
- Thiết kế tiêu chí tuyển cùng lý do chọn quy mô phù hợp với giả định và mức rủi ro của quyết định.
- Xác định cửa sổ quan sát theo nhịp hành vi, thời điểm đóng tuyển và điều kiện dừng đã định trước.
- Lập nhật ký tách hành vi, trợ giúp, phiên bản, dữ liệu thiếu và nhận định của người nghiên cứu.
- Tổng hợp số đếm thành bản ghi quyết định có giới hạn kết luận và bước tiếp theo kiểm chứng được.

Trong khám phá sản phẩm, một thử nghiệm hữu ích không chỉ có ý tưởng hay và vài phản hồi tích cực. Người làm sản phẩm phải biết **đã quan sát ai, trong bao lâu, bằng cách nào và dữ liệu đó cho phép quyết định điều gì**. Nếu tuyển sai người, kết thúc vào lúc thuận lợi hoặc chỉ ghi những câu nói đáng nhớ, nhóm có thể thấy tín hiệu rất thuyết phục nhưng vẫn chọn sai hướng phát triển.

Bài học này hướng dẫn thiết kế mẫu tham gia, khung thời gian và hệ thống ghi nhận cho thử nghiệm khám phá. Những lựa chọn này phục vụ một mục tiêu chung của quản lý sản phẩm: giảm bất định trước khi ưu tiên tính năng, đưa việc vào lộ trình hoặc chuẩn bị ra mắt. Chúng không nhằm biến mọi hoạt động khám phá thành một nghiên cứu quy mô lớn.

## 1. Bắt đầu từ quyết định cần đưa ra

Trước khi hỏi “cần bao nhiêu người?”, hãy viết một câu gồm ba phần:

> Sau thử nghiệm, nhóm cần quyết định **[làm gì]**, dựa trên bằng chứng về **[giả định]**, trong phạm vi **[đối tượng và bối cảnh]**.

Ví dụ:

> Nhóm cần quyết định có đầu tư xây dựng luồng lập danh sách nhập hàng hay chưa, dựa trên khả năng chủ cửa hàng tự hoàn thành tác vụ trên prototype mà không cần người hướng dẫn giải thích.

Câu này chưa kiểm tra được nhu cầu sử dụng dài hạn, khả năng trả tiền hoặc hiệu quả kinh doanh. Mỗi câu hỏi đó cần loại bằng chứng khác. Không dùng thành công của một tác vụ được giao để kết luận người dùng sẽ chủ động quay lại hằng tuần.

### 1.1. Liên kết giả định, phép quan sát và quyết định

| Giả định cần kiểm tra | Quan sát phù hợp | Hạn chế cần ghi rõ |
|---|---|---|
| Người dùng hiểu một bước thao tác | Quan sát họ thực hiện tác vụ và giải thích lựa chọn | Tác vụ được giao khác hành vi chủ động ngoài đời |
| Một vấn đề xuất hiện thường xuyên | Nhật ký theo sự kiện, dữ liệu hành vi hoặc đối chiếu các lần xảy ra gần đây | Phỏng vấn nhớ lại có thể bỏ sót hoặc phóng đại |
| Người dùng sẵn sàng bỏ công để giải quyết | Hành động đăng ký, cung cấp dữ liệu cần thiết hoặc hoàn thành bước chuẩn bị thật | Cam kết ban đầu chưa chứng minh duy trì sử dụng |
| Một giải pháp được dùng trong công việc thật | Thử nghiệm có người hỗ trợ, pilot hoặc sử dụng giới hạn trong bối cảnh thực | Hỗ trợ đặc biệt có thể làm kết quả tốt hơn vận hành thông thường |
| Một thay đổi làm tăng hành vi mục tiêu | Thiết kế so sánh phù hợp, chẳng hạn phân nhóm ngẫu nhiên khi khả thi | So sánh trước và sau đơn thuần chưa loại được tác động bên ngoài |

Khi chưa có thiết kế kiểm tra quan hệ nhân quả, hãy dùng cách diễn đạt như “đã quan sát”, “gợi ý” hoặc “có liên hệ”. Tránh đổi một tín hiệu khám phá thành tuyên bố rằng tính năng đã tạo ra tác động.

### 1.2. Đặt tiêu chí trước khi xem kết quả

Một kế hoạch tối thiểu cần có:

- Giả định quan trọng nhất và điều có thể khiến nhóm thay đổi niềm tin.
- Đối tượng, đơn vị quan sát và cách tuyển.
- Hành vi chính cần ghi nhận cùng định nghĩa thành công.
- Thời gian quan sát tối thiểu và thời hạn tối đa.
- Điều kiện dừng sớm để bảo vệ người tham gia hoặc tính hợp lệ của dữ liệu.
- Quy tắc chọn bước tiếp theo khi tín hiệu thuận lợi, bất lợi hoặc chưa rõ.

Đặt tiêu chí trước không có nghĩa phải giữ nguyên một thiết kế hỏng. Nếu cần thay đổi, ghi phiên bản và lý do; không âm thầm sửa tiêu chí để kết quả vừa đủ đạt.

## 2. Thiết kế mẫu: đúng người trước, đủ người sau

### 2.1. Phân biệt các lớp đối tượng

Một thử nghiệm thường đi qua nhiều lớp, không phải một con số “số người dùng” duy nhất:

1. **Quần thể mục tiêu:** nhóm người mà quyết định sản phẩm dự kiến phục vụ.
2. **Khung tiếp cận:** những người nhóm có khả năng liên hệ hoặc đưa vào thử nghiệm.
3. **Người đủ điều kiện:** những người đáp ứng tiêu chí sàng lọc.
4. **Người đồng ý hoặc được phân bổ:** những người bước vào kế hoạch tham gia.
5. **Người thực sự được quan sát:** những người bắt đầu hoạt động thử nghiệm.
6. **Dữ liệu có thể phân tích:** các quan sát đáp ứng quy tắc chất lượng đã đặt ra.

Chênh lệch giữa các lớp là thông tin, không phải phần thừa cần giấu. Nếu chỉ những khách hàng rất tích cực mới nhận lời, kết quả có thể phản ánh nhóm đó nhiều hơn thị trường dự kiến.

Ví dụ, tuyển từ cộng đồng người yêu công nghệ không phải cách tốt để kiểm tra một công cụ dành cho chủ cửa hàng ít dùng phần mềm, trừ khi chính nhóm yêu công nghệ là phân khúc dự kiến ra mắt đầu tiên.

### 2.2. Viết tiêu chí tuyển bằng hành vi và bối cảnh

Tiêu chí tốt giúp người tuyển xác định được ai phù hợp mà không cần đoán ý tác giả.

| Tiêu chí mơ hồ | Tiêu chí có thể kiểm tra |
|---|---|
| Người dùng bận rộn | Người trực tiếp xử lý ít nhất một tác vụ mục tiêu trong tuần làm việc gần nhất |
| Cửa hàng nhỏ | Một cửa hàng độc lập, người tham gia tự quyết định danh sách nhập hàng |
| Người dùng mới | Chưa từng xem hoặc sử dụng phiên bản giải pháp đang thử |
| Có nhu cầu cao | Đã gặp tình huống mục tiêu trong khoảng thời gian xác định và mô tả được lần gần nhất |

Chọn khoảng thời gian theo nhịp thực tế của vấn đề. Một tình huống xảy ra hằng tháng không nên bị sàng lọc bằng câu hỏi “đã gặp trong ba ngày gần đây chưa?”.

Cần ghi cả tiêu chí loại trừ, chẳng hạn thành viên nội bộ đã biết thiết kế, người không có vai trò trong tác vụ, hoặc người đã tham gia phiên thử tương tự. Không loại một người chỉ vì họ đưa ra ý kiến bất lợi.

### 2.3. Chọn các chiều khác biệt thực sự ảnh hưởng đến giả định

Không cần chia mẫu theo mọi đặc điểm nhân khẩu học. Hãy ưu tiên những khác biệt có khả năng làm thay đổi hành vi cần quan sát:

- Mới dùng sản phẩm hay đã quen với quy trình cũ.
- Tự thực hiện hay phải được người khác duyệt.
- Dùng điện thoại hay máy tính tại thời điểm làm việc.
- Làm thường xuyên hay chỉ thỉnh thoảng.
- Đang dùng bảng tính, công cụ cạnh tranh hay quy trình thủ công.
- Có những nhu cầu hỗ trợ tiếp cận liên quan đến giao diện hoặc thao tác đang thử.

Với một mẫu nhỏ, chia quá nhiều nhóm sẽ tạo ra nhiều ô chỉ có một người. Khi đó, hãy giảm số chiều hoặc chọn một phân khúc ưu tiên rõ ràng, thay vì tạo bảng phân khúc trông đầy đủ nhưng không có sức giải thích.

### 2.4. Phân biệt chọn mẫu có chủ đích và chọn mẫu xác suất

**Chọn mẫu có chủ đích** hữu ích khi muốn tìm hiểu cơ chế, quan sát khó khăn hoặc kiểm tra một giả định trong bối cảnh cụ thể. Nhóm chủ động tìm những người có kinh nghiệm phù hợp hoặc những trường hợp đối lập cần xem xét.

**Chọn mẫu xác suất** cho mỗi đơn vị trong khung mẫu một xác suất được chọn đã biết. Khi thiết kế và phân tích phù hợp, cách này hỗ trợ suy rộng có cơ sở hơn về quần thể trong phạm vi khung mẫu. Nó vẫn có thể gặp sai lệch do không phản hồi hoặc do khung mẫu bỏ sót người cần nghiên cứu.

Hai sự ngẫu nhiên khác nhau cần được tách biệt:

- **Chọn ngẫu nhiên người tham gia** liên quan đến việc mẫu có thể đại diện cho ai.
- **Phân bổ ngẫu nhiên vào các điều kiện** liên quan đến khả năng so sánh tác động giữa các điều kiện.

Một thử nghiệm có phân nhóm ngẫu nhiên trên những người tự nguyện đăng ký không tự động đại diện cho toàn bộ thị trường.

### 2.5. Xác định đúng đơn vị quan sát

Đơn vị quan sát có thể là cá nhân, cửa hàng, tài khoản, nhóm làm việc, tác vụ hoặc một cơ hội sử dụng. Chọn đơn vị phù hợp với câu hỏi, rồi giữ cách đếm nhất quán.

Ví dụ:

- Mười hai người, mỗi người làm ba tác vụ, tạo ra 36 lượt tác vụ nhưng vẫn chỉ có 12 người tham gia.
- Ba nhân viên trong cùng cửa hàng có thể chịu ảnh hưởng của cùng một quy trình; không nên mặc nhiên coi họ là ba cửa hàng độc lập.
- Một người bấm cùng nút năm lần có thể đang gặp lỗi; đó không phải năm người thể hiện nhu cầu.

Nếu phân bổ biến thể theo cửa hàng nhưng báo kết quả theo số lần bấm, phải nhận diện sự phụ thuộc giữa các quan sát. Với thử nghiệm khám phá nhỏ, cách an toàn hơn thường là báo riêng kết quả theo đơn vị chính và mô tả thêm các lượt thao tác, thay vì làm số mẫu có vẻ lớn hơn thực tế.

## 3. Quy mô mẫu: thiết kế theo mức bất định và rủi ro quyết định

Không có một con số cố định phù hợp cho mọi thử nghiệm khám phá. Quy mô mẫu phụ thuộc vào loại câu hỏi, độ đa dạng của đối tượng, tần suất cơ hội quan sát và hậu quả nếu quyết định sai.

### 3.1. Khi mục tiêu là tìm hiểu cách và vì sao

Với phỏng vấn, quan sát tác vụ hoặc thử prototype, có thể làm theo các đợt nhỏ để học nhanh:

1. Xác định các nhóm quan trọng phải có mặt.
2. Tuyển một đợt đầu đủ để quan sát từng nhóm trong bối cảnh phù hợp.
3. Ghi những mẫu hành vi lặp lại và trường hợp trái ngược.
4. Xem còn khoảng trống nào có thể làm thay đổi quyết định.
5. Tuyển thêm có chủ đích cho khoảng trống đó hoặc dừng khi câu hỏi hẹp đã có đủ bằng chứng để chọn bước tiếp theo.

“Đã nghe lặp lại” chỉ có ý nghĩa khi nói rõ lặp lại điều gì, trong nhóm nào và còn trường hợp nào chưa được kiểm tra. Không dùng lý do “bão hòa” để dừng chỉ vì nhóm muốn kết thúc sớm.

Một phát hiện mới ở nhóm ít được tiếp cận có thể quan trọng hơn nhiều phản hồi giống nhau từ nhóm quen thuộc. Ngược lại, kéo dài việc tuyển cùng một kiểu người chưa chắc làm giảm bất định còn lại.

### 3.2. Khi mục tiêu là ước lượng một tỷ lệ

Trước hết phải định nghĩa tỷ lệ:

```text
Tỷ lệ hoàn thành độc lập
= Số người hoàn thành tác vụ mà không nhận trợ giúp
  / Số người đủ điều kiện đã bắt đầu tác vụ
```

Định nghĩa này khác tỷ lệ trên số người được mời và khác tỷ lệ trên số người đã hoàn thành. Chọn mẫu số sai có thể làm một luồng khó dùng trông rất thành công.

Khi cần ước lượng chặt hơn, quy mô mẫu phải gắn với độ chính xác mong muốn, cách chọn mẫu và phương pháp phân tích. Với tỷ lệ từ mẫu nhỏ, nên báo cả số đếm, chẳng hạn `8/12`, thay vì chỉ đưa `66,7%` tạo cảm giác chính xác quá mức.

Nếu báo khoảng bất định thống kê, cần chọn phương pháp thích hợp và nêu các giả định. Một khoảng tính toán từ mẫu thuận tiện không tự khắc phục được việc mẫu không đại diện.

### 3.3. Khi mục tiêu là so sánh hai phương án

Đối với phép so sánh định lượng, cần dự kiến:

- Chỉ số chính và mức hiện tại nếu có dữ liệu đáng tin.
- Chênh lệch nhỏ nhất đủ quan trọng để thay đổi quyết định sản phẩm.
- Mức bất định và rủi ro kết luận sai nhóm chấp nhận.
- Đơn vị phân bổ, cách phân tích và khả năng các đơn vị ảnh hưởng lẫn nhau.
- Lưu lượng đủ điều kiện, tỷ lệ rơi rụng và thời gian để kết quả xuất hiện.

Không chọn mức chênh lệch rất lớn chỉ để phép thử có vẻ đủ mẫu nhanh hơn. Nếu lưu lượng không đủ cho câu hỏi định lượng, có thể thu hẹp quyết định, dùng bằng chứng hành vi theo hướng khám phá hoặc kết hợp các phương pháp. Không đổi nhãn một so sánh thiếu dữ liệu thành “đã chứng minh hai phương án như nhau”.

### 3.4. Dự phòng rơi rụng nhưng không xóa mất nó

Có thể dự kiến số người cần tuyển bằng phép tính vận hành:

```text
Số người cần mời dự kiến
≈ Số phiên cần quan sát / Tỷ lệ từ được mời đến tham gia dự kiến
```

Ví dụ giả định: muốn có 12 phiên, dự kiến một nửa số người được mời sẽ đủ điều kiện và tham gia, nhóm cần chuẩn bị khoảng 24 lời mời. Đây chỉ là dự trù tuyển mẫu, không phải tính toán độ mạnh thống kê.

Ghi tỷ lệ rơi rụng theo từng chặng khi có thể. Người bỏ dở vì không hiểu sản phẩm khác với người không đến vì trùng lịch, và khác với một phiên mất bản ghi do công cụ gặp lỗi. Các nguyên nhân này dẫn đến hành động sửa khác nhau.

## 4. Thiết kế thời gian: đủ cơ hội quan sát, có hạn chót quyết định

### 4.1. Tách bốn loại thời gian

| Loại thời gian | Câu hỏi cần trả lời |
|---|---|
| Thời gian chuẩn bị và tuyển | Bao lâu để công cụ hoạt động và có đúng đối tượng? |
| Thời lượng một phiên | Người tham gia có đủ thời gian làm tác vụ mà không bị kiệt sức? |
| Cửa sổ quan sát của mỗi người | Cần theo dõi bao lâu để hành vi hoặc kết quả có thể xuất hiện? |
| Thời gian toàn bộ thử nghiệm | Khi nào đóng nhận người mới, hoàn tất dữ liệu và đưa ra quyết định? |

Nhầm lẫn bốn loại này dễ tạo ra kết luận vội. Một thử nghiệm kéo dài hai tuần không có nghĩa mọi người đều đã được theo dõi hai tuần nếu họ tham gia vào những ngày khác nhau.

### 4.2. Chọn cửa sổ theo nhịp hành vi

- Kiểm tra khả năng tìm nút và hoàn thành một tác vụ ngắn có thể quan sát trong một phiên.
- Kiểm tra việc dùng công cụ vào lần nhập hàng tiếp theo cần chờ cơ hội nhập hàng thật.
- Kiểm tra người dùng quay lại sau lần đầu cần định nghĩa lần đầu và thời điểm đủ điều kiện quay lại.
- Kiểm tra quy trình phải chờ cấp quản lý phê duyệt cần tính cả độ trễ phê duyệt.

Nếu người tham gia chưa có cơ hội thực hiện hành vi, “chưa quan sát thấy” không đồng nghĩa “không có nhu cầu”. Ngược lại, đừng liên tục kéo dài thời gian cho đến khi cuối cùng cũng xuất hiện một lần sử dụng thuận lợi.

### 4.3. Dùng cửa sổ theo người tham gia khi phù hợp

Giả sử kế hoạch yêu cầu quan sát 14 ngày sau lần kích hoạt đầu tiên:

```text
Người A kích hoạt ngày 1  → hết cửa sổ vào ngày 15.
Người B kích hoạt ngày 8  → hết cửa sổ vào ngày 22.
Ngày 15: dữ liệu của A đã đủ cửa sổ, dữ liệu của B chưa đủ.
```

Có thể đóng tuyển vào ngày 8 rồi chờ người cuối hoàn tất. Nếu buộc phải báo cáo trước, tách rõ nhóm đủ cửa sổ và nhóm chưa đủ cửa sổ; không gộp người mới vào mẫu số của chỉ số giữ chân 14 ngày rồi kết luận tỷ lệ thấp.

### 4.4. Cân nhắc chu kỳ và tác động bên ngoài

Các yếu tố như ngày trong tuần, đợt khuyến mại, cuối tháng, lịch trả lương, thay đổi nhân sự hoặc sự cố vận hành có thể ảnh hưởng quan sát. Chọn thời gian dựa trên cơ chế hành vi cần kiểm tra, không theo một quy tắc máy móc rằng mọi thử nghiệm đều phải chạy đúng một tuần hoặc một tháng.

Ghi lại những sự kiện bất thường. Nếu không thể tách ảnh hưởng của chúng, hãy giới hạn kết luận. Với so sánh hai phương án, việc quan sát trong cùng bối cảnh thời gian thường hữu ích hơn so sánh hai giai đoạn khác nhau rồi coi mọi chênh lệch là do thiết kế.

### 4.5. Định nghĩa điều kiện kết thúc trước

Một kế hoạch nên nói rõ:

- Cần bao nhiêu quan sát sử dụng được hoặc những nhóm nào phải được quan sát.
- Mỗi người phải có tối thiểu bao nhiêu cơ hội hoặc bao lâu theo dõi.
- Ngày kết thúc tuyển và ngày chốt quyết định.
- Ai có quyền tạm dừng và dựa trên điều kiện nào.
- Nếu đến hạn mà chưa đủ dữ liệu, sẽ giảm phạm vi kết luận, đổi cách tuyển hay thiết kế lại ra sao.

Với phân tích định lượng theo kế hoạch cố định, xem kết quả mỗi ngày rồi dừng đúng lúc có vẻ thuận lợi có thể làm sai lệch kết luận. Nếu muốn ra quyết định tuần tự, cần thiết kế phương pháp và quy tắc tương ứng từ đầu; một bảng chỉ số cập nhật liên tục chưa phải là phương pháp phân tích tuần tự.

Có thể xem dữ liệu thường xuyên để phát hiện lỗi hoặc bảo vệ người tham gia. Hãy phân biệt việc giám sát vận hành đó với quyền tuyên bố giả thuyết đã được xác nhận.

## 5. Ghi nhận dữ liệu: tách kế hoạch, bằng chứng và diễn giải

Một hệ thống gọn giữ bốn phần tài liệu: phiếu thiết kế, nhật ký gốc, bảng tổng hợp và biên bản quyết định. Sơ đồ sau đặt chúng vào quy trình chuẩn bị, kiểm tra chất lượng và kết thúc một vòng thử:

```mermaid
flowchart TD
    A["Chốt quyết định và giả định"] --> B["Thiết kế mẫu và cửa sổ quan sát"]
    B --> C["Khóa phiếu kế hoạch và phiên bản"]
    C --> D["Kiểm tra kịch bản và công cụ ghi nhận"]
    D --> E{"Công cụ và quy tắc đã rõ?"}
    E -->|Chưa| C
    E -->|Rồi| F["Ghi nhật ký quan sát và sự kiện gốc"]
    F --> G["Đối chiếu trợ giúp, dữ liệu thiếu và sai lệch"]
    G --> H["Tổng hợp theo đúng mẫu số và cửa sổ"]
    H --> I["Lập biên bản quyết định và giới hạn"]
    I --> J{"Cần vòng thử mới?"}
    J -->|Có| A
    J -->|Không| K["Lưu bằng chứng và đóng vòng thử"]
```

Không cần công cụ phức tạp. Một bảng tính có cấu trúc và tài liệu quyết định liên kết được với bằng chứng thường tốt hơn nhiều ghi chú rời rạc chỉ người điều phối mới hiểu.

Mũi tên quay lại trước khi chạy thể hiện sửa công cụ hoặc làm rõ quy tắc, không phải sửa ngưỡng sau khi thấy kết quả. Vòng thử tiếp theo có mã và phiên bản riêng; bằng chứng gốc của vòng cũ vẫn được giữ theo phạm vi đồng ý và thời hạn lưu dữ liệu.

### 5.1. Phiếu thiết kế trước khi chạy

```text
Mã thử nghiệm:
Người phụ trách:
Phiên bản kế hoạch và ngày chốt:
Quyết định cần đưa ra:
Giả định và bằng chứng có thể bác bỏ:
Đối tượng, tiêu chí tuyển và loại trừ:
Đơn vị quan sát / đơn vị phân bổ nếu có:
Cách tuyển và các nhóm cần có:
Số lượng dự kiến, lý do và giới hạn:
Phiên bản giải pháp / điều kiện so sánh:
Kịch bản hoặc tác vụ:
Chỉ số chính và định nghĩa thành công:
Chỉ số bảo vệ, rủi ro cần theo dõi:
Thời điểm bắt đầu, đóng tuyển và kết thúc:
Cửa sổ quan sát và điều kiện đủ dữ liệu:
Quy tắc dừng, gia hạn hoặc hủy:
Quy tắc xử lý thiếu dữ liệu và loại quan sát:
Nguồn ghi nhận và cách kiểm tra hoạt động:
Quy tắc quyết định cho từng loại kết quả:
Cách xin đồng ý, phạm vi truy cập và thời hạn giữ dữ liệu:
```

Một “chỉ số bảo vệ” là tín hiệu nhóm không muốn làm xấu đi trong khi theo đuổi mục tiêu chính. Ví dụ: tỷ lệ người hiểu nhầm rằng prototype đã gửi một đơn hàng thật. Chỉ số này có thể khiến nhóm phải dừng phiên và giải thích lại, ngay cả khi thời gian hoàn thành tác vụ rất nhanh.

### 5.2. Nhật ký quan sát theo từng phiên hoặc đơn vị

| Trường | Ghi gì | Vì sao cần |
|---|---|---|
| Mã người tham gia | Mã thay cho tên trong bảng phân tích | Giảm việc lan truyền thông tin định danh |
| Nhóm và tiêu chí đủ điều kiện | Những thuộc tính liên quan đến giả định | Biết kết quả đến từ ai |
| Mốc thời gian | Ngày, giờ, múi giờ hoặc thời gian tương đối nhất quán | Ghép đúng phiên và cửa sổ quan sát |
| Phiên bản và điều kiện | Bản prototype, kịch bản, cách phân bổ | Không trộn các điều kiện khác nhau |
| Tình huống và tác vụ | Điều người tham gia được yêu cầu làm | Xác định cơ hội quan sát |
| Hành vi | Những gì đã xảy ra, theo trình tự | Giữ bằng chứng trước diễn giải |
| Mức trợ giúp | Không có, nhắc lại yêu cầu, gợi ý hay làm thay | Phân biệt tự hoàn thành với được hỗ trợ |
| Kết quả | Thành công, không thành công, bỏ dở hoặc không quan sát được | Bảo toàn các trường hợp bất lợi và thiếu dữ liệu |
| Thời lượng | Mốc bắt đầu và kết thúc theo định nghĩa | So sánh nhất quán |
| Sự cố hoặc sai lệch | Mất mạng, người điều phối lệch kịch bản, sai phiên bản | Giải thích giới hạn dữ liệu |
| Nguồn bằng chứng | Mã bản ghi, mốc thời gian hoặc mã sự kiện | Có thể kiểm tra lại khi được phép |
| Ghi chú diễn giải | Giả thuyết về nguyên nhân, tách khỏi hành vi | Tránh biến suy đoán thành sự thật |

Nếu không cần ghi âm hoặc ghi hình để trả lời câu hỏi, có thể chỉ ghi quan sát có cấu trúc. Nếu có ghi, cần sự đồng ý phù hợp và giải thích rõ mục đích, ai được xem, khi nào xóa. Không đưa dữ liệu cá nhân thật vào prototype nếu dữ liệu giả đã đủ cho tác vụ.

### 5.3. Ví dụ tách quan sát khỏi nhận định

**Quan sát:** Người P05 dừng tại trường “Số lượng”, nhập `2`, quay lại xem tên sản phẩm rồi hỏi: “Ở đây là hai thùng hay hai chai?”. Người điều phối giải thích đơn vị; P05 tiếp tục tác vụ.

**Nhận định có cơ sở:** Đơn vị đo tại trường nhập chưa đủ rõ với P05. Tác vụ này không được tính là hoàn thành độc lập theo quy tắc đã đặt.

**Nhận định vượt quá bằng chứng:** Người dùng không biết quản lý tồn kho, hoặc mọi cửa hàng đều cần hướng dẫn trực tiếp.

Câu nói nguyên văn có thể giúp hiểu hành vi nhưng không thay cho định nghĩa kết quả. Một người nói “dễ lắm” sau khi được hướng dẫn vẫn là một phiên có trợ giúp.

### 5.4. Nếu dùng sự kiện sản phẩm

Cần thống nhất ý nghĩa sự kiện với người triển khai và người phân tích:

```text
Tên sự kiện: replenishment_list_completed
Được ghi khi: người dùng xác nhận xong danh sách trong môi trường thử.
Không được ghi khi: mới mở trang, lưu bản nháp hoặc người điều phối làm thay.
Thuộc tính tối thiểu:
- experiment_id
- participant_id dạng mã
- prototype_version hoặc product_version
- event_time với múi giờ thống nhất
- session_id
- assisted: true / false
```

Đây là ví dụ minh họa, không phải yêu cầu phải xây hệ thống theo dõi mới cho mọi thử nghiệm. Chỉ thu thuộc tính cần cho câu hỏi. Trước phiên chính thức, kiểm tra rằng sự kiện có thể xuất hiện, không bị ghi trùng khi tải lại và có thể phân biệt hành động thử nội bộ với người tham gia thật.

Thiếu sự kiện chưa chắc đồng nghĩa thiếu hành vi. Có thể công cụ ghi nhận bị lỗi. Khi mất khả năng phân biệt, ghi là thiếu dữ liệu hoặc không quan sát được theo quy tắc, thay vì tự động mã hóa thành thất bại hay thành công.

## 6. Xử lý thay đổi và chất lượng dữ liệu trong khi chạy

### 6.1. Lưu phiên bản thay vì sửa lịch sử

Một nhật ký thay đổi ngắn nên ghi:

```text
Thời điểm | Điều thay đổi | Lý do | Quan sát bị ảnh hưởng | Cách xử lý
```

Phân biệt hai tình huống:

- **Sửa lỗi công cụ ghi nhận:** cần biết dữ liệu trước đó có dùng được không và có cần kiểm tra lại không.
- **Đổi giải pháp hoặc kịch bản:** người tham gia sau thay đổi đang trải nghiệm điều kiện khác; không gộp kết quả như thể cùng một phiên bản.

Khi thử nghiệm định tính được tổ chức theo nhiều vòng cải tiến, việc đổi thiết kế là bình thường. Hãy kết luận theo từng vòng và trình bày điều đã học, không tạo một tỷ lệ tổng hợp che mất việc sản phẩm đã thay đổi.

### 6.2. Định nghĩa dữ liệu thiếu và loại trừ

Nên phân biệt ít nhất:

- Không đến phiên.
- Bắt đầu nhưng tự bỏ dở vì khó khăn trong tác vụ.
- Không thể tiếp tục do sự cố ngoài tác vụ.
- Bản ghi không sử dụng được.
- Không đáp ứng tiêu chí đã xác định từ trước.

Không loại trường hợp bỏ dở vì khó dùng khỏi mẫu số rồi chỉ tính trên những người kiên trì hoàn thành. Với phép so sánh có phân bổ ngẫu nhiên, cách xử lý người không tuân thủ hoặc rời bỏ còn phụ thuộc mục tiêu ước lượng; không chuyển họ sang nhóm khác sau khi biết kết quả để làm chênh lệch đẹp hơn.

Có thể bổ sung phân tích khác để hiểu hiện tượng, nhưng phải gắn nhãn là phân tích bổ sung và giữ kết quả theo kế hoạch ban đầu.

### 6.3. Giảm ảnh hưởng của người điều phối

- Dùng cùng yêu cầu tác vụ cho các phiên cùng điều kiện.
- Không khen một lựa chọn trước khi người tham gia hoàn tất.
- Ghi chính xác thời điểm và nội dung đã trợ giúp.
- Tách việc nhắc lại yêu cầu khỏi việc chỉ cách sử dụng.
- Khi có nhiều người quan sát, thống nhất cách mã hóa bằng một vài tình huống mẫu.
- Kiểm tra những trường hợp không khớp giữa người ghi nhận trước khi tổng hợp.

Một quy tắc như “thành công mà không cần trợ giúp” chỉ có giá trị nếu cả nhóm hiểu “trợ giúp” theo cùng cách. Nếu người điều phối luôn chỉ tay vào nút tiếp theo nhưng không ghi nhận, dữ liệu sẽ phản ánh một trải nghiệm có người hướng dẫn chứ không phải tự phục vụ.

## 7. Sản phẩm mẫu: thử prototype lập danh sách nhập hàng

Tất cả tên và số liệu trong ví dụ sau là giả định phục vụ học tập, không phải kết quả khảo sát thị trường.

### 7.1. Câu hỏi và phạm vi

Một nhóm đang cân nhắc xây tính năng lập danh sách nhập hàng cho chủ cửa hàng độc lập. Trước khi đưa vào lộ trình phát triển, nhóm muốn biết chủ cửa hàng có hiểu và tự hoàn tất luồng cơ bản trên prototype hay không.

**Giả định:** Với dữ liệu hàng hóa mẫu, người tham gia đủ điều kiện có thể tạo đúng một danh sách nhập hàng và xác nhận hoàn tất mà không được hướng dẫn sử dụng giao diện.

**Không kiểm tra trong vòng này:** lợi ích tiết kiệm thời gian trong công việc thật, độ chính xác của dự báo tồn kho, khả năng trả tiền và việc quay lại sử dụng. Prototype không gửi đơn mua hàng thật.

### 7.2. Kế hoạch mẫu và thời gian

- Tuyển có chủ đích những người trực tiếp lập danh sách nhập hàng trong tháng gần nhất, tự quyết định cho một cửa hàng độc lập và chưa xem prototype.
- Dự kiến quan sát 12 người: sáu người hiện dùng bảng tính, sáu người dùng ghi chép thủ công. Cách chia nhằm quan sát hai quy trình hiện tại, không đại diện cho tỷ trọng ngoài thị trường.
- Đơn vị kết quả chính là một người thực hiện lần đầu một tác vụ đã chuẩn hóa.
- Mỗi phiên dự kiến 25 phút, gồm giới thiệu, tác vụ và trao đổi sau tác vụ. Chỉ khoảng thời gian làm tác vụ được dùng cho chỉ số thời gian hoàn thành.
- Kế hoạch kéo dài 10 ngày làm việc: ba ngày tuyển và chuẩn bị; năm ngày chạy phiên; một ngày đối chiếu dữ liệu; một ngày đưa ra quyết định.
- Phiên bản prototype giữ nguyên là V1 trong toàn bộ vòng. Phát hiện lỗi chặn tác vụ sẽ được ghi lại; nếu buộc phải đổi V1 thì phải kết thúc hoặc tách vòng thay vì gộp tùy tiện.

Ngưỡng hành động nội bộ được đặt trước: chỉ chuyển sang thiết kế pilot nếu có ít nhất `9/12` người hoàn thành độc lập trong sáu phút và không có trường hợp hiểu sai đơn vị gây sai số lượng mục tiêu. Đây là ngưỡng sàng lọc rủi ro của nhóm cho vòng khám phá này, không phải chuẩn ngành hoặc bằng chứng thống kê về toàn bộ khách hàng.

Quy tắc tính:

- Bắt đầu tính giờ sau khi đọc xong yêu cầu và người tham gia bắt đầu thao tác.
- Dừng khi danh sách đúng được xác nhận hoàn tất.
- Gợi ý cách dùng giao diện làm mất điều kiện “độc lập”.
- Người tự bỏ dở vẫn nằm trong mẫu số đã bắt đầu tác vụ.
- Thời gian sau trợ giúp chỉ dùng mô tả phiên, không được đưa vào thời gian hoàn thành độc lập.

### 7.3. Dữ liệu quan sát giả định

Nhóm có 14 người đủ điều kiện đã đồng ý và được xếp lịch. Hai người không đến, còn 12 người bắt đầu tác vụ. Cả 12 phiên đều có dữ liệu sử dụng được, không có phiên bị loại do công cụ.

| Mã | Quy trình hiện tại | Kết quả tác vụ | Thời gian đến khi hoàn tất | Ghi chú quan trọng |
|---|---|---|---|---|
| P01 | Bảng tính | Độc lập | 4 phút 20 giây | Không cần trợ giúp |
| P02 | Bảng tính | Độc lập | 5 phút 10 giây | Không cần trợ giúp |
| P03 | Bảng tính | Độc lập | 4 phút 55 giây | Không cần trợ giúp |
| P04 | Bảng tính | Độc lập | 5 phút 40 giây | Không cần trợ giúp |
| P05 | Bảng tính | Có trợ giúp | 7 phút 30 giây | Hiểu sai đơn vị số lượng |
| P06 | Bảng tính | Độc lập | 6 phút 20 giây | Vượt ngưỡng sáu phút |
| P07 | Thủ công | Độc lập | 5 phút 50 giây | Không cần trợ giúp |
| P08 | Thủ công | Độc lập | 5 phút 25 giây | Không cần trợ giúp |
| P09 | Thủ công | Độc lập | 5 phút 55 giây | Không cần trợ giúp |
| P10 | Thủ công | Có trợ giúp | 8 phút 10 giây | Hiểu sai đơn vị số lượng |
| P11 | Thủ công | Tự bỏ dở | Không hoàn tất | Dừng tại bước chọn hàng |
| P12 | Thủ công | Có trợ giúp | 7 phút 50 giây | Cần gợi ý bước xác nhận |

Bảng tổng hợp phải giữ các mẫu số khác nhau:

```text
Người đã xếp lịch:                         14
Người không đến:                            2
Người bắt đầu và được phân tích:           12
Hoàn thành độc lập, không giới hạn 6 phút: 8/12
Hoàn thành độc lập trong 6 phút:           7/12
Hoàn thành sau trợ giúp:                   3/12
Tự bỏ dở:                                  1/12
Hiểu sai đơn vị số lượng:                  2/12
```

`2/12` hiểu sai đơn vị là một loại vấn đề nằm trong các kết quả tác vụ, không phải một nhóm cộng thêm vào tổng số người. Nếu cộng tất cả các dòng tỷ lệ với nhau sẽ đếm trùng.

### 7.4. Diễn giải và quyết định

V1 chưa đạt quy tắc chuyển sang pilot: chỉ `7/12` người hoàn thành độc lập trong sáu phút và có hai trường hợp hiểu sai đơn vị. Báo “11/12 người cuối cùng hoàn thành” sẽ che mất việc ba người phải được giúp và không đúng chỉ số chính.

Hướng xử lý hợp lý:

1. Chưa ưu tiên xây nguyên luồng V1 để đưa vào pilot.
2. Sửa cách biểu diễn đơn vị và bước xác nhận, dựa trên quan sát tại các phiên liên quan.
3. Thử phiên bản V2 ở một vòng mới với tiêu chí được chốt trước và người tham gia phù hợp; ưu tiên người chưa được học cách dùng từ vòng V1.
4. Giữ kết quả V1 và V2 tách biệt. Nếu mời lại người cũ để kiểm tra một thay đổi, ghi rõ ảnh hưởng của việc họ đã biết tác vụ.
5. Nếu V2 khả dụng hơn, vẫn cần thử nghiệm riêng về việc chủ cửa hàng có dùng trong công việc thật hay không trước khi kết luận về giá trị và duy trì sử dụng.

Không nên kết luận rằng người dùng thủ công nói chung kém hơn người dùng bảng tính. Số đếm trong từng nhóm ở đây chỉ là tín hiệu để tìm hiểu thêm; mẫu nhỏ có chủ đích không đủ để xếp hạng hai phân khúc ngoài thị trường.

### 7.5. Đầu ra hoàn chỉnh: bản ghi quyết định của vòng V1

Bản ghi dưới đây là sản phẩm bàn giao của tình huống giả định, dùng cùng dữ kiện ở trên. Một đồng đội không tham dự phiên vẫn có thể kiểm tra quyết định từ bảng P01–P12 và quy tắc đã chốt.

| Trường bàn giao | Nội dung đã điền |
|---|---|
| Mã vòng / phiên bản | NH-01 / prototype V1; một tác vụ lần đầu cho mỗi chủ cửa hàng |
| Quyết định chờ | Có chuyển luồng V1 sang bước thiết kế pilot giới hạn hay chưa? |
| Đối tượng và cách tuyển | Chủ cửa hàng độc lập trực tiếp lập danh sách trong tháng gần nhất, chưa xem prototype; tuyển có chủ đích, sáu người dùng bảng tính và sáu người ghi thủ công |
| Điều kiện quan sát | Phiên 25 phút, chỉ tính thời gian tác vụ; vòng 10 ngày làm việc, không đổi V1 |
| Quy tắc chuyển bước | Ít nhất 9/12 hoàn thành đúng, độc lập trong sáu phút; không có ca hiểu sai đơn vị gây sai số lượng mục tiêu |
| Dòng chảy mẫu | 14 người xếp lịch, hai người không đến, 12 bắt đầu và cả 12 có dữ liệu dùng được |
| Kết quả chính | 7/12 đạt đủ điều kiện; P06 độc lập nhưng quá thời gian; P05, P10, P12 có trợ giúp; P11 bỏ dở |
| Tín hiệu bảo vệ | P05 và P10 hiểu sai đơn vị; không cộng hai người này thêm lần nữa vào tổng mẫu |
| Sai lệch kế hoạch | Không có thay đổi phiên bản hay loại phiên do công cụ trong bộ dữ liệu giả định này |
| Quyết định | Chưa chuyển V1 sang thiết kế pilot: không đạt cả ngưỡng chính lẫn điều kiện đơn vị |
| Việc tiếp theo | Người thiết kế sửa nhãn đơn vị và bước xác nhận; người nghiên cứu kiểm tra kịch bản; PM duyệt kế hoạch V2 trước khi tuyển vòng mới |
| Điều kiện mở lại | V2 có tiêu chí chốt trước và vòng quan sát riêng đạt quy tắc mới; sau đó vẫn cần kiểm tra giá trị trong công việc thật |
| Giới hạn | Không suy rộng tỷ lệ ra thị trường, không kết luận về trả tiền, tiết kiệm thời gian hay duy trì sử dụng |

Các quy tắc nghiệm thu kết quả được viết thành Given–When–Then để thống nhất mã hóa:

| Given — Điều kiện | When — Quan sát | Then — Ghi nhận |
|---|---|---|
| Người đủ điều kiện bắt đầu tác vụ V1 lần đầu | Danh sách đúng được xác nhận trong sáu phút, không có gợi ý cách dùng | Đạt chỉ số chính; giữ mốc thời gian và mã phiên làm bằng chứng |
| Cùng điều kiện V1 | Hoàn thành độc lập sau sáu phút như P06 | Ghi độc lập nhưng không đạt chỉ số chính, không đổi giới hạn thời gian |
| Người đã bắt đầu | Cần giải thích đơn vị hoặc bước xác nhận | Ghi trợ giúp cùng nội dung và thời điểm; không tính vào hoàn thành độc lập |
| Người đã bắt đầu | Tự bỏ dở vì khó dùng như P11 | Giữ trong mẫu số 12 và ghi bước bỏ dở; không xóa phiên để nâng tỷ lệ |

### 7.6. Vì sao chọn thiết kế này?

1. **Hai nhóm quy trình để tìm khó khăn khác nhau:** Chia sáu–sáu tạo cơ hội quan sát cả hai cách làm, nhưng không giả vờ đó là cơ cấu thị trường. Nhờ vậy quyết định sửa giao diện không dựa vào việc xếp hạng phân khúc từ vài người.
2. **Kết hợp đúng tác vụ, độc lập và thời gian:** P06 chứng minh “độc lập” chưa đủ đạt mục tiêu; ba người có trợ giúp chứng minh “cuối cùng làm xong” cũng chưa đủ. Tách các điều kiện giữ đúng câu hỏi tự phục vụ.
3. **Có điều kiện bảo vệ về đơn vị:** Một luồng nhanh nhưng tạo sai số lượng chưa an toàn để thử trong công việc thật. Vì thế hai lỗi đơn vị vẫn chặn chuyển bước dù giả sử tỷ lệ hoàn thành đạt ngưỡng.
4. **Giữ phiên bản và nhịp quyết định:** V1 cố định giúp truy nguyên kết quả; V2 là vòng mới để tránh trộn hiệu ứng thiết kế và việc người tham gia đã được học. Mốc 10 ngày giới hạn chi phí khám phá, không phải bằng chứng về duy trì sử dụng.

### 7.7. Nhánh ngoại lệ trước khi áp dụng bản ghi

Nếu một phiên mới mất sự kiện hoàn tất nhưng người quan sát có ghi chú đủ mốc giờ, danh sách đúng và mức trợ giúp, hãy đối chiếu nguồn thay thế theo quy tắc đã chốt, không coi thiếu sự kiện là thất bại ngay. Nếu cả sự kiện lẫn bằng chứng quan sát đều không đủ, gắn cờ “không quan sát được”, nêu số phiên ảnh hưởng và không báo tỷ lệ hoàn thành sạch như bộ dữ liệu 12 phiên ở trên. Trường hợp thiếu này là nhánh xử lý giả định, **không thay đổi các số đếm của NH-01**.

Nếu prototype khiến người tham gia tưởng đã gửi đơn mua thật, dừng phiên để giải thích và ghi sự cố bảo vệ. Không thực hiện đơn hàng thật để tiếp tục phép thử; việc tiếp tục hay mở vòng khác phải dựa trên phạm vi đồng ý và kế hoạch được rà lại.

## 8. Biến kết quả thành tài liệu quyết định

Một báo cáo thử nghiệm không cần dài nhưng phải cho người không dự phiên hiểu được đường đi từ bằng chứng đến hành động.

### 8.1. Cấu trúc bản ghi kết quả

1. **Quyết định đang chờ:** quyết định nào thực sự được hỗ trợ bởi thử nghiệm.
2. **Thiết kế đã chạy:** đối tượng, cách tuyển, phiên bản, số lượng, thời gian và cửa sổ quan sát.
3. **Khác biệt so với kế hoạch:** điều gì thay đổi, khi nào và ảnh hưởng đến đâu.
4. **Kết quả chính:** số đếm, mẫu số, định nghĩa, kết quả bất lợi và dữ liệu thiếu.
5. **Bằng chứng giải thích:** hành vi, trích dẫn ngắn, trường hợp lặp lại và trường hợp trái ngược.
6. **Giới hạn:** chưa quan sát ai, chưa đủ bao lâu, yếu tố nào có thể gây sai lệch.
7. **Quyết định và lý do:** tiếp tục, sửa, dừng đầu tư hoặc thu thập thêm bằng chứng nào.
8. **Việc tiếp theo:** người phụ trách, thời điểm và điều kiện mở lại quyết định.

### 8.2. Phân biệt ba trạng thái bằng chứng

| Trạng thái | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| Tín hiệu hỗ trợ trong phạm vi thử | Quan sát phù hợp với giả định ở điều kiện đã kiểm tra | Tiến thêm một bước tương xứng với độ tin cậy, chưa tự động mở rộng toàn bộ |
| Tín hiệu chống lại giả định | Quan sát trái với giả định hoặc rủi ro vượt giới hạn đã đặt | Sửa, giảm phạm vi hoặc ngừng hướng đó tùy mức quan trọng |
| Chưa đủ để kết luận | Thiếu đối tượng, ít cơ hội quan sát, lỗi ghi nhận hoặc kết quả lẫn lộn | Xác định thiếu gì trước khi quyết định có đáng thử tiếp |

Không dùng “chưa đủ dữ liệu” làm cái cớ vô hạn để bảo vệ một ý tưởng không được ủng hộ. Hãy nêu cụ thể bằng chứng bổ sung nào có thể đổi quyết định và chi phí có đáng bỏ ra không.

### 8.3. Kết nối với ưu tiên và lộ trình

Kết quả khám phá có thể thay đổi độ tin cậy của một cơ hội sản phẩm, nhưng không tự động quyết định toàn bộ ưu tiên. Người quản lý sản phẩm vẫn cần cân nhắc giá trị kỳ vọng, chi phí, rủi ro và các cơ hội khác.

Ví dụ, một vấn đề khả dụng nghiêm trọng có thể khiến nhóm hoãn pilot để sửa trước. Một tín hiệu hành vi thuận lợi có thể cho phép đầu tư vào pilot giới hạn thay vì lập tức cam kết ngày ra mắt. Giữ liên kết từ quyết định ưu tiên đến bản ghi thử nghiệm giúp nhóm xem lại lý do khi điều kiện thị trường hoặc dữ liệu thay đổi.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hậu quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ tuyển đồng nghiệp hoặc khách hàng thân thiết | Thu được phản hồi dễ chịu và thiếu bối cảnh thực | Tuyển theo tiêu chí hành vi, ghi rõ nguồn; thay “người quen sẵn sàng giúp” bằng “người trực tiếp lập danh sách trong tháng gần nhất” |
| Chốt số người theo một con số truyền miệng | Không phù hợp câu hỏi hoặc độ đa dạng | Giải thích quy mô bằng quyết định, loại bằng chứng và khoảng trống cần giảm; nêu nhóm quy trình nào phải có mặt trước khi chốt số phiên |
| Lấy số lượt thao tác làm số người | Phóng đại lượng bằng chứng độc lập | Báo đúng đơn vị và tách các lượt lặp: 12 người làm ba tác vụ là 12 người và 36 lượt, không phải 36 người |
| Chỉ tính trên người hoàn thành | Loại mất thất bại và rơi rụng | Chốt mẫu số trước, giữ người bỏ dở đúng quy tắc: với NH-01 báo 7/12 đạt chỉ số chính, không chia cho 11 người cuối cùng làm xong |
| Quan sát chưa đủ nhịp hành vi | Nhầm chưa có cơ hội với không có nhu cầu | Thiết kế cửa sổ theo sự kiện hoặc chu kỳ; theo dõi đến cơ hội nhập hàng kế tiếp thay vì mặc định một tuần đủ cho mọi cửa hàng |
| Dừng khi xuất hiện kết quả đẹp | Làm kết luận phụ thuộc thời điểm thuận lợi | Chốt quy tắc dừng và phương pháp phân tích từ đầu; ở kế hoạch cố định, giữ mốc chốt dù tỷ lệ tạm thời vừa vượt ngưỡng |
| Sửa prototype rồi gộp mọi phiên | Không biết phiên bản nào tạo ra kết quả | Gắn phiên bản và kết luận theo từng vòng; lưu V1, ghi lý do đổi và mở bảng V2 riêng thay vì ghi đè cột kết quả |
| Chỉ ghi cảm nhận cuối buổi | Không xác định được hành vi và mức trợ giúp | Ghi theo tác vụ, theo mốc thời gian và nguồn bằng chứng; thay “dễ dùng” bằng “hỏi đơn vị ở phút thứ ba, được giải thích rồi hoàn tất” |
| Coi thiếu sự kiện là không có hành vi | Lỗi công cụ bị hiểu thành hành vi người dùng | Kiểm tra công cụ và phân biệt thiếu dữ liệu; đối chiếu nhật ký theo quy tắc, nếu không xác minh được thì gắn cờ “không quan sát được” |
| Dùng thành công tác vụ để khẳng định giá trị kinh doanh | Đầu tư hoặc ra mắt vượt quá bằng chứng | Thiết kế thử nghiệm kế tiếp cho nhu cầu và tác động thực; sau vòng khả dụng, chạy pilot theo cơ hội sử dụng thật trước khi kết luận người dùng quay lại |

## Bài thực hành

Các bộ dữ kiện sau độc lập với nhau và với sản phẩm mẫu; không cộng số người giữa các bài. Số liệu đều giả định cho việc luyện tập.

### Bài 1. Chốt đơn vị và mẫu số

Một nhóm thử luồng nộp đề nghị hoàn chi trên prototype V1. Có 16 người đủ điều kiện được xếp lịch; bốn người không đến, 12 người bắt đầu, mỗi người làm một tác vụ. Trong 12 người: sáu người hoàn thành đúng, độc lập trong bốn phút; hai người độc lập trong năm phút; ba người cần gợi ý giao diện; một người tự bỏ dở vì không hiểu bước tải chứng từ. Các nhóm này không trùng nhau; không có lỗi ghi nhận.

**Yêu cầu đầu ra:** Viết dòng chảy mẫu, xác định đơn vị kết quả chính, tính hai tỷ lệ dạng số đếm “độc lập” và “độc lập trong bốn phút”. Nêu vì sao người bỏ dở không được loại và vì sao không dùng 16 làm mẫu số của chỉ số khả dụng này.

### Bài 2. Đóng báo cáo khi cửa sổ chưa đủ

Một thử nghiệm yêu cầu theo dõi đủ 14 ngày, tính theo thời gian trôi qua từ 09:00 ngày kích hoạt, cùng múi giờ. A kích hoạt lúc 09:00 ngày 2, B ngày 8, C ngày 10 của cùng tháng. Nhóm chốt báo cáo lúc 09:00 ngày 20; không có sự cố ghi nhận, nhưng đề bài không cung cấp hành vi quay lại của ai.

**Yêu cầu đầu ra:** Lập bảng ngày đủ cửa sổ và trạng thái đủ/chưa đủ của ba người. Đề xuất hai cách báo cáo hoặc dời mốc chốt để không biến thời gian theo dõi ngắn thành thất bại. Nêu có tính được tỷ lệ quay lại từ dữ kiện này không và giải thích.

### Bài 3. Đối chiếu thiếu dữ liệu và sai phiên bản

Kế hoạch luồng tạo nhắc việc V1 đã chốt: mẫu số là toàn bộ năm người đủ điều kiện bắt đầu tác vụ V1; thành công là hoàn tất đúng, không trợ giúp trong năm phút. Nhật ký quan sát có cấu trúc được chấp nhận làm nguồn đối chiếu nếu đủ kết quả, mốc thời gian và mức trợ giúp. Ngưỡng chuyển bước là ít nhất 4/5 thành công. Dữ liệu:

| Người | Phiên bản | Quan sát |
|---|---|---|
| R1 | V1 | Sự kiện và nhật ký xác nhận đúng, độc lập, ba phút |
| R2 | V1 | Thiếu sự kiện; nhật ký đủ mốc giờ, kết quả đúng, độc lập, bốn phút |
| R3 | V1 | Tự bỏ dở vì khó dùng; nhật ký đầy đủ |
| R4 | V1 | Hoàn tất sau gợi ý giao diện, bốn phút; nhật ký đầy đủ |
| R5 | V1 | Mất kết nối; cả sự kiện lẫn nhật ký không xác định được kết quả cuối |
| R6 | V2 | Hoàn tất đúng, độc lập, ba phút; thuộc vòng V2 riêng |

**Yêu cầu đầu ra:** Mã hóa từng dòng thành đạt/không đạt/không quan sát được/tách vòng, ghi nguồn bằng chứng. Báo số đếm V1 mà không xóa R5 hay gộp R6. Kiểm tra ngay cả trường hợp tốt nhất cho R5 thì V1 có thể đạt ngưỡng đã đặt không; không biến khoảng khả năng thành tỷ lệ thành công đã biết.

### Bài 4. Thiết kế kế hoạch tổng hợp cho nhắc gia hạn hợp đồng

Bạn chuẩn bị kiểm tra tính năng nhắc gia hạn hợp đồng cho một công cụ quản lý công việc. Phân khúc dự kiến là người quản lý vận hành tại doanh nghiệp nhỏ. Họ không gia hạn hợp đồng hằng ngày; các mốc gia hạn phụ thuộc từng hợp đồng.

Nhóm đề xuất: mời 10 người quen dùng thử một tuần, hỏi họ có thích không, rồi xây tính năng nếu tám người trả lời có.

Hãy viết lại kế hoạch ở mức đủ để một đồng đội có thể thực hiện:

1. Chọn một quyết định hẹp và một giả định cần kiểm tra, không cố kiểm tra mọi thứ trong một tuần.
2. Viết tiêu chí tuyển dựa trên vai trò và kinh nghiệm liên quan.
3. Xác định đơn vị quan sát, cách tuyển và những giới hạn của mẫu.
4. Chọn hành vi chính, mẫu số, định nghĩa trợ giúp và trường hợp không quan sát được.
5. Thiết kế cửa sổ thời gian phù hợp với giả định đã chọn.
6. Tạo các cột nhật ký cần thiết và quy tắc xử lý dữ liệu thiếu.
7. Đặt các hướng hành động khi tín hiệu thuận lợi, bất lợi hoặc chưa đủ dữ liệu.

Không cần bịa tỷ lệ gia hạn, mức tăng doanh thu hoặc số người cần thiết cho một phép so sánh định lượng khi đề bài chưa cung cấp dữ liệu để tính.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Dòng chảy là 16 xếp lịch → bốn không đến → 12 bắt đầu và có dữ liệu dùng được. Đơn vị kết quả chính là một người ở tác vụ đầu tiên. Độc lập là `8/12`, còn độc lập trong bốn phút là `6/12`; hai người năm phút thuộc nhóm độc lập nhưng không đạt điều kiện thời gian. Người bỏ dở là bằng chứng khó dùng của người đã bắt đầu, nên vẫn thuộc mẫu số 12. Mẫu số 16 trả lời một câu hỏi vận hành khác về toàn bộ người xếp lịch; bốn người chưa thử giao diện không thể được coi là bốn thất bại tác vụ.

**Bài 2.** A đủ cửa sổ lúc 09:00 ngày 16 và đã đủ tại mốc báo cáo; B đủ ngày 22, C đủ ngày 24 và đều chưa đủ. Cách thứ nhất là báo riêng một người đủ cửa sổ, hai người đang chờ và chỉ tính kết quả đủ cửa sổ khi đã có hành vi. Cách thứ hai là chờ đến 09:00 ngày 24, giữ nguyên ngày đóng tuyển để cả ba đủ thời gian; không kéo dài tùy theo kết quả đẹp hay xấu. Chưa tính được tỷ lệ quay lại vì đề chỉ cho biết độ chín dữ liệu, không cho biết ai quay lại.

**Bài 3.** R1 đạt từ cả hai nguồn; R2 đạt nhờ nhật ký đáp ứng quy tắc đối chiếu đã chốt, đồng thời gắn cờ thiếu sự kiện; R3 không đạt do bỏ dở; R4 không đạt điều kiện độc lập; R5 không quan sát được kết quả; R6 tách sang V2. V1 có hai đạt, hai không đạt và một chưa xác định trên năm người bắt đầu. Không báo `2/4` như kết quả chính vì như vậy đã tự bỏ R5; cũng không tự coi R5 thất bại đã được quan sát. Nếu R5 thật sự đạt thì tối đa chỉ `3/5`, vẫn dưới `4/5`, nên chưa chuyển bước được mà không cần suy đoán kết quả thiếu. Giữ cờ chất lượng dữ liệu và sửa công cụ trước vòng sau; R6 không bổ sung bằng chứng cho V1.

**Bài 4.** Một kế hoạch mẫu thu hẹp quyết định như sau:

| Thành phần | Nội dung gợi ý có thể bàn giao |
|---|---|
| Quyết định / giả định | Có đầu tư pilot giới hạn hay phải sửa luồng tạo nhắc trước; người quản lý tự tạo đúng ngày nhắc và người nhận trên prototype V1 |
| Tiêu chí tuyển | Người trực tiếp theo dõi hoặc xử lý gia hạn ít nhất một hợp đồng trong ba tháng gần nhất tại doanh nghiệp nhỏ; chưa xem V1; không tuyển chỉ vì quen nhóm |
| Cách tuyển / quy mô | Một vòng khám phá tám người: bốn đang dùng bảng tính, bốn theo dõi thủ công; tuyển qua nguồn có vai trò phù hợp và ghi nguồn. Đây là lựa chọn vận hành để quan sát hai quy trình, không phải cỡ mẫu chứng minh tác động |
| Đơn vị / tác vụ | Một người làm lần đầu một tác vụ: hợp đồng mẫu hết hạn ngày 30/11, tạo nhắc ngày 16/11 cho tài khoản vận hành thử; không dùng người nhận thật |
| Chỉ số / mẫu số | Đúng ngày và đúng tài khoản thử, không gợi ý giao diện, hoàn tất trong năm phút; mẫu số là người đủ điều kiện đã bắt đầu. Ghi cả hoàn thành có trợ giúp và bỏ dở |
| Thời gian | Ngày làm việc 1–3 tuyển và kiểm tra công cụ, ngày 4–7 chạy phiên 25 phút, ngày 8 đối chiếu và quyết định. Một phiên đủ cho câu hỏi khả dụng, không đủ cho câu hỏi giảm bỏ lỡ gia hạn |
| Nhật ký | Mã người, nguồn tuyển, vai trò, phiên bản, giờ bắt đầu/kết thúc, ngày nhắc và mã người nhận đã tạo, trợ giúp cùng thời điểm, bỏ dở, sự cố, mã bằng chứng, diễn giải riêng |
| Thiếu dữ liệu / thay đổi | Thiếu sự kiện thì đối chiếu nhật ký đã định; nếu không đủ bằng chứng thì gắn cờ không quan sát được và giữ dòng chảy mẫu. Đổi prototype thì tách vòng; đến ngày 8 mà thiếu phiên thì báo số thực tế, chưa áp ngưỡng trên tám người như thể đã đủ |
| Quy tắc hành động | Đặt trước ngưỡng nội bộ: ít nhất 6/8 đạt và không chọn nhầm người nhận. Đủ tám phiên, đạt cả hai điều kiện thì thiết kế pilot; đủ dữ liệu nhưng không đạt thì sửa; thiếu dữ liệu thì ghi thiếu gì, PM quyết định có tuyển bù một vòng được lên kế hoạch riêng không |
| Bảo vệ / phụ trách | Người nghiên cứu xin đồng ý trước, dùng dữ liệu hợp đồng giả và tài khoản thử, không gửi tới bên thứ ba; chỉ nhóm nghiên cứu và PM xem nhật ký mã hóa, xóa bản ghi phiên sau 30 ngày theo thỏa thuận minh họa. PM chốt quyết định sau khi người quan sát đối chiếu kết quả |

Các ngưỡng và lịch trên là lựa chọn minh họa phải chốt trước, không phải chuẩn ngành. Nếu ngày nhắc hoặc người nhận có thể gây tác động thật thì phải sửa môi trường thử trước khi chạy.

Có thể thu hẹp vòng đầu thành khả năng người quản lý tự tạo một lời nhắc đúng ngày và đúng người nhận trên prototype. Khi đó, một phiên có tác vụ chuẩn hóa có thể trả lời câu hỏi khả dụng, nhưng không trả lời việc lời nhắc có giúp giảm bỏ lỡ gia hạn trong thực tế hay không.

Nếu chọn kiểm tra giá trị thực, cần tìm người có hợp đồng sắp đến mốc liên quan, xác định sự kiện mục tiêu và theo dõi đủ cơ hội xảy ra. Một tuần theo lịch không bảo đảm điều đó. Không kích hoạt thông báo tới bên thứ ba ngoài phạm vi người tham gia đã đồng ý chỉ để làm thử nghiệm giống thực tế hơn.

Một kế hoạch tốt sẽ nói rõ giới hạn này và giữ bằng chứng hành vi tách khỏi câu trả lời “thích”. Nó cũng không biến một ngưỡng thuận tiện của nhóm thành bằng chứng thị trường có tính đại diện.

</details>

## Câu hỏi tự kiểm tra

1. Chọn ngẫu nhiên người tham gia và phân bổ ngẫu nhiên vào hai điều kiện giải quyết hai rủi ro khác nhau nào?
2. Vì sao báo `8/12` thường hữu ích hơn chỉ báo `66,7%` trong một vòng khám phá nhỏ?
3. Điều gì xảy ra với khả năng so sánh khi sửa prototype giữa vòng nhưng chỉ lưu một tỷ lệ tổng?
4. “Không xuất hiện sự kiện” khác “không xảy ra hành vi” như thế nào, và cần kiểm tra gì trước khi mã hóa?
5. Khi nào nhóm được xem dữ liệu trong lúc chạy mà không dùng việc xem đó để tuyên bố giả thuyết đã đạt?
6. Vì sao hoàn thành một tác vụ được giao chưa đủ để đưa tính năng vào lộ trình ra mắt rộng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Chọn ngẫu nhiên liên quan đến khả năng suy rộng trong phạm vi khung mẫu; phân bổ ngẫu nhiên hỗ trợ so sánh tác động giữa điều kiện. Phân bổ tốt không tự sửa sai lệch do chỉ những người rất tích cực tự nguyện tham gia.
2. `8/12` cho thấy cả lượng bằng chứng lẫn mẫu số để người đọc đánh giá giới hạn. Một tỷ lệ nhiều chữ số có thể che mẫu nhỏ và không khắc phục được sai lệch tuyển mẫu.
3. Kết quả không còn phản ánh một điều kiện thống nhất; không biết phần nào đến từ phiên bản nào hoặc từ việc người dùng đã được học. Cần giữ phiên bản, tách vòng và ghi lý do thay đổi thay vì gộp.
4. Sự kiện có thể thiếu do lỗi ghi nhận dù hành vi đã xảy ra. Kiểm tra công cụ, điều kiện phát sự kiện, trùng phiên và nguồn quan sát đối chiếu đã được cho phép; nếu không xác định được thì ghi thiếu dữ liệu, không đoán thành công hay thất bại.
5. Có thể kiểm tra để phát hiện công cụ hỏng, sai kịch bản hoặc rủi ro cho người tham gia theo quy tắc giám sát. Việc dừng để bảo vệ chất lượng khác việc dừng đúng lúc số liệu đẹp rồi tuyên bố thành công khi chưa có phương pháp quyết định tuần tự phù hợp.
6. Tác vụ được giao chỉ cho bằng chứng hẹp về điều kiện đã thử, thường là khả dụng có điều phối. Giá trị thực, chủ động sử dụng, quay lại, chi phí và rủi ro triển khai còn cần kiểm chứng tương xứng trước khi cam kết ra mắt.

</details>

## Checklist nghiệm thu

- [ ] Có một quyết định đang chờ và một giả định trọng tâm, ghi rõ điều vòng thử không kiểm tra.
- [ ] Tiêu chí tuyển và loại trừ kiểm tra được bằng hành vi, vai trò và mốc thời gian liên quan.
- [ ] Ghi nguồn tuyển, nhóm cần quan sát và giới hạn suy rộng của mẫu đã chọn.
- [ ] Phân biệt đơn vị người, tác vụ, tài khoản hoặc cửa hàng; không cộng lượt thao tác thành người độc lập.
- [ ] Khóa chỉ số chính, mẫu số, điều kiện thời gian và định nghĩa trợ giúp trước khi xem kết quả.
- [ ] Có ngày đóng tuyển, cửa sổ theo từng người và mốc quyết định; nhận diện được ai chưa đủ cơ hội quan sát.
- [ ] Chốt quy tắc kết thúc, tạm dừng vì rủi ro và cách xử lý khi đến hạn mà dữ liệu chưa đủ.
- [ ] Nhật ký giữ hành vi, phiên bản, mốc giờ, mức trợ giúp và nguồn bằng chứng tách khỏi diễn giải.
- [ ] Công cụ đã được thử; có cách đánh dấu sự kiện thiếu, ghi trùng, bỏ dở và gián đoạn kỹ thuật mà không xóa lịch sử.
- [ ] Bảng kết quả giữ dòng chảy từ xếp lịch đến phân tích, số đếm gốc và mọi thay đổi phiên bản; các nhóm chồng lấp được chú thích.
- [ ] Người tham gia đồng ý với phạm vi thu thập, người xem và thời hạn giữ dữ liệu; prototype không gây tác động thật ngoài phạm vi thử.
- [ ] Biên bản kết luận nêu bằng chứng, giới hạn, quyết định, người phụ trách và điều kiện mở lại; không suy từ khả dụng sang tác động kinh doanh.

## Kết luận

Thiết kế mẫu xác định bằng chứng đến từ ai. Thiết kế thời gian xác định người tham gia đã có đủ cơ hội thể hiện hành vi hay chưa. Thiết kế ghi nhận giữ cho kết quả có thể được kiểm tra thay vì phụ thuộc vào trí nhớ và kỳ vọng của nhóm.

Trước khi bắt đầu một thử nghiệm khám phá, hãy bảo đảm có thể trả lời bốn câu hỏi: **đúng đối tượng nào, đủ cơ hội quan sát nào, bằng chứng được ghi ra sao và quyết định nào sẽ thay đổi**. Khi bốn phần này khớp nhau, thử nghiệm mới thực sự giúp giảm rủi ro ưu tiên sai, xây sai hoặc ra mắt quá sớm.

## Tài liệu tham khảo

1. [GOV.UK Service Manual — Plan user research for your service](https://www.gov.uk/service-manual/user-research/plan-user-research-for-your-service)
   Tra cứu cách xác định nhóm người dùng, tổ chức số người tham gia và đưa phát hiện nghiên cứu vào quyết định sản phẩm.
2. [GOV.UK Service Manual — Plan a round of user research](https://www.gov.uk/service-manual/user-research/plan-round-of-user-research)
   Tra cứu lập kế hoạch một vòng nghiên cứu, chuẩn bị phiên, phân vai và bố trí thời gian thực hiện.
3. [GOV.UK Service Manual — Taking notes and recording user research sessions](https://www.gov.uk/service-manual/user-research/taking-notes-and-recording-user-research-sessions)
   Tra cứu cách ghi chú, ghi lại phiên nghiên cứu và chuẩn bị bằng chứng quan sát có thể xem lại.
4. [GOV.UK Service Manual — Managing user research data and participant privacy](https://www.gov.uk/service-manual/user-research/managing-user-research-data-participant-privacy)
   Tra cứu giới hạn dữ liệu cần thu, mục đích sử dụng, phạm vi truy cập và bảo vệ thông tin người tham gia.
