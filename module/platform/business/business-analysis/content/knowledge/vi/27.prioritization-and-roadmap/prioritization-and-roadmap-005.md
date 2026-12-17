# Phân tích phụ thuộc và trình tự triển khai

## 1. Vì sao thứ tự ưu tiên chưa phải thứ tự triển khai?

Một bộ lọc hàng chờ có thể được người dùng ưu tiên rất cao. Nhưng nếu chưa có mã phiếu ổn định, chưa thống nhất sự kiện bắt đầu xử lý và chưa xác nhận quyền xem, xây bộ lọc trước có thể chỉ tạo một màn hình không đáng tin. Ngược lại, chuẩn hóa danh mục người duyệt ít được chú ý trên màn hình nhưng có thể là điều kiện để luồng hoạt động đúng.

Ưu tiên cho biết kết quả nào đáng theo đuổi. Phân tích phụ thuộc cho biết điều gì cần có để thực hiện và chấp nhận kết quả đó. Trình tự triển khai kết hợp ưu tiên, phụ thuộc, năng lực nguồn lực và các điều kiện sẵn sàng thành một cách thực hiện có thể kiểm tra.

BA đóng góp bằng cách làm rõ nhu cầu, quy tắc, dữ liệu và trách nhiệm tại những điểm bàn giao. Đội kỹ thuật, vận hành, người dùng và người có thẩm quyền cùng xác nhận những phụ thuộc liên quan. Không nên để một mũi tên trong kế hoạch trở thành ràng buộc không ai nhớ vì sao có.

Sau bài học, người học có thể:

- Phân biệt phụ thuộc nghiệp vụ, dữ liệu, kỹ thuật, tổ chức, quyết định và nguồn lực.
- Viết một quan hệ phụ thuộc kèm điều kiện, bằng chứng và người chịu trách nhiệm.
- Lập đồ thị không chu trình cho các phần việc có thể kiểm chứng.
- Tính thời điểm sớm theo giả định đơn giản và nhận ra giới hạn nguồn lực.
- Sắp xếp phát triển, tích hợp, kiểm tra và đưa vào dùng mà vẫn giữ kiểm soát bắt buộc.
- Cập nhật trình tự khi một nguồn dữ liệu, người hoặc quyết định đến muộn.

**Tình huống trong bài:** cải tiến quy trình duyệt phiếu chi phí có hỗ trợ hệ thống. Các công việc, thời lượng, vai trò và quan sát bổ sung đều là giả định học tập, không phải lịch dự án hay kết quả triển khai thật. Không cộng dữ liệu của ca hoàn tiền, CRM, ba nhà cung cấp hoặc API giao hàng vào ví dụ này.

## 2. Tách ba loại thứ tự trước khi lập kế hoạch

| Loại thứ tự | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Thứ tự xử lý nghiệp vụ | Với một phiếu, hoạt động nào phải xảy ra trước hoạt động nào? | Kiểm tra chứng từ trước chọn cấp |
| Thứ tự thực hiện công việc thay đổi | Đội cần đầu vào gì để xây, cấu hình hoặc kiểm tra một phần? | Có định nghĩa sự kiện trước khi xây bộ ghi nhận theo định nghĩa đó |
| Điều kiện đưa vào vận hành | Những kết quả nào phải được chấp nhận trước khi dùng luồng thật? | Quy tắc, quyền, dữ liệu và hỗ trợ đã vượt các kiểm tra được xác nhận |

Hai phần có thể được xây song song dù khi chạy thực tế chúng phải theo thứ tự. Ví dụ, một người chuẩn bị bảng ngưỡng duyệt trong lúc người khác xây kiểm tra số tiền. Nhưng luồng thật vẫn phải chặn đầu vào không hợp lệ trước khi chọn cấp.

Ngược lại, một phần đã xây xong chưa chắc được dùng. Có thể nó còn chờ dữ liệu danh mục, xác nhận quyền hoặc kết quả tích hợp. Cần phân biệt “hoàn thành công việc”, “tích hợp đạt”, “được chấp nhận” và “đang vận hành”.

Không dùng thứ tự phát triển làm lý do bỏ thứ tự nghiệp vụ. Không dùng ngày trên lộ trình làm bằng chứng rằng mọi điều kiện phát hành đã đạt.

## 3. Nhận diện các loại phụ thuộc

| Loại | Câu hỏi tìm phụ thuộc | Ví dụ trong luồng duyệt |
|---|---|---|
| Quy tắc nghiệp vụ | Phải có quyết định hoặc điều kiện nào để hành vi đúng? | Quy tắc số tiền, chứng từ và ngưỡng được thống nhất |
| Dữ liệu | Dữ liệu nào, từ đâu, có chất lượng và người quản lý chưa? | Danh mục phòng ban, cấp duyệt và mã người nhận |
| Kỹ thuật hoặc tích hợp | Thành phần nào cung cấp chức năng, giao diện hoặc sự kiện? | Luồng gửi sự kiện cho phần theo dõi |
| Tổ chức và vận hành | Ai thực hiện, ai tiếp nhận, ai quản trị sau bàn giao? | Người thay quy tắc, xử lý phiếu không có người nhận |
| Quyết định | Cần thẩm quyền nào chốt phạm vi, nguồn lực hoặc chấp nhận? | Chủ quy trình xác nhận kết quả kiểm tra |
| Nguồn lực | Những việc nào dùng chung người hoặc khả năng hạn chế? | Một chuyên gia làm cả phân quyền và ghi lịch sử |
| Bên ngoài | Điều gì nằm ngoài khả năng tự hoàn thành của đội? | Đầu mối hệ thống nguồn cung cấp danh mục và môi trường đúng thời điểm |

Cần phân biệt phụ thuộc bắt buộc với cách làm được chọn cho thuận tiện. “Luôn đợi mọi tài liệu hoàn chỉnh mới hỏi người dùng” có thể chỉ là thói quen. Nếu có thể làm rõ từng phần mà không tạo rủi ro không chấp nhận, quan hệ đó có thể được thay bằng một cách bàn giao nhỏ hơn.

Một phụ thuộc cũng có phạm vi. Cần danh mục mẫu để phát triển khác với cần danh mục thật đã được xác nhận để vận hành. Nên ghi từng điều kiện thay vì một dòng “chờ dữ liệu” kéo dài từ đầu đến cuối.

## 4. Viết một phụ thuộc dưới dạng điều kiện có thể kiểm tra

Một bản ghi nên có:

1. Công việc hoặc kết quả đang chờ.
2. Đầu vào hoặc quyết định phải có.
3. Lý do không thể tiếp tục theo cách dự kiến nếu thiếu.
4. Tiêu chí đủ của đầu vào và hiện vật chứng minh.
5. Người cung cấp, người tiếp nhận và mốc cần có.
6. Hướng xử lý nếu đến muộn hoặc không đạt.

Ví dụ:

> DEP-01: Phần phân cấp cần danh mục đơn vị và vai trò được xác nhận để gán đúng người nhận. Chủ dữ liệu cung cấp bản có mã duy nhất, trạng thái và người quản lý; người thực hiện kiểm tra với chủ quy trình. Có thể dùng danh mục giả lập để xây và thử kỹ thuật, nhưng trước đưa vào dùng phải đối chiếu danh mục thật cùng quyền tương ứng.

Cách viết này cho thấy điều gì có thể làm trước, điều gì vẫn chưa được phép kết luận. Một dữ liệu mẫu đúng không chứng minh danh mục thật đã sạch.

Không ghi “phụ thuộc đội dữ liệu” mà không nói sản phẩm bàn giao nào cần có. Không ghi người cung cấp phải “đảm bảo mọi thứ” nếu chưa có phạm vi và tiêu chí nhận. Những câu mơ hồ làm kế hoạch chỉ có trạng thái chờ nhưng không có hành động xử lý.

Một sổ phụ thuộc có thể gồm mã, nguồn, đích, loại, điều kiện đủ, người chịu trách nhiệm, mốc, trạng thái và rủi ro. Mũi tên trên sơ đồ cần dẫn được tới sổ này khi phụ thuộc quan trọng.

## 5. Giữ đúng thứ tự nghiệp vụ của ca duyệt

Dữ kiện phải thực hiện:

1. Trước tiên kiểm tra số tiền là **số nguyên dương**. Số 0, số âm hoặc có phần thập phân không hợp lệ; không làm tròn để hợp lệ hóa.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn hoặc tạo cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Một bảng quyết định hoặc mô hình quy trình có thể diễn đạt chuỗi số tiền → chứng từ → cấp. Bước chọn cấp phụ thuộc vào hai điều kiện đầu đã đạt cho chính phiếu đó, không chỉ vào việc chức năng kiểm tra đã được xây đâu đó trong dự án.

Bảng thử tối thiểu để thấy phụ thuộc hành vi:

| Phiếu | Số tiền, đồng | Chứng từ | Kết quả kỳ vọng |
|---|---:|---|---|
| Q01 | 0 | Thiếu | Dừng vì số tiền không hợp lệ, chưa chọn cấp |
| Q02 | -10.000 | Đủ | Dừng vì số tiền không hợp lệ, chưa chọn cấp |
| Q03 | 12.000.000,5 | Đủ | Từ chối số không nguyên, không làm tròn, chưa chọn cấp |
| Q04 | 12.000.000 | Thiếu | Trả lại bổ sung trước chọn hoặc tạo cấp |
| Q05 | 20.000.000 | Thiếu | Trả lại bổ sung trước chọn hoặc tạo cấp |
| Q06 | 19.999.999 | Đủ | Chọn trưởng bộ phận |
| Q07 | 20.000.000 | Đủ | Chọn giám đốc |
| Q08 | 20.000.001 | Đủ | Chọn giám đốc |

Với Q04–Q05, màn hình cuối không có cấp chưa đủ. Cần chứng minh không từng tạo cấp rồi xóa. Tạo trước rồi trả lại là sai thứ tự, dù trạng thái cuối là bổ sung.

Chọn cấp hoặc giao phiếu vào hàng chờ chưa có nghĩa người có thẩm quyền đã duyệt. Cần kiểm tra quyền ghi quyết định riêng theo phạm vi được tổ chức xác nhận. Không coi một tên vai trò hiện đúng trên màn hình là đủ bằng chứng về thẩm quyền.

Các phần kiểm tra có thể được chuẩn bị song song, nhưng quyết định đưa luồng thật vào dùng cần giữ toàn bộ điều kiện bắt buộc.

## 6. Phân rã công việc đủ rõ để lập đồ thị

Giả định một kế hoạch triển khai nhỏ có các phần việc sau. Thời lượng là **ngày làm việc liên tục theo mô hình**, không phải ngày lịch thực tế hoặc cam kết. Mốc 0 là lúc bắt đầu. Bảng chưa xét ngày nghỉ, thời gian chờ ngoài dự kiến hoặc nguồn lực dùng chung.

| Mã | Công việc và kết quả | Thời lượng | Công việc phải hoàn thành trước |
|---|---|---:|---|
| A | Chốt quy tắc, vai trò và định nghĩa sự kiện | 2 | Không có trong phạm vi mô hình |
| B | Chuẩn bị và xác nhận danh mục, ánh xạ dữ liệu | 3 | A |
| C | Thực hiện kiểm tra số tiền và chứng từ | 3 | A |
| D | Thực hiện phân cấp và quyền ghi quyết định | 3 | B |
| E | Thực hiện ghi lịch sử, sự kiện và dữ liệu đo | 4 | B |
| F | Tích hợp luồng và đối chiếu dữ liệu sự kiện | 3 | C, D, E |
| G | Kiểm tra đầu-cuối và các ngoại lệ bắt buộc | 2 | F |
| H | Diễn tập, hướng dẫn và chuẩn bị hỗ trợ | 2 | F |
| I | Quyết định sẵn sàng đưa vào dùng theo bằng chứng | 1 | G, H |
| J | Đưa vào dùng và quan sát ban đầu trong phạm vi được phép | 2 | I |

Thời lượng I là giả định người có thẩm quyền được bố trí để xem xét trong một ngày làm việc. Nó không bảo đảm ra quyết định nếu bằng chứng chưa đủ. Nếu bị trả lại để sửa, phải cập nhật thêm công việc và quan hệ, không coi ngày xem xét tự động làm mọi Gap đạt.

A gồm chốt định nghĩa sự kiện; B gồm dữ liệu nền cần để thực hiện và đối chiếu. C vẫn có thể phát triển từ quy tắc đã thống nhất sau A. F là điểm ghép, không phải lời hứa rằng các thành phần sẽ hoạt động đúng chỉ vì từng phần đã xong.

G và H được giả định có thể song song sau F nhờ người thực hiện độc lập và một bản luồng đủ ổn định để diễn tập. Nếu thay đổi sau G ảnh hưởng hướng dẫn, phải cập nhật H; bảng đầu chỉ là kế hoạch cơ sở, không phủ nhận công việc làm lại.

## 7. Biểu diễn đồ thị phụ thuộc

Mũi tên trong đồ thị dưới có nghĩa “phải hoàn thành điều kiện đầu ra của công việc trước thì công việc sau mới bắt đầu” theo mô hình này.

```mermaid
flowchart LR
    A["A: Quy tắc và sự kiện"] --> B["B: Danh mục và ánh xạ"]
    A --> C["C: Kiểm tra đầu vào"]
    B --> D["D: Phân cấp và quyền"]
    B --> E["E: Lịch sử và số đo"]
    C --> F["F: Tích hợp"]
    D --> F
    E --> F
    F --> G["G: Kiểm tra đầu-cuối"]
    F --> H["H: Diễn tập và hỗ trợ"]
    G --> I["I: Quyết định sẵn sàng"]
    H --> I
    I --> J["J: Dùng và quan sát"]
```

Đây là đồ thị công việc triển khai, không phải sơ đồ BPMN của một phiếu đang được duyệt. Nếu dùng BPMN để mô hình hóa quy trình nghiệp vụ, cần các vai trò, hoạt động, nhánh và sự kiện phù hợp; không lấy nguyên các công việc A–J làm luồng của từng phiếu.

Một trình tự đọc hợp lệ có thể là A, B, C, D, E, F, G, H, I, J; B và C hoặc D và E không nhất thiết diễn ra theo một thứ tự tuyệt đối khi nguồn lực cho phép. Điều cần giữ là mọi điều kiện trước của một việc đã có.

Đồ thị không có chu trình trong phạm vi bảng. Nếu phát hiện C chờ F trong khi F lại chờ C, cần xem lại vì có thể đang trộn bản nháp để phát triển với kết quả được xác nhận sau tích hợp. Có thể phân rã thành “bản đủ để bắt đầu” và “bản đã kiểm tra hoàn chỉnh”, với tiêu chí khác nhau, thay vì để một vòng chờ không ai có thể mở.

Một vòng phản hồi khi kiểm tra phát hiện lỗi là bình thường trong thực hiện. Khi lập kế hoạch lại, mô tả công việc sửa và chạy lại tương ứng; không biến một đồ thị vòng thành lịch có điểm kết thúc chắc chắn mà không có giả định số lần hoặc điều kiện hoàn tất.

## 8. Tính thời điểm sớm theo phụ thuộc

Với mô hình đơn giản:

**Bắt đầu sớm = thời điểm hoàn thành sớm lớn nhất của tất cả việc phải xong trước.**

**Hoàn thành sớm = bắt đầu sớm + thời lượng.**

Nếu không có việc trước trong phạm vi, đặt bắt đầu bằng 0. Lấy giá trị lớn nhất vì một việc như F cần **tất cả** C, D, E, không chỉ phần xong sớm nhất.

| Mã | Thời lượng | Bắt đầu sớm | Hoàn thành sớm |
|---|---:|---:|---:|
| A | 2 | 0 | 2 |
| B | 3 | 2 | 5 |
| C | 3 | 2 | 5 |
| D | 3 | 5 | 8 |
| E | 4 | 5 | 9 |
| F | 3 | max(5, 8, 9) = 9 | 12 |
| G | 2 | 12 | 14 |
| H | 2 | 12 | 14 |
| I | 1 | max(14, 14) = 14 | 15 |
| J | 2 | 15 | 17 |

Theo giả định này, quyết định I hoàn thành ở mốc **15**, cả phạm vi có J hoàn thành ở mốc **17**. Không gọi đó là ngày 15 hoặc 17 của một tháng cụ thể. Không bỏ J rồi vẫn nói toàn bộ phạm vi đã xong ở 15.

Hai chuỗi dài bằng nhau là **A–B–E–F–G–I–J** và **A–B–E–F–H–I–J**, đều có tổng 17. Trong mô hình chỉ xét quan hệ và thời lượng, chúng cùng chi phối mốc kết thúc; không chỉ có một chuỗi duy nhất qua G.

C kết thúc ở 5, trong khi F cần chờ tới 9; D kết thúc ở 8. Điều này không có nghĩa có thể bỏ C hoặc D. Nó chỉ cho thấy có khoảng chờ trước điểm ghép. Nếu C kết thúc sau 9, nó sẽ làm F lùi; nếu D kết thúc sau 9, tương tự. Khi lập lịch chi tiết, cần phân biệt khoảng dịch chuyển có thể cho phép với phần dự phòng quản trị; không tự coi mọi khoảng chờ là công sức rảnh có thể dùng cho bất kỳ việc nào.

Kết quả 17 là sớm theo mô hình, không phải lịch cam kết. Nó còn giả định không thiếu người, đầu vào đúng hạn, không làm lại và các quyết định có thể xảy ra trong thời lượng đã nêu.

## 9. Nguồn lực có thể làm lịch khác đồ thị logic

Đồ thị cho phép D và E bắt đầu ở 5 vì chúng đều có B. Nhưng giả định mới: cùng một chuyên gia phải thực hiện trọn D và E, không thể làm đồng thời. Những người thực hiện C và các phần khác vẫn sẵn sàng theo giả định cơ sở.

Một cách xếp D trước E:

| Công việc | Bắt đầu | Hoàn thành | Giải thích |
|---|---:|---:|---|
| A | 0 | 2 | Không đổi |
| B, C | 2 | 5 | Hai việc vẫn dùng nguồn lực độc lập |
| D | 5 | 8 | Chuyên gia làm D trước |
| E | 8 | 12 | Cùng chuyên gia, phải đợi D |
| F | 12 | 15 | Cần cả C, D, E |
| G, H | 15 | 17 | Giả định hai nhóm độc lập |
| I | 17 | 18 | Sau G và H |
| J | 18 | 20 | Sau quyết định sẵn sàng |

Mốc kết thúc thành **20**, tăng ba so với 17. Tổng thời lượng từng công việc không tăng; khác biệt do thứ tự dùng nguồn lực.

Nếu xếp E trước D: E từ 5 tới 9, D từ 9 tới 12; F vẫn bắt đầu 12, kết thúc toàn phạm vi vẫn 20 trong bộ số này. Hai lịch cùng mốc cuối không làm chúng giống nhau về rủi ro. Có thể cần hoàn tất sớm một phần để kiểm tra giả thuyết hoặc nhận phản hồi, nhưng lợi ích đó phải được làm rõ, không tự suy từ tổng bằng nhau.

Quan hệ D trước E ở lịch trên là cách phân bổ chuyên gia, không phải yêu cầu nghiệp vụ cố định rằng luôn phải xong D mới có thể xây E. Sổ phụ thuộc nên phân biệt quan hệ logic với lựa chọn nguồn lực. Nếu sau đó có một người phù hợp khác, nhóm có thể xem lại cách xếp mà không cần thay quy tắc nghiệp vụ.

Một nguồn lực dùng chung khác cũng có thể phát sinh: nếu G và H phải do cùng một người thực hiện, không thể để hai việc đồng thời mà không kiểm tra năng lực. Xét **riêng** tình huống chỉ G và H nối tiếp, còn D và E song song như cơ sở: F xong 12, G/H cần tổng bốn ngày tới 16, I xong 17, J xong **19**. Nếu đồng thời có cả hạn chế chuyên gia D/E và hạn chế G/H, mốc kết thúc là **22** theo cách xếp nối tiếp giả định.

Những phép tính này minh họa giới hạn, chưa phải đề xuất thuê thêm người. Thêm người có thể cần bàn giao, học việc hoặc quyền truy cập; không tự chia đôi thời lượng chỉ vì tăng gấp đôi số người. Đội thực hiện cần xác nhận phần nào thực sự song song được và chi phí/rủi ro đi kèm.

## 10. Kiểm tra tác động khi một phụ thuộc đến muộn

Không phải mọi chậm trễ đều làm ngày cuối lùi bằng nhau. Cần tính theo các điểm ghép và các quan hệ hiện tại, không chỉ cộng mọi số chậm.

Các kịch bản sau được xét **độc lập**, giữ lịch cơ sở không giới hạn nguồn lực ở mục 8 trừ biến được nêu:

| Thay đổi | Điểm ghép F | Mốc cuối J | Ý nghĩa |
|---|---:|---:|---|
| C tăng từ 3 lên 5 ngày | C xong 7, D 8, E 9; F vẫn bắt đầu 9 | 17 | Phần chậm hai ngày của C chưa vượt việc E đang chi phối điểm ghép |
| C tăng từ 3 lên 8 ngày | C xong 10; F bắt đầu 10 | 18 | C trở thành đầu vào đến muộn nhất |
| B tăng từ 3 lên 5 ngày | B xong 7, D 10, E 11; F bắt đầu 11 | 19 | B nằm trước nhánh E nên chậm hai ngày đẩy phần sau hai ngày |

Không lấy ba hàng cộng thành một kịch bản kết hợp. Nếu nhiều thay đổi cùng xảy ra, dựng lại đầu vào và tính lại. Khi quan hệ hoặc nguồn lực đổi, các chuỗi chi phối cũng có thể đổi.

Mốc cuối không đổi chưa có nghĩa chậm C là không đáng quan tâm. Nó có thể làm mất thời gian kiểm tra, tăng rủi ro ghép hoặc giảm khả năng ứng phó với một lỗi mới. Nếu sử dụng khoảng linh hoạt trong lịch, cần xác nhận không ảnh hưởng chất lượng và các cam kết khác.

Cũng không mặc nhiên coi công việc nằm trên chuỗi dài là quan trọng nghiệp vụ hơn mọi việc khác. Một kiểm soát ngắn vẫn có thể là điều kiện bắt buộc; chỉ là thời điểm hoàn thành của nó chưa đang chi phối lịch trong mô hình hiện tại.

Nếu có một mốc ngoài dự án, như ngày đầu mối dữ liệu mới có thể cung cấp danh mục, nên đưa vào mô hình dưới dạng thời điểm sẵn sàng hoặc một hoạt động bàn giao có điều kiện. Không giấu nó trong thời lượng phát triển rồi không biết ai cần xử lý.

## 11. Chu trình chờ thường do trộn mức độ hoàn thành

Ví dụ một vòng chờ được mô tả:

> Nhóm cấu hình cần tài liệu quy tắc hoàn chỉnh; tài liệu chỉ hoàn chỉnh sau khi người dùng xem bản cấu hình; bản cấu hình lại chưa được làm vì chưa có tài liệu hoàn chỉnh.

Cách xử lý không nhất thiết là bỏ tài liệu hoặc làm cấu hình không có kiểm soát. Có thể phân rã thành:

1. A1: thống nhất quy tắc nghiệp vụ bắt buộc và phần câu hỏi còn mở đủ để làm bản thử.
2. A2: tạo bản thử giới hạn với dữ liệu giả lập theo A1.
3. A3: người dùng xem và cung cấp phản hồi; kiểm tra quy tắc và thao tác.
4. A4: cập nhật đặc tả, cấu hình và tiêu chí nghiệm thu để xác nhận phạm vi vận hành.

Mỗi bước có đầu vào và điều kiện hoàn thành khác nhau. Bản thử không được coi là bản vận hành khi A4 chưa đạt. Không dùng cách chia này để trì hoãn một quy tắc cứng đã rõ; kiểm tra số tiền và chứng từ vẫn cần đúng trong hành vi được đem kiểm chứng.

Một vòng khác có thể là nhóm báo cáo cần dữ liệu sự kiện, trong khi người xây sự kiện cần biết báo cáo cần gì. Có thể chốt hợp đồng dữ liệu ban đầu: mã phiếu, loại sự kiện, mốc, nguồn, lịch sử và trạng thái. Sau đó xây mẫu sinh dữ liệu và phép đối chiếu song song theo cùng định nghĩa, rồi kiểm tra tại điểm ghép. Hai phần vẫn cần tích hợp trước khi kết luận đúng.

Nếu sự thống nhất ban đầu thay đổi, phải cập nhật cả bên tạo và bên dùng dữ liệu, cùng phép kiểm tra liên quan. Không chỉ sửa tên trường ở một báo cáo rồi cho rằng nguồn vẫn phù hợp.

## 12. Đưa dữ liệu giả lập vào kế hoạch mà không bỏ điều kiện thật

Dữ liệu giả lập, bản mẫu hoặc một thành phần thay thế có thể giúp giảm chờ trong phát triển. Nhưng phải có ranh giới rõ:

| Việc có thể làm trước | Điều còn phải chứng minh sau |
|---|---|
| Xây giao diện dựa trên danh mục mẫu | Danh mục thật có mã đúng, đủ quyền và người quản lý |
| Viết phép tính chờ trên nhật ký mẫu | Nguồn thật ghi đúng sự kiện giao đầu, bắt đầu và trạng thái thiếu |
| Kiểm tra bảng ngưỡng bằng dữ liệu phiếu giả lập | Luồng tích hợp thật không chọn cấp khi số tiền sai hoặc thiếu chứng từ |
| Chuẩn bị hướng dẫn theo bản thử | Hướng dẫn khớp phiên bản được chấp nhận và người dùng làm được trong phạm vi |

Một bản thay thế trả mọi dữ liệu đúng có thể giúp phát triển phần sử dụng dữ liệu. Nó không chứng minh hệ thống nguồn có quyền, có chất lượng hoặc có thể vận hành. Trước đưa vào dùng, phải ghép và đối chiếu theo tiêu chí đã thống nhất.

Nếu dữ liệu thật không có mốc bắt đầu, không được tự tạo mốc bằng thời điểm hoàn tất để báo cáo chạy được. Chênh lệch đó phải quay lại yêu cầu và cách ghi sự kiện. Nếu cần một bước ghi thủ công tạm, phải xác nhận hành vi, người làm, khối lượng, độ tin cậy và chi phí; không coi là khả năng tự động đã có.

Các phụ thuộc có thể được mở từng phần. Ví dụ, nhận danh mục có phiên bản và phạm vi một đơn vị để thử trước, rồi xác nhận phần còn lại trước mở rộng. Điều này chỉ khả thi nếu một phạm vi hẹp tạo được kết quả độc lập và vẫn giữ các kiểm soát. Không chọn riêng những phiếu thuận lợi rồi gọi toàn bộ luồng đã sẵn sàng.

## 13. Xếp thành các phần triển khai có kết quả, không chỉ các tầng kỹ thuật

Nếu chia lộ trình chỉ thành “làm cơ sở dữ liệu”, “làm giao diện”, “làm báo cáo”, người dùng có thể đợi rất lâu trước khi kiểm tra được một luồng hoàn chỉnh. Có thể chuẩn bị các phần nhỏ để học sớm, nhưng phạm vi mỗi phần cần rõ.

Một cách chia cho ca giả lập:

| Phần | Kết quả và phạm vi | Điều kiện chấp nhận |
|---|---|---|
| Khảo sát và làm rõ | Quy tắc, vai trò, danh mục và số đo được xác nhận đủ để thử | Có câu hỏi mở và người xử lý, không giả vờ đã biết hết |
| Bản thử giới hạn | Chạy các phiếu giả lập qua số tiền, chứng từ và cấp, xem dấu vết | Đúng dữ liệu thử; chưa dùng làm quyết định vận hành thật |
| Luồng đầu-cuối trong phạm vi kiểm tra | Ghép danh mục, quyền, lịch sử, sự kiện, ngoại lệ và hướng dẫn | Các ca bắt buộc cùng điểm nối đạt; giữ Gap nếu chưa đủ |
| Đưa vào dùng có phạm vi được phép | Chỉ nhóm hoặc phạm vi được chấp nhận, có người hỗ trợ và quan sát | Quyết định sẵn sàng, dữ liệu, người nhận và cách xử lý sự cố rõ |
| Xem lại và mở rộng | Dùng bằng chứng chất lượng, áp dụng và nguồn lực để quyết định | Không mở rộng tự động chỉ vì hết thời gian quan sát |

Đây là đề xuất cấu trúc học tập, chưa có số lượng chi nhánh hoặc ngày cụ thể trong đề. Khi áp dụng, cần chốt phạm vi thật, khả năng xử lý ngoại lệ và điều kiện quay về cách làm được phép nếu cần.

Một phần “chỉ kiểm tra số tiền” có thể hữu ích để phát triển hoặc thử kỹ thuật. Nó chưa là một luồng duyệt thật được chấp nhận nếu chứng từ và cấp chưa được kiểm soát. Chia nhỏ để giảm rủi ro khác với phát hành một phần thiếu kiểm soát.

Có thể xây một bộ lọc hoặc giao diện bằng dữ liệu mẫu sớm để lấy phản hồi. Nhưng trước sử dụng, phải có dữ liệu nguồn đúng, quyền và các sự kiện. Kế hoạch cần thể hiện cả công việc song song và điểm cần gặp nhau để nghiệm thu.

## 14. Điều kiện sẵn sàng và quyết định tại I

Trong đồ thị, I không chỉ là một cuộc họp. Nó là quyết định dựa trên các hiện vật đã hoàn thành. Điều kiện nên gắn người xác nhận và cách xử lý nếu chưa đạt.

| Nhóm điều kiện | Bằng chứng cần có trong phạm vi giả lập |
|---|---|
| Quy tắc | Q01–Q08 đúng, đặc biệt số nguyên và chứng từ trước tạo cấp |
| Vai trò | Danh mục và quyền được xác nhận; thử người được phép và không được phép ghi quyết định theo phạm vi |
| Dữ liệu và lịch sử | Có mã phiếu, cấp đầu, sửa cấp, giao đầu, bắt đầu nếu có, trạng thái chưa bắt đầu và thiếu mốc |
| Điểm nối | Các thành phần ghép không làm mất, đổi nghĩa hoặc ghi lặp sự kiện ngoài thiết kế |
| Người dùng và hỗ trợ | Hướng dẫn đúng phiên bản, người tham gia diễn tập, đầu mối xử lý vấn đề |
| Quan sát sau đưa vào dùng | Phạm vi, chỉ số, mốc chốt, người kiểm tra và cách quyết định mở rộng hoặc điều chỉnh |
| Phần chưa đạt | Danh sách Gap, tác động, trách nhiệm và điều kiện trước tiếp tục |

Không dùng tổng số ca đạt để bù một kiểm soát bắt buộc thất bại. Một số phần nhỏ có thể được ghi hạn chế được chấp nhận theo thẩm quyền nếu không phá điều kiện bắt buộc, nhưng phải nói rõ phạm vi và bằng chứng. Không tự ghi “chấp nhận rủi ro” thay người có thẩm quyền.

Nếu G phát hiện phải sửa dữ liệu sự kiện, F có thể cần tích hợp lại, G cần chạy lại và H có thể cần sửa hướng dẫn. Đưa các công việc đó vào bản kế hoạch mới cùng thời lượng và nguồn lực. Không giữ I ở mốc cũ chỉ vì muốn lộ trình không thay đổi.

Quyết định không đưa vào dùng khi chưa đủ điều kiện là một kết quả của kiểm chứng. Nó không có nghĩa mọi công việc trước đó vô giá trị. Bằng chứng giúp tổ chức biết nên sửa, thu hẹp, đổi cách làm hoặc dừng thay vì tiếp tục dựa trên mốc giả định.

## 15. Đo kết quả sau triển khai và cập nhật phụ thuộc

### 15.1. Số đo phải có định nghĩa

**Thời gian chờ của phiếu đã bắt đầu = thời điểm bắt đầu xử lý thực tế − thời điểm giao vào hàng duyệt lần đầu.**

Khi sửa cấp, giữ mốc giao đầu. Nếu đo từng chặng, nêu chỉ số riêng. Không dùng mốc hoàn tất thay bắt đầu. Phiếu chưa bắt đầu báo số lượng và tuổi hàng chờ tại thời điểm chốt; phiếu đã bắt đầu nhưng thiếu mốc là dữ liệu thiếu. Không gán cả hai bằng 0.

Thời gian lập phiếu hoặc bổ sung chứng từ trước khi đủ điều kiện vào hàng duyệt cần đo riêng nếu đánh giá toàn trình. Thời gian chờ của hồ sơ không tự là thời gian người đang thao tác để nhân đơn giá lao động.

**Tỷ lệ sai cấp = số phiếu đủ điều kiện giao sai cấp ở lần đầu / số phiếu đủ điều kiện đã được giao lần đầu.**

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ; mỗi mã phiếu tính một lần. Sửa đúng sau đó không xóa lỗi đầu tiên. Phiếu không hợp lệ hoặc thiếu chứng từ vẫn bị giao là lỗi kiểm soát đầu vào, báo riêng và không nằm trong mẫu số đó. Mẫu số bằng 0 thì tỷ lệ chưa xác định, không ghi 0%.

### 15.2. Dữ liệu theo dõi cũng có phụ thuộc

Muốn báo cáo chờ, cần nguồn ghi sự kiện trước báo cáo. Muốn giải thích sai cấp, cần lịch sử trước các thay đổi. Muốn so trước và sau, cần cùng định nghĩa, tập phiếu, mốc chốt và cách xử lý dữ liệu thiếu.

Khi dữ liệu không đủ, không chỉ thêm một ô “ước tính” rồi kết luận lợi ích đạt. Cần xác định phần cần bổ sung và ảnh hưởng tới quyết định mở rộng. Đối soát bằng SQL có thể kiểm tra mã, lịch sử và số lượng khi có lược đồ thật, nhưng không tạo ra sự kiện vốn chưa được nguồn ghi nhận. Bài không có hệ thống hay lược đồ thật để tuyên bố đã chạy truy vấn.

Theo dõi phải ghi khối lượng, độ phức tạp, người xử lý và thay đổi chính sách. Một chỉ số tốt hơn có thể do cơ cấu phiếu thay đổi, không hoàn toàn do triển khai. Lịch hoàn thành tính năng cũng chưa chứng minh giá trị vận hành đã hiện thực hóa.

Nếu kết quả cho thấy danh mục không được cập nhật khi tổ chức thay đổi, phụ thuộc không chỉ là “B xong một lần”. Cần thêm một quy trình duy trì, người chịu trách nhiệm và điều kiện cập nhật. Một số phụ thuộc tồn tại suốt vận hành, không kết thúc ở ngày phát hành.

## 16. Quản lý thay đổi trình tự một cách minh bạch

Một bản cập nhật nên giữ:

| Nội dung | Cần ghi |
|---|---|
| Sự kiện thay đổi | Dữ liệu tới muộn, ước lượng đổi, nguồn lực thiếu, Gap hoặc quyết định chưa có |
| Phụ thuộc bị ảnh hưởng | Mã quan hệ, điều kiện đầu vào và phần việc sau |
| Lịch mới | Bắt đầu, hoàn thành, điểm ghép và phạm vi bị đổi |
| Giả định nguồn lực | Ai hoặc khả năng nào bị giới hạn, phần nào có thể song song |
| Tác động | Chi phí, chất lượng, thời điểm, công việc làm lại và phần lợi ích đến muộn |
| Lựa chọn | Giữ, đổi thứ tự, thu hẹp phạm vi, bổ sung năng lực hoặc đổi mốc theo thẩm quyền |
| Quyết định | Ai xác nhận, điều kiện gì và khi nào xem lại |

BA có thể đề nghị giảm thời gian chờ bằng cách làm rõ trước hợp đồng dữ liệu, chốt người quyết định hoặc chuẩn bị bộ thử. Những việc này có thể hữu ích hơn bắt đầu thêm nhiều công việc khi điểm ghép vẫn đang tắc. Tuy nhiên, hiệu quả cần được theo dõi, không tự tuyên bố mọi việc song song đều rút lịch.

Giữ bản kế hoạch trước và lý do cập nhật. Không chỉ sửa ngày cuối rồi để các đầu vào và người phụ trách không đổi, vì người đọc sẽ không biết cần hành động gì. Không ép người thực hiện giảm thời lượng vô căn cứ để lộ trình giữ nguyên hình dáng.

Ưu tiên cao có thể là lý do để giải quyết một phụ thuộc sớm hơn, không làm phụ thuộc biến mất. Nếu một hạng mục cần dữ liệu chưa có, có thể ưu tiên làm rõ dữ liệu hoặc thử giới hạn, thay vì hứa bản hoàn chỉnh trước khi đầu vào sẵn sàng.

## 17. Bài tập thực hành

Hãy hoàn thành phần đề trước khi xem tự đối chiếu ở mục 18. Mọi thời lượng, vai trò và dữ liệu là giả lập. Các tình huống thay đổi được xét độc lập nếu đề không yêu cầu kết hợp.

### Bài tập 1 — Phân biệt ba thứ tự

Phân loại các phát biểu sau thành thứ tự xử lý nghiệp vụ, phụ thuộc công việc triển khai hoặc điều kiện đưa vào dùng. Nêu phần dễ bị nhầm:

1. Phiếu thiếu chứng từ không được chọn cấp.
2. Người xây báo cáo cần định nghĩa sự kiện trước khi tính chờ.
3. Luồng không được đưa vào dùng nếu chưa thử người không có quyền ghi quyết định.
4. Có thể chuẩn bị bảng ngưỡng trong lúc xây kiểm tra số tiền.
5. Giao phiếu vào hàng chờ đã có nghĩa là được phê duyệt.

### Bài tập 2 — Viết sổ phụ thuộc

Viết ba bản ghi cho: danh mục người duyệt, nguồn sự kiện bắt đầu và quyết định sẵn sàng. Mỗi bản ghi cần có nguồn, đích, điều kiện đủ, bằng chứng, người cung cấp/nhận cần xác nhận, mốc cần và hướng xử lý nếu chưa có.

Không tự đặt tên cá nhân hoặc khẳng định đã có biên bản phê duyệt.

### Bài tập 3 — Tính thời điểm sớm

Dùng A–J ở mục 6, tính bắt đầu và hoàn thành sớm. Xác định các chuỗi cùng chi phối mốc cuối. Phân biệt mốc hoàn thành I với hoàn thành J.

Có được gọi 17 là ngày cam kết nếu chưa xét nguồn lực và công việc làm lại không?

### Bài tập 4 — Nguồn lực

Một chuyên gia phải làm cả D và E, không thể song song; các nguồn lực khác như cơ sở. Lập lịch D trước E và tính mốc cuối. Sau đó xét riêng trường hợp chỉ G/H dùng chung một người, D/E vẫn song song.

Nếu có cả hai hạn chế cùng lúc, mốc cuối là bao nhiêu theo cách nối tiếp giả định? Nêu vì sao thêm một người chưa tự chia đôi thời lượng.

### Bài tập 5 — Chậm một đầu vào

Giữ lịch cơ sở không giới hạn nguồn lực, xét riêng:

1. C kéo dài từ 3 lên 5.
2. C kéo dài từ 3 lên 8.
3. B kéo dài từ 3 lên 5.

Tính mốc bắt đầu F và mốc hoàn thành J. Vì sao không phải mọi ngày chậm đều làm ngày cuối lùi tương ứng? Vì sao mốc cuối không đổi chưa đồng nghĩa không có rủi ro?

### Bài tập 6 — Dữ liệu theo dõi độc lập

Nhật ký này chỉ để kiểm tra định nghĩa, **không phải kết quả triển khai A–J và không dùng để suy ra thời lượng công việc**. Mọi mốc cùng ngày, phút lịch, chốt 10:00.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp giao đầu | Giao đầu | Bắt đầu | Trạng thái |
|---|---:|---|---|---|---|---|
| U01 | 12.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 | Đã bắt đầu |
| U02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:30 | Sửa giám đốc lúc 09:15 rồi bắt đầu |
| U03 | 25.000.000 | Đủ | Giám đốc | 09:10 | — | Chưa bắt đầu |
| U04 | 18.000.000 | Đủ | Trưởng bộ phận | 09:20 | — | Xác nhận đã bắt đầu nhưng thiếu mốc |
| U05 | 12.000.000 | Thiếu | Giám đốc | 09:25 | — | Chưa bắt đầu, bị giao khi thiếu chứng từ |

Tính tỷ lệ sai cấp, chờ trung bình đúng nhóm, tuổi chờ, số thiếu mốc và lỗi đầu vào. Nêu phụ thuộc dữ liệu nào cần có để phép tính không dùng cấp hiện tại hoặc mốc hoàn tất thay thế.

### Bài tập 7 — Xử lý vòng chờ

Một bên nói phải có báo cáo mẫu mới chốt được sự kiện; bên còn lại nói phải có sự kiện hoàn chỉnh mới làm báo cáo. Hãy đề xuất cách phân rã hiện vật ban đầu, phần phát triển song song và điểm ghép. Nêu điều gì vẫn cần chứng minh trước đưa vào dùng.

### Bài tập 8 — Quyết định sẵn sàng

G phát hiện Q05 tạo cấp giám đốc cho phiếu 20 triệu thiếu chứng từ rồi mới trả lại. Ngày I đã được ghi trên lịch. Hãy nêu kết luận nghiệp vụ, những công việc hoặc quan hệ có thể cần cập nhật, bằng chứng kiểm tra lại và cách trình người có thẩm quyền. Không chọn tiếp tục chỉ vì lịch hoặc ưu tiên cao.

## 18. Gợi ý tự đối chiếu

### Bài tập 1

1. Thứ tự nghiệp vụ: thiếu chứng từ phải được trả lại trước chọn hoặc tạo cấp, sau khi số tiền hợp lệ.
2. Phụ thuộc công việc và dữ liệu: cần định nghĩa mốc, loại sự kiện, khóa và trạng thái để xây phép tính.
3. Điều kiện đưa vào dùng trong phạm vi quyền được xác nhận. Có chức năng chưa tự chứng minh phân quyền đúng.
4. Thứ tự phát triển có thể song song nếu có đầu vào đủ rõ và người thực hiện phù hợp. Không đổi chuỗi xử lý thực tế của một phiếu.
5. Phát biểu sai: giao hàng chờ, bắt đầu xử lý và quyết định duyệt là các sự kiện khác nhau.

### Bài tập 2

Bản ghi danh mục nên phân biệt bản mẫu để phát triển với bản thật có mã, trạng thái, vai trò và người quản lý để vận hành. Bản ghi sự kiện cần bên tạo cung cấp giao đầu, bắt đầu thực tế, lịch sử và trạng thái; bên báo cáo đối chiếu theo mã phiếu. Bản ghi quyết định sẵn sàng cần hiện vật G/H, Gap, người xem xét có thẩm quyền và hành động khi chưa đủ.

Mỗi quan hệ cần điều kiện nhận cụ thể, không chỉ một tên đội. Nếu chưa biết người cung cấp hoặc mốc, ghi cần xác nhận và ảnh hưởng tới kế hoạch thay vì tự điền đã sẵn sàng.

### Bài tập 3

A: 0–2; B: 2–5; C: 2–5; D: 5–8; E: 5–9; F: 9–12; G và H: 12–14; I: 14–15; J: 15–17.

Hai chuỗi A–B–E–F–G–I–J và A–B–E–F–H–I–J cùng dài 17. I là quyết định sẵn sàng xong ở 15; J gồm đưa vào dùng và quan sát ban đầu tới 17.

17 chỉ là mốc sớm trong mô hình chưa giới hạn nguồn lực và chưa có làm lại. Không tự là ngày cam kết trong một lịch thực tế.

### Bài tập 4

Với một chuyên gia làm D/E: D 5–8, E 8–12, F 12–15, G/H 15–17, I 17–18, J 18–20. Đổi E trước D trong bộ số này vẫn F bắt đầu 12 và J xong 20.

Xét riêng chỉ G/H dùng chung người: F xong 12, hai việc lần lượt tới 16, I tới 17, J tới 19. Nếu có cả hai hạn chế: F xong 15, G/H tới 19, I tới 20, J tới **22**.

Thêm người cần kỹ năng, quyền, khả năng chia việc và chi phí bàn giao; không phải mọi việc phân đôi được. Phải xác nhận thời lượng mới thay vì tự chia số.

### Bài tập 5

1. C xong 7, D 8, E 9; F vẫn bắt đầu 9, J xong 17.
2. C xong 10; F bắt đầu 10, J xong 18.
3. B xong 7; D xong 10, E 11, C vẫn 5; F bắt đầu 11, J xong 19.

Điểm ghép lấy đầu vào đến muộn nhất, nên một phần chậm có thể nằm trong khoảng chưa chi phối. Nhưng nó có thể dùng hết thời gian linh hoạt, tăng rủi ro ghép hoặc giảm cơ hội kiểm tra; cần đánh giá chất lượng và công việc liên quan, không chỉ mốc cuối.

### Bài tập 6

U01–U04 là bốn phiếu đủ điều kiện đã giao; U02 sai cấp lần đầu, tỷ lệ 1/4 = 25%. Sửa sang giám đốc không xóa lỗi.

U01 chờ 10 phút; U02 chờ 25 phút từ 09:05, không đặt lại ở 09:15. Trung bình của hai phiếu đủ điều kiện có đủ mốc là 17,5 phút. U03 chưa bắt đầu, tuổi hàng chờ 50 phút. U04 là một phiếu đã bắt đầu nhưng thiếu mốc, không coi chưa bắt đầu và không gán 0. U05 là một lỗi kiểm soát đầu vào, báo riêng, không nằm trong mẫu số sai cấp hoặc nhóm chờ đủ điều kiện.

Cần nguồn giữ trạng thái đủ điều kiện, cấp giao đầu, lịch sử sửa, giao đầu và sự kiện bắt đầu thực tế, cùng trạng thái phân biệt thiếu mốc. Cấp hiện tại hoặc thời điểm hoàn tất không thay được các dữ kiện đó. Mẫu không chứng minh hiệu quả triển khai hay thời gian thao tác lao động.

### Bài tập 7

Có thể chốt một bản hợp đồng dữ liệu ban đầu với mã phiếu, loại sự kiện, mốc và ý nghĩa trạng thái; tạo bộ mẫu để bên báo cáo dựng phép tính, bên nguồn xây sinh sự kiện theo cùng bản định nghĩa. Sau đó ghép và đối chiếu với bộ trường hợp đủ, chưa bắt đầu, thiếu mốc, sửa cấp và đầu vào chưa đủ điều kiện.

Nếu định nghĩa đổi, cập nhật cả hai bên và ca thử. Dữ liệu mẫu chỉ giúp phát triển; trước dùng phải chứng minh nguồn thật ghi đúng và báo cáo tính đúng, không nhận hoàn tất thay bắt đầu hoặc lịch sử đã bị ghi đè.

### Bài tập 8

Q05 không đáp ứng: số tiền hợp lệ nhưng thiếu chứng từ phải trả lại trước chọn hoặc tạo cấp. Tạo rồi xóa không tương đương chưa tạo.

Cần giữ đầu vào, phiên bản và thứ tự sự kiện. Xác định phần cấu hình phải sửa, tích hợp lại nếu ảnh hưởng, chạy lại G với ca thiếu chứng từ và các ca liên quan; H cũng cần cập nhật nếu hướng dẫn thay. Đánh giá lại lịch, nguồn lực và I/J theo bằng chứng mới.

Ngày đã ghi không tạo quyền bỏ kiểm soát. Trình người có thẩm quyền trạng thái, tác động, phương án sửa/thu hẹp/đổi mốc theo phạm vi được phép. Chỉ xác nhận sẵn sàng khi các điều kiện được đáp ứng; không tự tuyên bố I đạt vì cuộc họp đã diễn ra.

## 19. Hồ sơ tối thiểu để trình tự có thể kiểm tra lại

Một gói hồ sơ có thể gồm:

| Hiện vật | Nội dung cần giữ |
|---|---|
| Phạm vi và kết quả | Đối tượng, quy trình, kết quả đợt và điều kiện không đánh đổi |
| Sổ phụ thuộc | Nguồn, đích, loại, lý do, điều kiện đủ, người cung cấp/nhận, mốc và trạng thái |
| Đồ thị | Chiều mũi tên rõ, điểm ghép, phần song song và các điều kiện phát hành |
| Ước lượng và nguồn lực | Thời lượng, đơn vị, giả định người, lịch, phần chờ và hạn chế dùng chung |
| Lịch tính | Bắt đầu/hoàn thành, chuỗi chi phối, kịch bản trễ và giới hạn của mô hình |
| Tiêu chí nghiệm thu | Quy tắc, dữ liệu, quyền, điểm nối, hướng dẫn và hỗ trợ |
| Cập nhật và quyết định | Thay đổi, tác động, lựa chọn, người xác nhận và phiên bản |

Bản đồ phụ thuộc không chỉ giúp xếp việc theo một chuỗi. Nó làm rõ điều kiện để kết quả sau đáng tin cậy, những công việc có thể học sớm và những phần phải gặp nhau trước đưa vào dùng. Khi liên kết được yêu cầu, dữ liệu, trách nhiệm và bằng chứng, BA có thể hỗ trợ một lộ trình khả thi và cập nhật nó khi thực tế thay đổi.
