# Dựng nguyên mẫu Figma cho luồng nhận thưởng bị gián đoạn và ghi lại điểm người thử hiểu sai

> **Trọng tâm bài học:** Dùng hai luồng nguyên mẫu để kiểm tra người chơi hiểu trạng thái Q01 thế nào sau gián đoạn và ghi bằng chứng đủ rõ để quyết định sửa. **Nguyên tắc cốt lõi:** Không biến mất phản hồi thành kết luận chưa cấp thưởng; kết quả thử Figma cũng không thay thế kiểm thử cấp thưởng và thông báo trạng thái trên ứng dụng thật.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Chuyển bằng chứng nghiên cứu thành câu hỏi kiểm chứng bằng nguyên mẫu.
- Mô tả đúng trạng thái chưa xác minh, đã nhận và cần kiểm tra lại.
- Dựng hai luồng Figma có điểm bắt đầu và nhánh ngoại lệ rõ ràng.
- Ghi hành động đầu tiên, lời nói và điểm hiểu sai mà không lẫn chúng với suy đoán của người quan sát.
- Viết điều kiện chấp nhận cho nhấn lại, thoát ứng dụng và thông báo trạng thái bằng trình đọc màn hình.
- Phân biệt việc thử nguyên mẫu với kiểm thử cấp thưởng và khả năng tiếp cận trên ứng dụng thật.

## 1. Chốt câu hỏi sản phẩm trước khi mở Figma

Một nút nhận thưởng vẫn sáng sau khi mất kết nối có thể khiến người chơi nghĩ rằng mình chưa nhận được gì. Nếu nhóm sản phẩm chỉ làm một hộp thoại đẹp hơn, họ có thể giữ nguyên sự hiểu nhầm, tạo thêm thao tác đóng hộp thoại và vẫn bỏ sót người dùng trình đọc màn hình.

Trong quản lý sản phẩm, nguyên mẫu dùng để làm rõ một quyết định trước khi đầu tư triển khai: người chơi cần biết điều gì, ở thời điểm nào, và hành động tiếp theo có ý nghĩa gì? Bài này dùng Figma để thử hai hành trình của Hành Trình Sao: xác nhận ngay trong màn chơi và tra cứu lại sau gián đoạn. Kết quả cần có là bằng chứng quan sát được để sửa thiết kế, không chỉ là các màn hình có thể bấm qua lại.

Đừng bắt đầu bằng câu hỏi “Dùng hiệu ứng chuyển màn nào?”. Hãy bắt đầu bằng ba câu hỏi:

1. Khi phản hồi bị mất, người chơi nghĩ phần thưởng đang ở trạng thái nào?
2. Người chơi có biết làm gì tiếp theo mà không sợ mất thưởng hoặc nhận thêm ngoài ý muốn không?
3. Sau khi rời màn hình hoặc mở lại ứng dụng, họ có tìm được bằng chứng về lần nhận Q01 không?

Một giả thuyết có thể thử là:

> Nếu thông báo phân biệt rõ “chưa xác minh” với “đã nhận”, đồng thời có chỗ tra cứu lại, người chơi sẽ diễn giải đúng trạng thái và chọn hành động phù hợp hơn mà không cần hộp thoại bắt buộc.

Đây là giả thuyết thiết kế, chưa phải kết luận nghiên cứu. “Chọn hành động phù hợp” cũng không đồng nghĩa với “chỉ được phép bấm một nút”. Khi chưa xác minh được kết quả, kiểm tra trạng thái, tiếp tục chơi hoặc rời ứng dụng có thể đều hợp lệ nếu thiết kế giải thích rõ và hệ thống bảo toàn quyền nhận thưởng.

Hai hành trình trong bài không phải hai nhóm thử nghiệm ra mắt. Chúng có thể là hai phần bổ trợ trong cùng sản phẩm. Không suy ra phương án thắng thử nghiệm, mức tăng giữ chân hay hiệu quả doanh thu từ việc người thử bấm được nguyên mẫu.

## 2. Dữ kiện thực hành và ranh giới bằng chứng

Tình huống thuộc bộ dữ liệu học tập `nghien-cuu-va-do-luong-q01`, nhánh dựng nguyên mẫu. Dữ liệu là giả lập. Trong mùa **M01**, mỗi tài khoản đủ điều kiện chỉ nhận **Q01 một lần**, trị giá **100 vàng**.

| Mã bằng chứng | Hoàn cảnh | Câu gốc |
|---|---|---|
| PV01 | Kết nối bị ngắt | “Tôi thấy nút vẫn sáng nên tưởng mình chưa nhận được.” |
| PV02 | Vừa thắng trận | “Tôi muốn xem số vàng đã cộng trước khi thoát màn.” |
| PV03 | Chơi các trận liên tiếp | “Tôi muốn vào trận kế tiếp ngay, đừng bắt tôi đóng thêm một hộp thoại.” |
| PV04 | Mở lại ứng dụng sau khi mất mạng | “Tôi cần chỗ xem lại lần nhận gần nhất.” |
| PV05 | Dùng trình đọc màn hình | “Tôi nghe thấy chữ đang chờ, sau đó chẳng nghe gì nữa.” |

Người rà soát còn giữ GD01: hai yêu cầu cho cùng Q01 của tài khoản thử P01 trỏ tới **một bút toán cộng 100 vàng**. GD01 là bằng chứng kỹ thuật dùng để kiểm tra riêng. Không có khóa nối P01 với người trả lời phỏng vấn. Không được nói PV01 đã được cộng hai lần hoặc đã bị trừ vàng.

Các câu PV02 và PV03 phải được xem cùng nhau: người chơi muốn biết phần thưởng đã được cộng, nhưng không nhất thiết muốn bị chặn bằng hộp thoại. PV05 chỉ xuất hiện một lần trong hồ sơ vẫn đủ để đưa khả năng tiếp cận vào phạm vi thử; không dùng cách biểu quyết đa số để bỏ yêu cầu này.

Khi chuẩn bị tài liệu cho người thử, chỉ dùng dữ liệu giả lập cần thiết. Không đưa tên, địa chỉ liên hệ, bản ghi âm hoặc mã tài khoản thật vào file chia sẻ. Nếu thử công cụ AI để hỗ trợ viết nội dung, đầu vào chỉ được gồm các câu đã ẩn danh và mã PV được phép sử dụng. Không đưa GD01 hay mã tài khoản vào đầu vào AI.

Bài này không sử dụng bảng sự kiện của mẫu năm tài khoản, phép tính ưu tiên hoặc dữ liệu các đợt ra mắt. Chúng không phải kết quả của buổi thử nguyên mẫu và không được gộp vào mẫu người thử.

## 3. Tách sự thật của hệ thống khỏi điều giao diện đang biết

Khi một yêu cầu không nhận được phản hồi, có ít nhất hai khả năng: hệ thống chưa cấp thưởng, hoặc hệ thống đã cấp nhưng phản hồi không đến giao diện. Vì vậy, **mất phản hồi không đồng nghĩa với cấp thưởng thất bại**.

Nguyên mẫu cần thể hiện mức độ chắc chắn của thông tin, thay vì tự chọn một trong hai khả năng để làm luồng trông đơn giản hơn.

| Trạng thái dùng trong thiết kế | Điều đã biết | Nội dung minh họa | Hành động phù hợp |
|---|---|---|---|
| Đủ điều kiện, chưa gửi yêu cầu | Tài khoản đủ điều kiện Q01 trong M01; chưa có yêu cầu trong kịch bản này | “Q01 · 100 vàng” | “Nhận thưởng” |
| Đang xử lý | Đã gửi yêu cầu, chưa có kết quả xác minh | “Đang kiểm tra kết quả nhận Q01…” | Không trình bày như một cơ hội nhận mới |
| Chưa xác minh được | Chưa có kết quả đáng tin cậy sau gián đoạn | “Chưa xác minh được kết quả Q01. Bạn có thể kiểm tra lại.” | “Kiểm tra trạng thái”; có đường tiếp tục chơi |
| Đã xác nhận nhận thưởng | Có kết quả đáng tin cậy cho đúng Q01, M01 | “Đã nhận Q01 · +100 vàng” | “Trận tiếp theo”; “Xem lần nhận gần nhất” |
| Đã xác minh chưa cấp | Có kết quả có thẩm quyền cho biết Q01 chưa được cấp và vẫn đủ điều kiện | “Q01 chưa được nhận” | Cho phép gửi lại yêu cầu của cùng quyền nhận, theo quy tắc nghiệp vụ |
| Không tải được lịch sử | Việc tra cứu không thành công | “Chưa tải được lần nhận gần nhất” | “Thử tải lại”; quay về màn chơi |

Các câu chữ trong bảng là **đề xuất để thử**, không phải lời người dùng hoặc nội dung sản phẩm đã được duyệt.

Một số nguyên tắc phải giữ:

- Không hiện “Đã nhận” chỉ vì người chơi đã bấm nút hoặc vì hết thời gian chờ mô phỏng.
- Không hiện “Chưa nhận” chỉ vì tra cứu lỗi hoặc danh sách chưa tải xong.
- Phân biệt “kiểm tra lại kết quả” với “nhận một phần thưởng mới”.
- Nếu dùng kết quả đã xác nhận được lưu từ trước, phải thể hiện đúng đó là lần nhận Q01 của M01; không biến nó thành một lần cộng mới.
- Không tự bịa tổng số dư ví. Dữ kiện chỉ cho biết giá trị Q01 là 100 vàng, không cho biết số dư trước đó.
- Nút đổi sang màu xám hoặc vòng xoay chỉ là tín hiệu giao diện; chúng không tự bảo đảm hệ thống không cấp trùng.

Mô hình trạng thái tối thiểu đặt cạnh các frame cần giữ cả đường gửi lại và đường tra cứu:

```mermaid
flowchart TD
    E["Đủ điều kiện Q01 trong M01"] -->|Gửi yêu cầu| P["Đang xử lý"]
    P -->|Có xác nhận đã cấp| C["Đã nhận Q01: +100 vàng"]
    P -->|Mất phản hồi| U["Chưa xác minh được"]
    U -->|Kiểm tra trạng thái| V{"Kết quả xác minh?"}
    V -->|Đã cấp| C
    V -->|Chưa cấp và còn đủ điều kiện| N["Cho gửi lại cùng quyền nhận"]
    N --> P
    V -->|Chưa tra cứu được| U
    U -->|Rời ứng dụng rồi mở lại| R["Tra cứu Q01 của M01"]
    R -->|Có xác nhận| H["Xem lần nhận đã có"]
    R -->|Tra cứu lỗi| X["Chưa tải được, không kết luận chưa nhận"]
    X -->|Thử tải lại| R
    X -->|Quay về| U
    C -->|Xem lại| H
    C -->|Chơi tiếp| G["Trận tiếp theo"]
    U -->|Chơi tiếp, giữ lối tra cứu| G
```

Sơ đồ này mô tả hợp đồng sản phẩm. Nó chưa chứng minh hệ thống phía máy chủ, lưu trữ hoặc khôi phục ứng dụng đã đáp ứng hợp đồng.

## 4. Thiết kế hai luồng để trả lời hai nhu cầu khác nhau

### Luồng 1: Xác nhận ngay trong màn chơi

Mục tiêu là xem người chơi có phân biệt được đang chờ, chưa xác minh và đã nhận hay không, đồng thời không buộc họ đóng một hộp thoại để vào trận kế tiếp.

1. Người chơi thấy phần thưởng Q01 trên màn chơi.
2. Bấm “Nhận thưởng”, giao diện chuyển sang trạng thái đang kiểm tra.
3. Kịch bản làm mất phản hồi. Giao diện chuyển sang “Chưa xác minh được”, không trả nút về trạng thái nhận mới như chưa có gì xảy ra.
4. Người chơi có thể kiểm tra trạng thái hoặc tiếp tục chơi. Ghi lựa chọn thực tế, không ép họ kiểm tra ngay.
5. Trong nhánh đã được cấp, khi có kết quả xác minh, màn chơi hiện “Đã nhận Q01 · +100 vàng”.
6. Liên kết xem lại vẫn còn sau khi thông báo ngắn đã qua. Người chơi có thể vào trận kế tiếp mà không phải đóng hộp thoại thành công.

### Luồng 2: Tra cứu lại sau gián đoạn

Mục tiêu là xem người chơi có tìm được lần nhận gần nhất sau khi rời ứng dụng và hiểu đúng kết quả tra cứu không.

1. Kịch bản bắt đầu ở màn mở lại ứng dụng sau một lần nhận chưa rõ kết quả.
2. Có lối vào “Lần nhận gần nhất” hoặc một nhãn tương đương cần thử.
3. Trong lúc tải, hiển thị trạng thái đang kiểm tra thay vì danh sách trống mang nghĩa chưa nhận.
4. Khi có kết quả xác nhận, mục chi tiết thể hiện Q01, mùa M01 và +100 vàng. Nhãn “Đã nhận” cần đi cùng phần thưởng cụ thể.
5. Nếu tải lỗi, thông báo chưa tải được và cho thử lại. Không kết luận vàng bị mất hay cho phép nhận một Q01 mới chỉ vì lịch sử chưa hiện.
6. Có đường quay lại màn chơi, không đưa người chơi vào một ngõ cụt.

Điểm thử quan trọng là **khả năng tìm thấy và diễn giải kết quả**, không chỉ số lượt bấm. Một người mở được lịch sử nhưng vẫn nghĩ “bấm kiểm tra sẽ được thêm 100 vàng” chưa hiểu đúng luồng.

## 5. Dựng file Figma vừa đủ để thử

### 5.1. Chọn độ chi tiết

Dùng nguyên mẫu mức chi tiết trung bình: chữ đủ thật để đọc, bố cục đủ gần màn chơi, nút có tên rõ. Không cần minh họa toàn bộ trò chơi hoặc làm hoạt ảnh trao thưởng cầu kỳ. Làm nổi bật thông tin có ảnh hưởng đến quyết định: Q01, M01, 100 vàng, trạng thái, hành động tiếp theo và lối xem lại.

Đặt tên bản thiết kế, chẳng hạn `Q01-M01-v0.1`. Ghi rõ đây là nguyên mẫu và liệt kê giới hạn: mạng, cấp vàng, khởi động lại và lịch sử đều được mô phỏng. Số phiên bản là quy ước quản lý bài thực hành, không phải phiên bản sản phẩm đã phát hành.

### 5.2. Lập danh mục frame trước khi nối

| Tên frame gợi ý | Nội dung bắt buộc | Vai trò trong phiên thử |
|---|---|---|
| `F0_Play_Eligible` | Q01, 100 vàng, “Nhận thưởng” | Bắt đầu luồng xác nhận tại chỗ |
| `F1_Play_Pending` | Đang kiểm tra, không còn lời mời nhận mới | Mốc trước khi mất phản hồi |
| `F2_Play_Unknown` | Chưa xác minh, “Kiểm tra trạng thái”, đường tiếp tục chơi | Quan sát hành động đầu tiên |
| `F3_Play_Confirmed` | Đã nhận Q01 của M01, +100 vàng, đường xem lại | Kiểm tra cách hiểu thành công |
| `F4_Next_Match` | Trận tiếp theo ở mức minh họa | Chứng minh đường tiếp tục không bị chặn |
| `R0_Reopen_Unknown` | Màn mở lại, trạng thái chưa xác minh, lối xem lần nhận gần nhất | Bắt đầu luồng tra cứu |
| `H0_History_Loading` | Đang tải kết quả Q01 | Tránh diễn giải tải chậm thành chưa nhận |
| `H1_History_Confirmed` | Q01, M01, +100 vàng, đã nhận, đường quay lại | Bằng chứng có thể tìm lại |
| `H2_History_Unavailable` | Chưa tải được, thử tải lại, quay về | Nhánh lỗi tra cứu |
| `F5_Verified_NotGranted` | Kết quả đã xác minh chưa cấp, còn đủ điều kiện | Nhánh bổ sung cho điều kiện gửi lại |

Không cần hiển thị tên kỹ thuật của frame cho người thử. Không tạo một vùng bấm phủ cả màn hình để mọi cú chạm đều thành công; cách đó che mất việc họ không tìm thấy nút.

### 5.3. Tạo điểm bắt đầu và kết nối

Trong Figma, một flow là nhóm frame được nối với nhau; có thể tạo nhiều flow trong cùng trang. Chọn top-level frame, mở tab **Prototype**, thêm **Flow starting point** và đặt tên dễ phân biệt. Với bài này, tạo điểm bắt đầu tại `F0_Play_Eligible` và `R0_Reopen_Unknown`. Xem hướng dẫn chính thức [Create and manage prototype flows](https://help.figma.com/hc/en-us/articles/360039823894-Create-and-manage-prototype-flows).

Mỗi kết nối cần xác định vùng bấm, điều kiện kích hoạt và hành động. Trong tab **Prototype**, chọn nút, kéo kết nối đến frame đích rồi đặt trigger và action trong **Interaction details**. Ví dụ: “Nhận thưởng” dùng **On tap/On click → Navigate to → F1_Play_Pending**. Quy trình nối được mô tả trong [Connect your prototype](https://help.figma.com/hc/en-us/articles/360040315773-Connect-your-prototype).

Bảng nối mẫu để người học tự dựng:

| Điểm đi | Kích hoạt mô phỏng | Điểm đến | Ý nghĩa sản phẩm |
|---|---|---|---|
| F0: Nhận thưởng | Chạm/bấm | F1 | Đã gửi yêu cầu |
| F1: trạng thái chờ | Sau khoảng chờ mô phỏng đã định | F2 | Mất phản hồi, chưa xác minh |
| F2: Kiểm tra trạng thái | Chạm/bấm | F3 trong kịch bản đã cấp | Lấy lại kết quả của cùng quyền nhận |
| F2: Trận tiếp theo | Chạm/bấm | F4 | Không ép đóng hộp thoại |
| F3: Trận tiếp theo | Chạm/bấm | F4 | Tiếp tục sau khi đã biết kết quả |
| F3: Xem lần nhận gần nhất | Chạm/bấm | H1 | Đọc lại xác nhận đã có |
| R0: Lần nhận gần nhất | Chạm/bấm | H0 | Bắt đầu tra cứu sau mở lại |
| H0: trạng thái tải | Theo kịch bản đã chọn trước phiên | H1 hoặc H2 | Có kết quả hoặc chưa tải được |
| H2: Thử tải lại | Chạm/bấm | H0 của nhánh đã cấu hình | Tra cứu lại, không cấp thêm |
| H1/H2: Quay lại | Chạm/bấm | R0 hoặc màn gốc tương ứng | Không mất đường về |

Figma có trigger **After delay** để thực hiện tương tác sau một khoảng chờ. Có thể dùng nó để mô phỏng việc chờ rồi mất phản hồi; tham khảo [Prototype triggers](https://help.figma.com/hc/en-us/articles/360040035834-Prototype-triggers). Khoảng chờ được đặt trong bài là tham số của buổi thử, không phải độ trễ mạng đo được hay cam kết thời gian phản hồi sản phẩm.

Không gán hai kết quả mâu thuẫn cho cùng một lượt chạy rồi hy vọng công cụ tự chọn đúng. Tạo các nhánh hoặc bản sao frame được đặt tên rõ cho kịch bản đã cấp, chưa cấp và tra cứu lỗi. Người điều phối chọn nhánh trước khi bắt đầu, ghi vào phiếu phiên thử và không đổi giữa chừng để giúp người thử vượt qua.

Nếu hai luồng dùng chung một frame lịch sử, kiểm tra nút quay lại có trở về đúng nơi xuất phát. Với bài tập đơn giản, có thể dùng hai bản sao cùng nội dung nhưng kết nối quay lại khác nhau. Đây là lựa chọn dựng nguyên mẫu để tránh lỗi điều hướng, không phải yêu cầu đội phát triển nhân đôi màn hình.

### 5.4. Đừng biến thao tác mô phỏng thành bằng chứng kỹ thuật

- Chuyển đến frame “Đã nhận” không có nghĩa đã có bút toán cộng vàng.
- Chạy lại nguyên mẫu từ điểm bắt đầu không tương đương khôi phục trạng thái sau khi tiến trình ứng dụng bị đóng.
- Chờ bằng After delay không mô phỏng đầy đủ mất kết nối, yêu cầu gửi lại hoặc phản hồi đến muộn.
- Một nút không có kết nối có thể là thiếu sót của bản dựng, không phải người dùng đã chọn sai.

Trước khi mời người thử, tự đi qua các đường bấm đã định để chắc rằng nguyên mẫu dùng được cho buổi thử. Đây là kiểm tra công cụ thử, chưa phải kết luận chất lượng của giải pháp.

## 6. Tổ chức phiên thử không dẫn dắt

### Chuẩn bị

Dùng mã phiên riêng như `T01`, `T02` cho người thử mới. Không tự gán họ thành PV01–PV05 và không nối họ với P01. Hồ sơ phỏng vấn giúp đặt câu hỏi, nhưng không chứng minh những người đó đã tham gia phiên thử này.

Mỗi phiên cần ghi: mã phiên, phiên bản nguyên mẫu, tên luồng, nhánh kết quả đã cấu hình, thiết bị chạy nguyên mẫu, thứ tự thực hiện, người điều phối và người ghi chép. Nếu có ghi hình hoặc ghi âm, phải có sự đồng ý phù hợp và chỉ giữ phần cần thiết cho nghiên cứu; không đưa bản ghi chứa danh tính vào đầu vào AI.

Chạy cả hai luồng trên cùng một người có thể tạo hiệu ứng học: sau khi thấy lịch sử ở lượt đầu, họ sẽ tìm nhanh hơn ở lượt sau. Có thể đổi thứ tự giữa các phiên và ghi lại thứ tự đó. Việc đổi thứ tự không tự biến một mẫu định tính nhỏ thành thử nghiệm thống kê.

### Kịch bản giao nhiệm vụ

**Mở đầu:** “Đây là bản mô phỏng. Một số phần của trò chơi chưa hoạt động. Chúng tôi đang kiểm tra thiết kế, không kiểm tra bạn. Bạn có thể nói điều bạn đang nghĩ khi thao tác.”

**Nhiệm vụ 1:** “Bạn vừa đủ điều kiện nhận Q01 và muốn tiếp tục chơi. Hãy làm như bạn thường làm.”

Sau khi người thử bấm nhận, cho nguyên mẫu đi đến trạng thái mất phản hồi. Không nói “Hãy nhấn Kiểm tra trạng thái”. Quan sát hành động đầu tiên sau khi F2 xuất hiện.

**Nhiệm vụ 2:** “Bạn đã rời ứng dụng sau lúc kết quả nhận Q01 chưa rõ. Giờ bạn mở lại và muốn biết chuyện gì đã xảy ra với phần thưởng đó.”

Người điều phối mở điểm bắt đầu của luồng 2. Nói rõ trong báo cáo đây là mô phỏng mở lại ứng dụng, không phải một phép thử khôi phục tiến trình thật.

### Câu hỏi sau hành động đầu tiên

- “Theo bạn, Q01 đang ở trạng thái nào?”
- “Điều gì trên màn hình khiến bạn nghĩ như vậy?”
- “Bạn nghĩ chuyện gì sẽ xảy ra nếu chọn nút đó?”
- “Nếu rời màn hình bây giờ, bạn sẽ làm gì khi muốn kiểm tra lại?”
- “Bạn dựa vào đâu để biết 100 vàng này thuộc lần nhận nào?”

Không hỏi “Bạn thấy thông báo đã rõ chưa?” hoặc “Bạn có thích cách xác nhận mới không?” rồi dùng câu trả lời làm bằng chứng hiểu đúng. Câu hỏi về trạng thái và hành động tiếp theo cho bằng chứng cụ thể hơn.

Nếu phải giúp, ghi chính xác lúc và cách giúp. Tách kết quả **tự hoàn thành**, **hoàn thành sau hỗ trợ**, **không hoàn thành** và **bị chặn bởi nguyên mẫu**. Đừng âm thầm tính tất cả thành tự hoàn thành.

## 7. Ghi điểm hiểu sai theo cấu trúc có thể đối chiếu

Một ghi chép tốt phân biệt bốn lớp:

1. **Quan sát:** người thử đã làm gì, trên frame nào.
2. **Lời nói:** câu họ thực sự nói; không diễn đạt lại rồi đặt trong ngoặc kép.
3. **Nhận định:** nhóm nghĩ hành vi đó có nghĩa gì, còn cách giải thích nào khác.
4. **Quyết định:** sẽ sửa gì và cần thử lại điều gì.

Dùng bảng sau cho dữ liệu phiên thử thực tế:

| Trường | Nội dung cần ghi |
|---|---|
| Mã phiên, phiên bản | Ghi mã phiên và phiên bản thực tế; ví dụ quy ước: T01, Q01-M01-v0.1 |
| Luồng và nhánh | Xác nhận tại chỗ/tra cứu; đã cấp/chưa cấp/không tải được |
| Frame, mốc quan sát | Màn hình lúc mất phản hồi; thời điểm tương đối trong phiên nếu có |
| Hành động đầu tiên | Bấm nút nào, rời màn hình, chờ, tìm lịch sử hoặc không hành động |
| Lời nói nguyên văn | Chỉ ghi khi thực sự nghe được; nếu không có thì ghi “Không có phát biểu” |
| Cách hiểu được kiểm tra | Người thử nghĩ đã nhận, chưa nhận hay chưa xác minh? Dựa vào câu trả lời nào? |
| Hỗ trợ của người điều phối | Không có, hoặc câu gợi ý/hành động hỗ trợ cụ thể |
| Vướng mắc nguyên mẫu | Nút chưa nối, frame sai, trễ mô phỏng hoặc không có |
| Nhận định và độ chắc chắn | Điểm hiểu sai giả định; bằng chứng còn thiếu |
| Đề xuất sửa và kiểm chứng lại | Frame/nội dung cần đổi; điều cần quan sát ở vòng sau |

Ví dụ phân tích dưới đây **chỉ là giả định minh họa, không phải kết quả đã thu**:

- Quan sát giả định: người thử bấm “Kiểm tra trạng thái” hai lần ở F2.
- Chưa thể kết luận: họ tưởng sẽ nhận hai phần thưởng. Hai lần bấm cũng có thể do không thấy phản hồi của lần bấm đầu.
- Cần hỏi sau hành động: họ mong đợi điều gì ở lần bấm thứ hai? Ghi câu trả lời thật.
- Nếu câu trả lời cho thấy họ nghĩ đây là lần nhận mới, xem lại tên nút và thông điệp Q01 chỉ được nhận một lần. Nếu họ chỉ không thấy nút đang phản hồi, xem lại trạng thái xử lý.

Tương tự, “không bấm gì” có thể là đang đọc, đã hiểu có thể chờ, đang bối rối hoặc gặp rào cản tiếp cận. Không gán động cơ chỉ từ một hành động.

Có thể mã hóa điểm hiểu sai để nhóm dễ rà soát:

| Mã gợi ý | Điểm cần kiểm tra | Dấu hiệu không đủ để tự kết luận |
|---|---|---|
| HS-01 | Hiểu “chưa xác minh” thành “chưa được cấp” | Chỉ thấy người thử chạm lại |
| HS-02 | Hiểu “kiểm tra” thành “nhận thêm” | Chỉ đếm số lần bấm |
| HS-03 | Không tìm thấy lần nhận gần nhất | Chỉ thấy họ rời màn chơi |
| HS-04 | Nghĩ lỗi tải lịch sử nghĩa là mất vàng | Chỉ thấy lịch sử không tải |
| HS-05 | Không nhận biết trạng thái đổi qua trình đọc màn hình | Chỉ thấy văn bản đổi bằng mắt |

Các mã này là quy ước ghi chép của bài, không phải chẩn đoán tự động của Figma.

## 8. Chuyển quan sát thành điều kiện chấp nhận

Điều kiện chấp nhận mô tả hành vi phải có trong sản phẩm, gồm cả các nhánh mà nguyên mẫu chỉ mô phỏng. Không dừng ở “hiện thông báo đẹp” hoặc “phản hồi nhanh hơn”.

### AC-01: Không cấp thêm khi nhấn lại sau mất phản hồi

- **Cho trước:** Q01 của M01 đã được cấp 100 vàng cho tài khoản đủ điều kiện, nhưng giao diện chưa nhận được xác nhận.
- **Khi:** người chơi nhấn kiểm tra hoặc gửi lại thao tác nhận cùng Q01.
- **Thì:** hệ thống trả về kết quả của quyền nhận đã có, không tạo một lần cấp Q01 thứ hai; giao diện thể hiện đã nhận +100 vàng, không trình bày như vừa nhận thêm 100 vàng ở mỗi lần kiểm tra.
- **Cách kiểm chứng:** nguyên mẫu kiểm tra cách hiểu của người chơi; kiểm thử tích hợp và đối chiếu bút toán kiểm tra số lần cấp thực tế. Không dùng số lần chuyển frame để xác nhận điều này.

### AC-02: Không khẳng định sai khi vẫn chưa có kết quả

- **Cho trước:** phản hồi bị mất và chưa có kết quả xác minh đáng tin cậy.
- **Khi:** hết khoảng chờ hoặc tra cứu tiếp tục lỗi.
- **Thì:** giao diện vẫn thể hiện chưa xác minh, có đường kiểm tra lại và không nói đã nhận hay chắc chắn thất bại. Nếu xác minh được chưa cấp và còn đủ điều kiện, việc gửi lại vẫn thuộc cùng quyền nhận Q01 của M01.

### AC-03: Giữ khả năng tra cứu khi thoát ứng dụng

- **Cho trước:** người chơi thoát ứng dụng trong lúc chưa rõ kết quả.
- **Khi:** mở lại và có thể tra cứu được kết quả.
- **Thì:** ứng dụng lấy đúng trạng thái Q01 của M01, cho xem lại lần nhận đã xác nhận và không biến việc mở lại thành một quyền nhận mới.
- **Nhánh lỗi:** nếu chưa tra cứu được, hiển thị chưa xác minh hoặc chưa tải được. Không dùng trang trống làm bằng chứng chưa nhận.

### AC-04: Xác nhận không chặn hành trình chơi tiếp

- **Cho trước:** đã có kết quả xác nhận nhận Q01.
- **Khi:** người chơi muốn vào trận tiếp theo.
- **Thì:** có thể tiếp tục mà không phải đóng hộp thoại thành công bắt buộc. Thông tin Q01 và +100 vàng vẫn có nơi xem lại.

### AC-05: Thông báo chuyển trạng thái bằng trình đọc màn hình

- **Cho trước:** người chơi đang ở màn nhận Q01, ứng dụng ở tiền cảnh và trình đọc màn hình đang bật.
- **Khi:** trạng thái chuyển từ đang kiểm tra sang đã xác nhận hoặc chưa xác minh được.
- **Thì:** người chơi nhận biết được kết quả bằng thông báo trạng thái phù hợp, không phải đoán từ màu nút, hoạt ảnh hoặc việc giao diện im lặng. Nội dung nêu rõ Q01 và kết quả; trường hợp thành công nêu +100 vàng. Lặp cùng một kết quả không được tạo chuỗi thông báo cộng thưởng mới gây hiểu sai.
- **Thêm điều kiện:** không kéo tiêu điểm khỏi thao tác đang làm một cách không cần thiết; sau khi thông báo qua đi, người chơi vẫn tìm và đọc lại được trạng thái cùng các nút tiếp theo. Khi quay lại ứng dụng, trạng thái được khôi phục phải có thể tiếp cận và được thử lại trên ứng dụng.

### AC-06: Tra cứu có thể thực hiện mà không nhìn màn hình

- **Cho trước:** người chơi mở lại ứng dụng và dùng trình đọc màn hình.
- **Khi:** di chuyển qua các điều khiển để tìm lần nhận gần nhất.
- **Thì:** có thể nhận biết và kích hoạt lối vào, đọc Q01, M01, giá trị, trạng thái và quay lại; không bị mắc ở một điều khiển không có nhãn hoặc một màn hình không có đường ra.

Nhóm phải duyệt yêu cầu cấp thưởng đúng và khả năng tiếp cận như điều kiện bắt buộc, không đổi chúng lấy một nguyên mẫu được đánh giá đẹp hơn. Yêu cầu về thời gian phản hồi sản phẩm cần có định nghĩa và dữ liệu riêng; bài này chưa cung cấp một cam kết số giây để tự điền vào PRD.

## 9. Kiểm tra khả năng tiếp cận: hai lớp bằng chứng khác nhau

### Trên nguyên mẫu Figma

Không nên khẳng định Figma hoàn toàn không hỗ trợ trình đọc màn hình. Tài liệu chính thức cho biết accessible prototypes có chế độ hỗ trợ trình đọc màn hình trên trình duyệt máy tính và ứng dụng Figma desktop; chế độ này không hoạt động cho prototype trên mobile hoặc mobile web. Các trình đọc được liệt kê gồm VoiceOver trên Mac, JAWS và NVDA trên Windows. Xem [Accessible prototypes in Figma](https://help.figma.com/hc/en-us/articles/7810391964695-Accessible-prototypes-in-Figma).

Có thể dùng lớp thử này để rà sớm nội dung và đường điều hướng trên môi trường được hỗ trợ, nhưng phải ghi rõ đang thử bản mô phỏng trên máy tính. Nếu nguyên mẫu hoặc môi trường không cho hoàn thành một kiểm tra, ghi “Chưa kiểm chứng”, không ghi người thử thất bại và cũng không ghi sản phẩm đã đạt.

### Trên bản ứng dụng thực tế

Việc Figma đọc được chữ không chứng minh ứng dụng sẽ công bố thay đổi trạng thái đúng. Đội phát triển vẫn phải kiểm tra trên bản ứng dụng chạy thật với trình đọc màn hình của nền tảng mục tiêu. Chẳng hạn, trên Android có thể dùng TalkBack để kiểm tra phản hồi bằng lời, đường đi qua các điều khiển và khả năng hoàn thành luồng. Tài liệu [Test your app’s accessibility](https://developer.android.com/guide/topics/ui/accessibility/testing) nhấn mạnh việc thử thủ công với dịch vụ tiếp cận và lấy phản hồi người dùng.

Phiếu kiểm thử ứng dụng nên có các trường:

| Trường | Điều cần lưu |
|---|---|
| Môi trường | Thiết bị, phiên bản hệ điều hành, phiên bản bản dựng ứng dụng và trình đọc màn hình |
| Kịch bản | Mất phản hồi khi đã cấp; chưa xác minh được; thoát/mở lại; tra cứu lỗi |
| Trạng thái đầu và điều kiện thử | Quyền nhận Q01, M01; kết quả hệ thống được kiểm soát trong dữ liệu thử |
| Tiêu điểm trước/sau cập nhật | Đang ở đâu, có bị chuyển ngoài ý muốn không |
| Nội dung thực sự được đọc | Ghi nội dung nghe được hoặc tham chiếu bằng chứng được phép lưu |
| Khả năng thực hiện | Tìm, kích hoạt, đọc lại trạng thái, chơi tiếp và quay về |
| Kết quả | Đạt, không đạt hoặc chưa kiểm chứng; bước tái hiện và người phụ trách |

Trong lần thử trạng thái tự đổi, không yêu cầu người thử liên tục dò lại màn hình để che việc ứng dụng không phát thông báo. Thử cả lúc đang ở màn nhận và lúc quay lại sau gián đoạn. Không suy ra việc phát thông báo trong tiền cảnh bảo đảm hệ điều hành sẽ đọc thông báo khi ứng dụng ở nền.

Nếu chỉ có nguyên mẫu, kết luận đúng là: “Đã thử cách hiểu và điều hướng trên nguyên mẫu; thông báo trạng thái trên ứng dụng chưa được xác minh”. Không đổi câu đó thành “Đã đạt khả năng tiếp cận”.

## 10. Tổng hợp phát hiện để ra quyết định sửa

Sau mỗi vòng thử, nhóm phát hiện theo vấn đề mà người chơi gặp, không nhóm đơn thuần theo tên màn hình.

| Loại phát hiện | Quyết định phù hợp | Cần kiểm chứng tiếp |
|---|---|---|
| Nút chờ vẫn bị hiểu là quyền nhận mới | Đổi nội dung, phân biệt trạng thái và hành động kiểm tra | Người thử mới có diễn giải đúng không |
| Không tìm thấy lần nhận gần nhất | Sửa vị trí hoặc nhãn lối vào | Có tự tìm được sau khi mở lại không |
| Hộp thoại cản vào trận kế tiếp | Thử xác nhận ngay trong màn, giữ lối xem lại | Có hiểu kết quả mà không bị chặn không |
| Cú bấm không phản hồi vì thiếu kết nối Figma | Sửa bản dựng, đánh dấu phiên bị ảnh hưởng | Chạy lại nhiệm vụ, không quy thành lỗi người dùng |
| Ứng dụng không đọc trạng thái cuối | Chặn nghiệm thu yêu cầu tiếp cận, giao xử lý và thử lại | Xác minh trên bản dựng ứng dụng mới |
| Dữ liệu kỹ thuật cho thấy sai số lần cấp | Điều tra cấp thưởng trong môi trường thử | Kiểm tra hệ thống, không chỉ sửa nội dung thông báo |

Nếu báo cáo số phiên hiểu đúng, luôn nêu mẫu số và quy ước: đúng theo câu trả lời nào, có được giúp không, trên phiên bản nào. Tách số phiên bị chặn bởi nguyên mẫu. Không lấy năm câu phỏng vấn ban đầu làm mẫu số cho kết quả phiên thử mới và không tuyên bố tỷ lệ đại diện toàn bộ người chơi.

Giữ bảng truy vết ngắn:

```text
Bằng chứng gốc → Câu hỏi cần thử → Luồng/frame
→ Quan sát phiên thử → Điểm hiểu sai
→ Thay đổi được đề nghị → Điều kiện chấp nhận → Việc phải kiểm chứng trên ứng dụng
```

Ví dụ về hướng truy vết, chưa phải kết quả: PV05 → người chơi có biết trạng thái cuối không? → F1/F2/F3 và luồng mở lại → cần ghi quan sát khi thử → AC-05/AC-06 → kiểm thử trên ứng dụng với trình đọc màn hình.

## 11. Sản phẩm mẫu: gói thiết kế Q01-M01-v0.1 để dựng và kiểm chứng

**Bối cảnh và đầu vào:** Hành Trình Sao cần thử cách xác nhận Q01 trong M01, một lần nhận 100 vàng cho mỗi tài khoản đủ điều kiện. PV01 gợi ra rủi ro hiểu nút còn sáng là chưa nhận; PV02/PV03 đặt ra nhu cầu vừa thấy kết quả vừa chơi tiếp; PV04 cần tra cứu; PV05 cần nhận biết trạng thái bằng trình đọc màn hình. Chưa có kết quả thử nguyên mẫu hay bản dựng ứng dụng trong hồ sơ.

**Đầu ra mẫu** là hợp đồng luồng dưới đây, dùng cùng danh mục frame ở mục 5 và AC-01–AC-06 ở mục 8. Đây là thiết kế bằng văn bản hoàn chỉnh cho phạm vi thử, không phải tuyên bố đã tạo file Figma, đã chạy nghiên cứu hoặc đã nghiệm thu ứng dụng. Các mã S1–S3 chỉ là nhánh mô phỏng do người điều phối chọn; không phải các nhóm thử nghiệm ra mắt.

| Nhánh, điều kiện đầu | Đường đi và nội dung phải có | Kết thúc, điều cần quan sát | Đối chiếu nghiệm thu |
|---|---|---|---|
| S1: Đã cấp, mất phản hồi | F0 → F1 → F2. F2 nói “Chưa xác minh được kết quả Q01”, có “Kiểm tra trạng thái” và “Trận tiếp theo”. Khi kiểm tra, chuyển qua trạng thái đang kiểm tra rồi F3 với “Đã nhận Q01 · +100 vàng” | Người chơi tự chọn kiểm tra hoặc chơi tiếp; ghi hành động đầu tiên trước khi hỏi. Từ F3 vào F4 không có hộp thoại bắt buộc; F3 → H1 cho xem lại | AC-01, AC-02, AC-04; số lần cấp thật chỉ kiểm chứng ở hệ thống |
| S1, phần tra cứu sau gián đoạn | Bắt đầu riêng R0 → H0 → H1. H1 ghi Q01, M01, +100 vàng, “Đã nhận”; nút quay về đúng R0 | Người thử tự tìm lối vào, giải thích được đây là lần nhận đã có, không phải phần thưởng mới | AC-03, AC-06; Figma chỉ mô phỏng mở lại |
| S2: Chưa tra cứu được | F2 kiểm tra qua trạng thái chờ rồi vẫn F2; R0 → H0 → H2. H2 nói “Chưa tải được lần nhận gần nhất”, có “Thử tải lại” và “Quay lại” | Thử tải lại về H0 rồi H2 nếu nhánh vẫn lỗi; quay lại R0 hoặc tiếp tục chơi. Không có thông điệp chưa nhận, mất vàng hay cấp mới | AC-02, AC-03; nhánh lỗi là chưa có kết quả chứ không phải chưa cấp |
| S3: Xác minh được chưa cấp và còn đủ điều kiện | Từ F2, kiểm tra xong đến F5. F5 nói “Q01 chưa được nhận”, cho gửi lại cùng quyền nhận. Kịch bản gửi lại dùng bản frame chờ riêng; khi có xác nhận mới đến F3 | Đường gửi lại không tạo quyền nhận thứ hai. Nếu gửi lại tiếp tục mất phản hồi thì về F2, không tự báo thành công | AC-01, AC-02; đội phát triển xác minh quyền nhận và bút toán |

Trong file Figma, tạo các bản sao frame chờ/tra cứu cho từng nhánh nếu cần, ví dụ `H0_S1` và `H0_S2`. Kết quả đến từ kết nối đã cấu hình trước, không phải Figma tự biết máy chủ đã cấp hay chưa. Ghi tên nhánh và thời gian chờ mô phỏng trong phiếu phiên; không chọn nhánh theo hành vi người thử giữa phiên.

**Kịch bản chạy mẫu đầu-cuối:** Người điều phối chọn S1, mở F0 và giao nhiệm vụ “Bạn vừa đủ điều kiện nhận Q01 và muốn tiếp tục chơi. Hãy làm như bạn thường làm.” Sau F2, ghi hành động đầu tiên và câu trả lời thật cho “Theo bạn, Q01 đang ở trạng thái nào?”. Cho người thử hoàn thành hoặc rời luồng theo lựa chọn của họ. Sau đó mở điểm R0 cho nhiệm vụ tra cứu sau gián đoạn và ghi rõ thứ tự hai nhiệm vụ để nhận biết hiệu ứng học. Trước phiên khác, chạy thử riêng S2 và S3 để chắc rằng không có nút cụt. Đây là trình tự đề xuất, không phải nhật ký một phiên đã xảy ra.

Phiếu kết quả ban đầu để **“Chưa chạy”**; không điền lời nói giả vào ô dữ liệu thật. Quy tắc đánh giá được chốt trước: chỉ ghi **hiểu đúng trạng thái chưa xác minh** nếu câu trả lời cho thấy người thử chưa kết luận đã nhận/chưa nhận khi thiếu kết quả; chỉ ghi **tự tra cứu được** nếu họ tìm và đọc được đúng Q01/M01 mà không được chỉ nút. Báo riêng số phiên hoàn thành sau hỗ trợ và bị chặn bởi nguyên mẫu, không loại chúng âm thầm khỏi báo cáo. Không có ngưỡng tỷ lệ đạt hay cam kết thời gian phản hồi tự đặt trong dữ kiện này.

**Bốn lựa chọn thiết kế và lý do:**

1. Giữ “chưa xác minh” riêng với “chưa cấp” để không biến mất phản hồi thành lời mời nhận mới; đây là vấn đề PV01 giúp đặt câu hỏi, chưa phải bằng chứng hệ thống sai.
2. Xác nhận trong màn kèm lối xem lại đáp ứng đồng thời PV02 và PV03; không diễn giải nhu cầu xem vàng thành yêu cầu hộp thoại bắt buộc.
3. Giữ Q01 và M01 trên xác nhận/lịch sử để phân biệt kết quả cũ với lần cấp mới; không tự điền tổng số dư khi chưa có dữ liệu.
4. Đưa AC-05/AC-06 vào điều kiện bắt buộc ngay từ thiết kế vì PV05 chỉ ra một rào cản; phép thử desktop và phép thử trên ứng dụng có hồ sơ riêng.

**Bàn giao mẫu cần duyệt:** Bản thiết kế `Q01-M01-v0.1`; phạm vi hai luồng và S1–S3; câu hỏi mở là người chơi có hiểu đúng “kiểm tra” và có tự tìm được lịch sử không; thay đổi đề nghị là bỏ hộp thoại thành công bắt buộc, phân biệt trạng thái và giữ đường tra cứu. Product Manager duyệt phạm vi, người nghiên cứu thực hiện phiên thử, đội phát triển/kiểm thử xác minh cấp thưởng và tiếp cận trên ứng dụng. Nếu dùng chỉ số đánh giá kết quả, người phụ trách phân tích phải duyệt định nghĩa trước. Tình trạng hiện tại của thử người dùng và kiểm thử ứng dụng đều là **chưa thực hiện**, không phải đã đạt.

## 12. Bàn giao để đội phát triển hiểu cả điều đã biết và điều chưa biết

Một gói bàn giao đủ dùng cần chỉ rõ:

- Phiên bản và điểm bắt đầu của từng luồng, kèm nhánh mô phỏng đang dùng.
- Bảng trạng thái, câu chữ đề xuất và các điều kiện chuyển trạng thái.
- Bằng chứng PV liên quan, quan sát phiên thử nếu có và lý do chọn thay đổi.
- Điều kiện chấp nhận cho nhấn lại, mở lại, xem lịch sử và tiếp cận.
- Giới hạn của nguyên mẫu và những kiểm tra hệ thống/ứng dụng còn phải làm.
- Người duyệt, phần được duyệt, phần đang chờ và lý do thay đổi giữa các phiên bản.

Product Manager duyệt phạm vi và cách xử lý các ngoại lệ. Người phụ trách phân tích xác nhận định nghĩa phép đo nếu dùng chỉ số để đánh giá kết quả. Người kiểm thử cùng đội phát triển xác nhận phần cấp thưởng và thông báo trạng thái trên bản ứng dụng. Bản thân người dựng Figma không thể thay thế các bước xác nhận này bằng việc đánh dấu mọi frame đã có kết nối.

Giá trị của nguyên mẫu nằm ở việc phát hiện sớm người chơi hiểu sai điều gì và giúp nhóm đưa ra quyết định có căn cứ. Một bản dựng đơn giản, có trạng thái trung thực và quan sát rõ ràng hữu ích hơn một màn chúc mừng trơn tru nhưng che khuất các trường hợp gián đoạn.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Mất phản hồi → trả nút về “Nhận thưởng”, ghi “Chưa nhận” | Đồng nhất điều giao diện biết với sự thật hệ thống; người chơi có thể tưởng mỗi lần bấm là quyền mới | Mất phản hồi → “Chưa xác minh”; chỉ hiện chưa nhận khi có kết quả xác minh chưa cấp và còn đủ điều kiện |
| Chuyển sang frame F3 rồi đánh dấu “không cấp trùng: đạt” | Lấy mô phỏng làm kiểm thử máy chủ; bỏ lọt lỗi cấp thưởng | Tách biên bản: Figma kiểm tra cách hiểu; kiểm thử tích hợp và đối chiếu bút toán kiểm tra một lần cấp Q01 |
| Mọi trạng thái thành công đều bật hộp thoại phải đóng | Chỉ đọc PV02 và bỏ PV03; cản người muốn chơi trận tiếp theo | Thử xác nhận trong màn với lối xem lại; quan sát cả cách hiểu và đường chơi tiếp |
| Ghi “người thử nghĩ được thêm vàng” chỉ vì họ bấm kiểm tra hai lần | Gán động cơ từ hành động, không có lời giải thích; nhóm có thể sửa sai vấn đề | Ghi riêng hai lần bấm, hỏi kỳ vọng sau hành động; phân biệt thiếu phản hồi với hiểu sai ý nghĩa nút |
| H2 không có kết nối “Quay lại”, nhưng báo người thử không hoàn thành vì khó dùng | Thiếu kiểm tra công cụ thử; trộn lỗi prototype vào lỗi giải pháp | Nối đường về, tự chạy nhánh lỗi trước phiên; đánh dấu phiên bị chặn bởi nguyên mẫu và thử lại sau sửa |
| Thấy prototype desktop đọc được nên ghi ứng dụng di động đạt AC-05 | Nhầm môi trường và cơ chế thông báo; thay đổi trạng thái trên ứng dụng có thể im lặng | Ghi rõ môi trường Figma được hỗ trợ; giữ AC-05/AC-06 “Chưa kiểm chứng” cho đến khi thử trên bản ứng dụng thực tế |
| Gắn PV01 với P01 hoặc đưa GD01 vào prompt AI | Không có khóa nối và vượt phạm vi dữ liệu cho phép; tạo kết luận sai hoặc lộ dữ liệu | Chỉ dùng mã PV và câu đã ẩn danh trong đầu vào AI; GD01 do người rà soát kiểm tra riêng, không quy cho người phỏng vấn |

## Bài thực hành

Năm bài độc lập dưới đây tăng dần từ đặt câu hỏi đến bàn giao tổng hợp. Tất cả dùng Q01/M01/100 vàng, chưa có kết quả thử mới; không cộng dữ liệu phễu hoặc các đợt ra mắt vào phiên thử nguyên mẫu.

### Bài 1. Chọn câu hỏi từ bằng chứng

**Đầu vào:** PV01 nói nút còn sáng nên tưởng chưa nhận; PV02 muốn xem số vàng; PV03 không muốn đóng thêm hộp thoại; PV05 không nghe thấy thay đổi sau “đang chờ”.

**Yêu cầu đầu ra:** Lập ba dòng “mã PV → câu hỏi kiểm chứng → hành vi/câu trả lời cần ghi”. Ít nhất một câu kết hợp PV02/PV03 và một câu xét PV05. Thêm một nhận định chưa được phép kết luận từ các câu này.

### Bài 2. Dựng hai luồng có thể tự đi qua

**Đầu vào:** Bộ frame F0–F4, R0, H0–H2 trong mục 5; nhánh S1 xác minh được đã cấp và S2 chưa tra cứu được. Dữ liệu cấp thưởng đều mô phỏng.

**Yêu cầu đầu ra:** Dựng nguyên mẫu với hai điểm bắt đầu F0/R0; nộp bản đồ kết nối có trigger/action, đường chơi tiếp không qua hộp thoại, đường H2 thử tải lại/quay về. Ghi phiên bản và nhánh cấu hình của từng luồng, khoảng chờ mô phỏng đã chọn và giới hạn của nó. Nếu chưa dùng được Figma, nộp bảng nối đầy đủ và ghi “Chưa dựng”; không bịa link nguyên mẫu.

### Bài 3. Xử lý gửi lại và mở lại trong ba tình huống biên

**Đầu vào:** Ba ca độc lập: (a) đã cấp nhưng mất phản hồi, sau mở lại xác minh được đã cấp; (b) tra cứu tiếp tục lỗi; (c) xác minh được chưa cấp và vẫn đủ điều kiện.

**Yêu cầu đầu ra:** Viết một dòng quyết định cho mỗi ca gồm nội dung hiển thị, hành động được phép và hành động không được diễn giải thành quyền mới. Viết ba AC dạng Cho trước–Khi–Thì cho nhấn lại, mở lại và tra cứu lỗi; mỗi AC chỉ rõ điều kiểm tra được bằng nguyên mẫu và điều cần ứng dụng/hệ thống.

### Bài 4. Phân tích mà không bịa lời người thử

**Đầu vào giả định chỉ để luyện:** Tại F2 của nhánh S2, người thử chạm “Kiểm tra trạng thái” hai lần rồi không thao tác nữa. Người ghi chép không lưu được lời nói. Sau đó phát hiện nút “Quay lại” ở H2 chưa được nối. Đây không phải dữ liệu nghiên cứu đã thu.

**Yêu cầu đầu ra:** Viết lời giao nhiệm vụ không chỉ tên nút; điền một phiếu luyện tập có hành động đầu tiên, lời nói, hỗ trợ, lỗi nguyên mẫu, nhận định tạm thời và câu hỏi tiếp theo. Nêu phần nào không đủ bằng chứng để kết luận hiểu sai, phần nào phải sửa bản dựng và thử lại. Nếu đầu vào không cho biết có hỗ trợ hay chưa, ghi chưa có dữ liệu thay vì đoán.

### Bài 5. Lập gói nghiệm thu tiếp cận và bàn giao

**Đầu vào:** Yêu cầu PV05; prototype desktop có thể thử trong môi trường Figma hỗ trợ, nhưng chưa có bản ứng dụng. Cần kiểm tra cả chuyển từ đang chờ sang kết quả, lẫn mở lại để tra cứu Q01/M01.

**Yêu cầu đầu ra:** Viết hai AC cho thông báo trạng thái và điều hướng tra cứu bằng trình đọc màn hình. Lập phiếu kiểm thử ứng dụng có thiết bị/phiên bản bản dựng, trình đọc màn hình, điều kiện đầu, vị trí tiêu điểm, nội dung nghe được, thao tác tìm/đọc lại/chơi tiếp và kết quả. Thêm ghi chú bàn giao gồm phiên bản dự kiến, câu hỏi còn mở, thay đổi đề nghị, người duyệt và việc còn chờ; chưa có bản dựng phải ghi “Chưa kiểm chứng”, không ghi đã đạt. Chỉ đưa vào hồ sơ chia sẻ dữ liệu được phép.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** PV01 → “Khi mất phản hồi, người chơi nghĩ Q01 ở trạng thái nào?” → ghi hành động đầu tiên và cách họ giải thích chưa xác minh. PV02/PV03 → “Xác nhận trong màn có giúp biết +100 vàng mà vẫn chơi tiếp được không?” → ghi câu trả lời và đường họ chọn. PV05 → “Người dùng trình đọc màn hình có nhận biết kết quả và đọc lại được không?” → ghi nội dung thực sự nghe và thao tác điều hướng trong đúng môi trường thử. Chưa được kết luận cả bốn người muốn hộp thoại bắt buộc vì PV03 nói ngược và các câu không đại diện mọi người chơi.
2. **Bài 2:** Bảng nối tối thiểu: F0 bấm nhận → F1; F1 After delay → F2; F2 bấm kiểm tra → frame chờ của S1 rồi F3, hoặc frame chờ S2 rồi F2; F2/F3 bấm chơi tiếp → F4; F3 bấm xem lại → H1; R0 bấm lối tra cứu → H0; H0 theo nhánh → H1/H2; H2 thử lại → H0 cùng nhánh; H1/H2 quay về đúng nơi đi vào. Mỗi kết nối điều hướng dùng Navigate to đến frame đã chọn. Ghi giá trị chờ do người làm chọn bằng ms và nhãn “mô phỏng”, không dùng làm số đo hiệu năng. Hai điểm bắt đầu giúp chạy độc lập, còn nhánh riêng tránh đổi kết quả giữa phiên để giúp người thử.
3. **Bài 3:** (a) Hiện “Đã nhận Q01 · +100 vàng”, cho xem lại/chơi tiếp, không tạo quyền mới. (b) Hiện chưa xác minh/chưa tải được, cho thử lại hoặc quay về, không khẳng định chưa nhận. (c) Hiện đã xác minh chưa cấp, cho gửi lại cùng quyền nhận. AC nhấn lại: Cho trước đã cấp nhưng mất phản hồi, khi kiểm tra/gửi lại, thì trả kết quả cũ và không cấp thêm; Figma thử cách hiểu, hệ thống đối chiếu bút toán. AC mở lại: Cho trước đang chưa rõ kết quả, khi mở lại và tra cứu được, thì hiện đúng trạng thái Q01/M01; Figma thử khả năng tìm, ứng dụng kiểm thử khôi phục/tra cứu thật. AC tra cứu lỗi: Cho trước không lấy được kết quả, khi tra cứu thất bại, thì giữ chưa xác minh và có đường thử lại/quay về; Figma thử cách hiểu thông báo, ứng dụng/hệ thống kiểm tra xử lý lỗi thực. Tách ba ca vì chưa biết không đồng nghĩa chưa cấp.
4. **Bài 4:** Lời giao có thể là “Bạn vừa đủ điều kiện nhận Q01 và muốn tiếp tục chơi. Hãy làm như bạn thường làm.” Phiếu luyện tập ghi hành động đầu tiên là chạm kiểm tra, sau đó chạm lần hai; ô lời nói là “Không có lời nói được ghi nhận”; hỗ trợ là “Chưa có dữ liệu”; lỗi nguyên mẫu là thiếu đường quay lại tại H2. Nhận định tạm thời: có thể thiếu phản hồi hoặc chưa rõ ý nghĩa nút, chưa đủ cơ sở chọn một cách giải thích. Hỏi sau hành động “Bạn mong điều gì xảy ra ở lần chạm thứ hai?”. Sửa nút quay lại và chạy lại ca bị chặn, không quy lỗi này cho người thử vì công cụ đã không cho họ hoàn thành đường đi.
5. **Bài 5:** AC thông báo: Cho trước đang ở màn nhận và bật trình đọc màn hình, khi trạng thái kết thúc kiểm tra, thì đọc được kết quả Q01, +100 vàng nếu thành công, không lặp như lần cộng mới và không cướp tiêu điểm không cần thiết. AC tra cứu: Cho trước mở lại bằng trình đọc màn hình, khi tìm lần nhận gần nhất, thì nhận biết/kích hoạt lối vào, đọc Q01/M01/giá trị/trạng thái và quay về. Phiếu ứng dụng có đủ các trường đề yêu cầu nhưng thiết bị, bản dựng và nội dung nghe để “Chưa có bản dựng để kiểm tra”; kết quả “Chưa kiểm chứng”. Bàn giao có thể đề xuất Q01-M01-v0.1, câu hỏi mở về nhận biết kết quả, thay đổi nội dung/trạng thái và lối tra cứu; PM duyệt phạm vi, đội phát triển/kiểm thử phụ trách chứng minh trên ứng dụng. Giữ hai biên bản riêng vì Figma desktop không chứng minh hành vi nền tảng di động; không đưa dữ liệu tài khoản hay GD01 vào đầu vào AI.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “chưa xác minh” phải khác “đã xác minh chưa cấp” dù cả hai có thể chưa hiện xác nhận thành công?
2. Vì sao đặt hai flow trong Figma không tự tạo ra hai nhóm thử nghiệm ra mắt?
3. Nếu người thử tự mở được lịch sử nhưng nghĩ đó là lần cộng vàng mới, có thể ghi “hiểu đúng” không?
4. After delay giúp thử điều gì và không chứng minh được điều gì về độ trễ sản phẩm?
5. Tại sao việc các frame đều có chữ đọc được trên desktop vẫn chưa đủ để đóng yêu cầu PV05?
6. Khi báo cáo số phiên tự hoàn thành, vì sao cần ghi phiên bản, hỗ trợ và lỗi nguyên mẫu cùng mẫu số?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. “Chưa xác minh” là thiếu kết quả đáng tin cậy; “đã xác minh chưa cấp” là đã có kết quả có thẩm quyền. Chỉ trạng thái sau cùng điều kiện còn đủ mới cho phép quyết định gửi lại theo quy tắc nghiệp vụ, tránh diễn giải tra cứu lỗi thành chưa nhận.
2. Flow là đường đi qua frame để thử hành trình. Nó không tự phân nhóm tài khoản, kiểm soát phơi nhiễm hay đo tác động ra mắt; hai luồng có thể cùng phục vụ một sản phẩm.
3. Không. Tìm được thông tin và diễn giải đúng là hai tiêu chí khác nhau; ghi đã tìm thấy nhưng hiểu sai ý nghĩa lần nhận, kèm câu trả lời thực tế làm bằng chứng.
4. After delay tạo chuyển trạng thái sau thời gian đặt trước, hữu ích khi quan sát phản ứng lúc chờ/gián đoạn. Nó không đo mạng, thời gian xử lý máy chủ hay chứng minh đạt cam kết phản hồi vì thời gian là cấu hình mô phỏng.
5. Đọc chữ tĩnh không kiểm tra thông báo khi trạng thái đổi, tiêu điểm, đọc lại và tra cứu trên ứng dụng mục tiêu. Figma chỉ hỗ trợ accessible prototypes trong môi trường desktop được nêu trong tài liệu; vẫn phải thử ứng dụng thật.
6. Người được chỉ nút hoặc bị nút hỏng chặn không tương đương tự hoàn thành. Ghi mẫu số, phiên bản và loại kết quả giúp người đọc đối chiếu đúng bằng chứng, tránh biến sửa công cụ thử thành cải thiện sản phẩm hay tỷ lệ đại diện mọi người chơi.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi ghi đúng Q01/M01, một lần nhận 100 vàng cho mỗi tài khoản đủ điều kiện; không có tổng số dư tự bịa.
- [ ] Câu hỏi thử truy được về PV liên quan; không gắn PV01 với P01/GD01 hay tạo lời nói bị trừ vàng/cộng hai lần.
- [ ] Có hai điểm bắt đầu và ghi phiên bản/nhánh mô phỏng; tự đi qua mọi nút và đường quay về trước phiên.
- [ ] Có trạng thái đang kiểm tra, chưa xác minh, xác nhận đã nhận và lỗi tra cứu; lỗi tải không bị trình bày thành chưa nhận.
- [ ] Đã cấu hình ca đã cấp, chưa tra cứu được và xác minh chưa cấp còn đủ điều kiện; gửi lại không mang nghĩa quyền mới.
- [ ] Đã giữ cả nhu cầu thấy +100 vàng và chơi tiếp không đóng hộp thoại, đồng thời có lối xem lại sau gián đoạn.
- [ ] Phiếu quan sát tách hành động đầu tiên, câu nói thật, nhận định, hỗ trợ và lỗi nguyên mẫu; không kết luận chỉ từ số lần bấm.
- [ ] AC nhấn lại/mở lại chỉ rõ phần cần kiểm thử ứng dụng/hệ thống; chuyển frame không được dùng làm chứng cứ cấp đúng.
- [ ] AC tiếp cận bao gồm nghe trạng thái đổi, giữ tiêu điểm hợp lý, đọc lại và tra cứu; hồ sơ Figma desktop tách khỏi hồ sơ ứng dụng thật.
- [ ] Báo cáo giữ “Chưa chạy/Chưa kiểm chứng” khi thiếu bằng chứng, không dùng dữ liệu nhánh đo lường làm kết quả prototype; gói bàn giao có người duyệt và chỉ chứa dữ liệu được phép chia sẻ.

## Tài liệu tham khảo

1. [Figma: Create and manage prototype flows](https://help.figma.com/hc/en-us/articles/360039823894-Create-and-manage-prototype-flows)
   Tra cứu khái niệm flow, top-level frame và cách tạo điểm bắt đầu cho hai hành trình.
2. [Figma: Connect your prototype](https://help.figma.com/hc/en-us/articles/360040315773-Connect-your-prototype)
   Tra cứu hotspot, điểm đến và cấu hình tương tác để kiểm tra đường bấm/quay lại.
3. [Figma: Prototype triggers](https://help.figma.com/hc/en-us/articles/360040035834-Prototype-triggers)
   Tra cứu On click/On tap và After delay; thời gian chờ của trigger được cấu hình bằng mili giây.
4. [Figma: Accessible prototypes in Figma](https://help.figma.com/hc/en-us/articles/7810391964695-Accessible-prototypes-in-Figma)
   Tra cứu môi trường desktop và trình đọc màn hình được hỗ trợ, cùng giới hạn với mobile/mobile web.
5. [Android Developers: Test your app’s accessibility](https://developer.android.com/guide/topics/ui/accessibility/testing)
   Tra cứu kiểm thử thủ công bằng TalkBack, phản hồi bằng lời và khả năng hoàn thành hành trình trên ứng dụng.
