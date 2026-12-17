# Ẩn danh hồ sơ dự án và thay dữ liệu nhạy cảm bằng dữ liệu giả lập nhất quán

Một portfolio BA cần cho thấy cách bạn khảo sát nhu cầu, mô hình hóa quy trình, phân tích quy tắc và kiểm chứng kết quả. Nó không cần chứa danh sách nhân sự, chứng từ mua hàng hay ảnh chụp hệ thống thật. Đổi tên công ty nhưng giữ nguyên số tiền, ngày giao dịch và lời nhận xét của người dùng có thể vẫn làm lộ dự án.

Bài này hướng dẫn tạo một bản trình bày độc lập, dùng dữ liệu giả lập nhưng giữ được logic nghiệp vụ và chuỗi bằng chứng. Tình huống xuyên suốt là rút ngắn thời gian duyệt mua hàng trong một tổ chức hư cấu. Không sử dụng hồ sơ thật trong bài thực hành.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt che thông tin, thay mã định danh và dựng dữ liệu giả lập.
- Chọn dữ kiện cần giữ để chứng minh năng lực BA, thay vì sao chép cả hồ sơ dự án.
- Tạo bộ dữ liệu nhất quán giữa quy tắc, luồng xử lý, ca UAT và chỉ số kết quả.
- Kiểm tra cả nguy cơ lộ thông tin lẫn sai lệch nghiệp vụ trước khi đưa tài liệu vào portfolio.
- Trình bày đúng đóng góp cá nhân và giới hạn của bằng chứng giả lập.

## 1. Đổi tên chưa đủ để ẩn danh

### 1.1. Ba cách xử lý khác nhau

| Cách xử lý | Ví dụ | Giới hạn cần hiểu |
|---|---|---|
| Che hoặc loại bỏ một phần thông tin | Xóa tên người đề nghị khỏi một bảng | Những cột còn lại vẫn có thể nhận diện người hoặc dự án. Hình chữ nhật phủ lên chữ trong tài liệu chưa chắc đã xóa được chữ bên dưới. |
| Thay định danh bằng mã | Đổi tên nhân viên thành NV01, giữ bảng đối chiếu ở nơi khác | Đây là thay mã định danh, không phải bằng chứng rằng dữ liệu đã vô danh. Bảng đối chiếu hoặc các thuộc tính khác vẫn có thể nối về người thật. |
| Dựng dữ liệu giả lập | Tạo mới các mã phiếu, vai trò, số tiền và ca kiểm thử để minh họa một quy tắc | Không mô tả kết quả triển khai thật. Nếu sao chép quá sát một sự kiện đặc biệt, tài liệu vẫn có thể tiết lộ bối cảnh nhạy cảm. |

Trong portfolio công khai, lựa chọn thực dụng thường là **một bộ minh họa mới**, không chứa bản ghi thật hay bảng nối về bản ghi thật. Việc này không tự động cho phép công bố thiết kế, chính sách hoặc thông tin nội bộ của một tổ chức. Nếu chưa rõ quyền sử dụng, hãy dùng tình huống hư cấu độc lập thay vì mang tài liệu nội bộ ra ngoài.

### 1.2. Những thứ dễ bị bỏ sót

| Nhóm thông tin | Ví dụ trong hồ sơ BA | Cách xử lý trong bản minh họa |
|---|---|---|
| Định danh trực tiếp | Họ tên, email, số điện thoại, tài khoản, chữ ký | Loại bỏ; dùng tên vai trò hoặc mã mới không liên kết với người thật. |
| Dữ kiện có thể ghép để nhận diện | Ngày giờ chính xác, địa điểm hiếm, số tiền khác thường, chức danh chỉ có một người | Chỉ giữ mức chi tiết cần thiết; dựng giá trị mới và kiểm tra lại logic. |
| Bí mật của tổ chức | Báo giá, điều khoản hợp đồng, ngân sách, quy trình đặc thù chưa công bố | Không đưa vào nếu chưa được phép; thay bằng giả định học tập được ghi rõ. |
| Thông tin kỹ thuật | URL nội bộ, mã khách hàng, đường dẫn kho mã, khóa truy cập | Bỏ khỏi sơ đồ và ảnh; không dùng thông tin truy cập thật làm dữ liệu mẫu. |
| Nội dung tự do | Ghi chú phỏng vấn, bình luận UAT, mô tả lỗi | Viết lại thành tình huống giả lập; đừng chỉ tìm và thay tên. |
| Phần không hiện trên trang | Comment, lịch sử sửa, trang ẩn, thuộc tính tệp, ghi chú thuyết trình, liên kết nhúng | Kiểm tra bản xuất cuối cùng; tạo bản sạch, chỉ chứa nội dung định chia sẻ. |

Không dùng một cam kết kiểu “đã đổi tên nên hoàn toàn an toàn”. Cần nói rõ đã thay gì, còn giữ gì và người xem được phép kết luận điều gì.

## 2. Bắt đầu từ điều cần chứng minh

Một hồ sơ năng lực không phải bản sao thu nhỏ của toàn bộ dự án. Trước khi dựng dữ liệu, xác định câu hỏi mà từng bằng chứng trả lời.

| Năng lực muốn thể hiện | Bằng chứng tối thiểu | Không cần mang theo |
|---|---|---|
| Làm rõ yêu cầu | Quy tắc có thứ tự xử lý và các trường hợp biên | Biên bản phỏng vấn nguyên văn, tên người phát biểu |
| Mô hình hóa quy trình | Luồng kiểm tra, trả bổ sung và giao đúng cấp duyệt | Ảnh màn hình thật có thông tin người dùng |
| Thiết kế nghiệm thu | Ca kiểm thử, kết quả mong đợi và liên kết tới quy tắc | Bản xuất toàn bộ công cụ quản lý lỗi |
| Đánh giá giá trị sau thay đổi | Công thức, mẫu số, số liệu minh họa và giới hạn kết luận | Chứng từ thật hoặc dữ liệu lương |
| Phân tích rủi ro chuyển đổi | Khóa mong đợi, khóa thực nhận, điều kiện kiểm tra lại | Toàn bộ danh mục người mua hoặc nhà cung cấp |

Tư duy này áp dụng được cho các hồ sơ khảo sát, BPMN, DMN, đặc tả, UAT và đối soát SQL: giữ cấu trúc giúp người xem hiểu quyết định; bỏ dữ liệu không cần cho quyết định đó.

### Những bất biến không được làm sai khi thay dữ liệu

“Bất biến” là điều phải còn đúng sau khi thay giá trị:

- Một mã phiếu phải chỉ cùng một phiếu trong các tài liệu liên quan.
- Đơn vị tiền phải nhất quán; trong bài này là đồng Việt Nam, không phải “triệu đồng” ở một bảng rồi “đồng” ở bảng khác.
- Ngưỡng quyết định phải nhất quán giữa mô tả, bảng quyết định và ca UAT.
- Thứ tự kiểm tra phải được giữ nguyên.
- Thời gian chờ không bị biến thành thời gian thao tác của nhân viên.
- Một lỗi cố ý dùng để minh họa phải được gắn nhãn là lỗi, không âm thầm sửa mất.
- Kết quả của nhóm đo thời gian và kết quả của nhóm kiểm tra chuyển đổi không được cộng thành một mẫu chung.

Ví dụ, đổi 19.000.000 đồng thành 21.000.000 đồng nhưng vẫn giữ kết quả “trưởng bộ phận duyệt” sẽ phá quy tắc. Giữ mỗi con số trông có vẻ hợp lý chưa đủ; phải giữ quan hệ giữa các con số.

## 3. Chốt quy tắc trước khi tạo bản ghi

### 3.1. Bối cảnh giả lập

BA khảo sát quy trình mua hàng, lập bảng quyết định và thiết kế ca UAT. Nhóm phát triển cấu hình luồng. Chủ quy trình duyệt chính sách. Hội đồng có thẩm quyền quyết định triển khai.

Quy tắc học tập:

1. Trước tiên, số tiền phải là **số nguyên dương**.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng: giám đốc duyệt.
4. Người đề nghị không được tự duyệt.

Đây là chính sách giả lập của tình huống, không phải ngưỡng mặc định áp dụng cho mọi doanh nghiệp.

### 3.2. Bảng quy tắc làm chuẩn đối chiếu

| Mã quy tắc | Điều kiện | Kết quả cần thể hiện |
|---|---|---|
| R01 | Số tiền không phải số nguyên dương, kể cả để trống | Báo lỗi số tiền; chưa giao cấp duyệt. |
| R02 | Số tiền hợp lệ, thiếu chứng từ | Trả bổ sung; chưa chọn trưởng bộ phận hay giám đốc. |
| R03 | Số tiền hợp lệ, đủ chứng từ, dưới 20.000.000 | Xác định cấp trưởng bộ phận. |
| R04 | Số tiền hợp lệ, đủ chứng từ, từ 20.000.000 | Xác định cấp giám đốc. |
| R05 | Người thực hiện phê duyệt trùng người đề nghị | Không cho tự duyệt. Không tự bịa một cấp thay thế khi chưa có chính sách xử lý. |

R01 và R02 là các bước kiểm tra trước R03/R04, không phải các hàng ngang hàng để chọn tùy ý. R05 là ràng buộc phân tách trách nhiệm: xác định được cấp duyệt không có nghĩa mọi người mang vai trò đó đều được duyệt phiếu của chính mình.

Nếu dùng BPMN, nhánh trả bổ sung nằm trước nhánh phân cấp. Nếu dùng DMN, hãy diễn đạt rõ các đầu vào và thứ tự quyết định để ca “đúng 20 triệu nhưng thiếu chứng từ” không bị giao thẳng cho giám đốc.

## 4. Dựng một bộ dữ liệu giả lập có thể kiểm tra

Các bảng dưới đây là dữ liệu dựng mới phục vụ học tập. Chúng không đại diện cho người thật, giao dịch thật hay thành tích của một dự án thực tế.

### 4.1. Quy ước chung

| Thành phần | Quy ước |
|---|---|
| Mã phiếu đo trước | B01 đến B04 |
| Mã phiếu đo sau | A01 đến A04 |
| Mã phiếu chuyển đổi | C01 đến C12, là một tập kiểm tra riêng |
| Số tiền | Số nguyên, đơn vị VND; dấu chấm trong bảng là phân cách hàng nghìn |
| Chứng từ | “Đủ” hoặc “Thiếu”; không đính kèm chứng từ thật |
| Cấp duyệt mong đợi | Suy từ R01–R04, không suy từ dữ liệu cũ đang sai |
| Người thực hiện duyệt | Chỉ cần mã giả lập để kiểm tra khác người đề nghị; không cần tên hoặc email |
| Thời gian chờ | Số giờ từ lúc phiếu đủ điều kiện vào hàng chờ duyệt đến lúc có quyết định duyệt |
| Nhãn kết quả | “Giả lập”, “mong đợi” hoặc “lỗi cố ý”, không ghi như kết quả triển khai thật |

Trong các bản ghi đo dưới đây, số tiền đều hợp lệ, chứng từ đều đủ và người đề nghị khác người duyệt. Bởi vậy có thể tập trung đo sai cấp mà không trộn lỗi đầu vào hay tự duyệt vào cùng một chỉ số.

### 4.2. Bộ đo thời gian chờ và tỷ lệ sai cấp

| Giai đoạn | Mã phiếu | Số tiền (VND) | Cấp đúng theo quy tắc | Cấp đã nhận trong mẫu | Chờ (giờ) | Sai cấp? |
|---|---|---:|---|---|---:|---|
| Trước | B01 | 8.000.000 | Trưởng bộ phận | Trưởng bộ phận | 8 | Không |
| Trước | B02 | 20.000.000 | Giám đốc | Trưởng bộ phận | 12 | Có |
| Trước | B03 | 19.000.000 | Trưởng bộ phận | Trưởng bộ phận | 10 | Không |
| Trước | B04 | 35.000.000 | Giám đốc | Giám đốc | 14 | Không |
| Sau | A01 | 8.000.000 | Trưởng bộ phận | Trưởng bộ phận | 5 | Không |
| Sau | A02 | 20.000.000 | Giám đốc | Giám đốc | 7 | Không |
| Sau | A03 | 19.000.000 | Trưởng bộ phận | Trưởng bộ phận | 6 | Không |
| Sau | A04 | 35.000.000 | Giám đốc | Giám đốc | 6 | Không |

Các số tiền lặp lại giúp so sánh cách áp dụng cùng quy tắc. Mã A và B là hai nhóm bản ghi riêng; không khẳng định đây là cùng một phiếu được quan sát hai lần.

**Định nghĩa phép đo:**

- Trung bình chờ = tổng số giờ chờ / số phiếu trong nhóm đo.
- Mức giảm = (trung bình trước − trung bình sau) / trung bình trước × 100%.
- Tỷ lệ sai cấp trong bài = số phiếu bị giao khác cấp mong đợi / số phiếu hợp lệ, đủ chứng từ đã được giao cấp trong nhóm × 100%.
- Mục tiêu học tập: giảm ít nhất 30% thời gian chờ trung bình.

Trong một dự án khác, cần thỏa thuận định nghĩa thời điểm bắt đầu/kết thúc và mẫu số trước khi đo. Không lấy phiếu đang chờ bổ sung chứng từ đưa vào mẫu số sai cấp rồi so sánh với nhóm chỉ gồm phiếu đã đủ điều kiện.

### 4.3. Ca biên để chứng minh dữ liệu không phá quy tắc

Tập V là bộ ca UAT độc lập, không đưa vào mẫu tính thời gian chờ ở trên.

| Mã ca | Số tiền (VND) | Chứng từ | Điều kiện thêm | Kết quả mong đợi |
|---|---:|---|---|---|
| V01 | 0 | Thiếu | Không | Lỗi số tiền trước; chưa chọn cấp, chưa xử lý như một phiếu hợp lệ cần bổ sung. |
| V02 | -10 | Đủ | Không | Lỗi số tiền; chưa giao duyệt. |
| V03 | 12.500,5 | Đủ | Số có phần thập phân | Lỗi vì không phải số nguyên; chưa giao duyệt. |
| V04 | Trống | Đủ | Không có giá trị tiền | Lỗi số tiền; không tự coi là 0. |
| V05 | 20.000.000 | Thiếu | Không | Trả bổ sung; chưa chọn cấp giám đốc. |
| V06 | 19.999.999 | Đủ | Người đề nghị khác người duyệt | Trưởng bộ phận duyệt. |
| V07 | 20.000.000 | Đủ | Người đề nghị khác người duyệt | Giám đốc duyệt. |
| V08 | 20.000.001 | Đủ | Người đề nghị khác người duyệt | Giám đốc duyệt. |
| V09 | 10.000.000 | Đủ | Người đề nghị cũng là người định thực hiện duyệt | Cấp theo giá trị là trưởng bộ phận nhưng phải chặn hành vi tự duyệt; cách chuyển tiếp cần chính sách riêng. |

Ca V03 cố ý vi phạm điều kiện đầu vào. Không làm tròn thành số nguyên để ca kiểm thử “đẹp” hơn. Tương tự, không đổi V05 thành “đủ chứng từ” chỉ để tất cả ca có cấp duyệt.

### 4.4. Giữ lỗi đối soát để thể hiện năng lực phát hiện lỗi

Tập chuyển đổi độc lập có danh sách khóa sau:

```text
Khóa mong đợi:
C01, C02, C03, C04, C05, C06, C07, C08, C09, C10, C11, C12

Khóa nhận được:
C01, C02, C03, C04, C05, C06, C07, C07, C08, C10, C11, C12
```

Cả hai phía đều có 12 dòng. Tuy nhiên, phía nhận có C07 hai lần và không có C09. Khi dựng lại dữ liệu cho portfolio, phải giữ hai sai lệch này, vì chúng là lý do cho quyết định hoãn chuyển đổi.

Không đổi mã theo số thứ tự từng dòng một cách máy móc. Cách đó có thể biến hai dòng C07 thành hai mã khác nhau và che mất lỗi trùng. Nếu có nhiều bảng liên quan, một khóa giả lập phải được dùng nhất quán ở bảng nguồn, bảng đích và bảng kết quả kiểm tra.

Điều kiện kiểm tra lại không chỉ là “đủ 12 dòng”: cần đủ 12 khóa duy nhất đúng danh sách, đúng đối tượng và đúng số liệu. Danh sách khóa trên chỉ chứng minh được phần khóa; nó chưa đủ để khẳng định mọi trường dữ liệu khác đã khớp.

## 5. Quy trình tạo bản portfolio sạch

### Bước 1: Chốt phạm vi và người được xem

Phân biệt bản dùng trong nội bộ, bản gửi cho một nhà tuyển dụng và bản đăng công khai. Đừng coi “gửi riêng” là không có rủi ro sao chép hoặc chuyển tiếp.

Nếu tài liệu thật chưa được phép chia sẻ, không xuất tài liệu đó rồi mới tìm cách che. Tạo một bản minh họa mới chỉ có thông tin cần thiết. Với bài này, mọi đầu vào đã là giả lập; không cần tìm hoặc đưa thêm hồ sơ thật vào.

### Bước 2: Lập danh mục nội dung cần giữ và cần bỏ

Trước khi viết, ghi rõ:

- Giữ: vấn đề, vai trò cá nhân, quy tắc, lựa chọn đã cân nhắc, bằng chứng kiểm thử, phép đo và giới hạn.
- Bỏ: tên tổ chức, tên cá nhân, chữ ký, ID giao dịch thật, URL nội bộ, tài khoản, tài liệu đính kèm không cần thiết.
- Dựng lại: bảng số liệu, sơ đồ, màn hình minh họa, bình luận UAT.
- Chưa được công bố: bất cứ nội dung nào còn vướng quyền chia sẻ hoặc chưa đánh giá được rủi ro.

Không đưa bảng nối mã thật với mã giả vào gói chia sẻ. Một bảng như vậy biến bản dùng mã thành bản có khả năng truy ngược trực tiếp.

### Bước 3: Tạo “hợp đồng dữ liệu” cho bản minh họa

Hợp đồng dữ liệu là bộ quy ước ngắn để người soạn các phần khác nhau không dùng dữ liệu mâu thuẫn:

- Tên đơn vị và vai trò giả lập.
- Kiểu dữ liệu, đơn vị tiền, độ chính xác thời gian.
- Phạm vi duy nhất của từng mã.
- Các quan hệ khóa giữa bảng.
- Ngưỡng, thứ tự điều kiện và những lỗi cố ý phải giữ.
- Chỉ số nào được tính từ tập nào.

Ví dụ: V05 luôn là phiếu 20.000.000 đồng thiếu chứng từ trong bảng UAT và trong lời giải thích. Không để phần mô tả nói “trả bổ sung” nhưng hình sơ đồ lại đánh dấu giám đốc đã nhận duyệt.

### Bước 4: Thay dữ kiện theo mục đích, không thay ngẫu nhiên

| Loại dữ kiện | Cách dựng phù hợp trong bài | Điều cần tránh |
|---|---|---|
| Mã phiếu | Mã mới theo tập B, A, V, C; giữ cùng mã cho cùng đối tượng | Tạo mã lại mỗi lần xuất bảng, làm mất liên kết |
| Số tiền | Chọn giá trị mới dưới ngưỡng, đúng ngưỡng và trên ngưỡng | Nhân mọi số tiền với một hệ số nhưng quên ngưỡng hoặc kết quả duyệt |
| Thời gian | Dùng số giờ chờ giả lập, không cần ngày giao dịch thật | Dịch ngày rồi tuyên bố đã loại hết nguy cơ nhận diện |
| Vai trò | Dùng “BA”, “nhóm phát triển”, “chủ quy trình”, “hội đồng” | Giữ chức danh độc nhất hoặc ngầm nhận quyền ký duyệt của người khác |
| Chứng từ | Dùng cờ Đủ/Thiếu và mô tả yêu cầu | Đính kèm hóa đơn thật chỉ để chứng minh trạng thái |
| Văn bản phỏng vấn | Viết mới ý kiến hư cấu thể hiện một bất đồng nghiệp vụ | Sao nguyên văn lời nói có thể nhận ra người phát biểu |
| Lỗi dữ liệu | Dựng lại trùng C07, thiếu C09 có chủ đích | Tự làm sạch lỗi rồi vẫn giữ kết luận “đã phát hiện lỗi” |

Không có yêu cầu phải giữ phân bố thống kê thật trong portfolio này. Nếu chỉ cần minh họa cách tính và cách lập luận, bộ dữ liệu nhỏ, rõ ràng và nhất quán tốt hơn bộ dữ liệu lớn khó kiểm chứng.

### Bước 5: Truy vết từ kết luận về bằng chứng

Một chuỗi truy vết gọn có thể là:

| Kết luận muốn trình bày | Bằng chứng giả lập | Giới hạn |
|---|---|---|
| Đã làm rõ thứ tự kiểm tra | R01, R02; V01 và V05 | Chỉ thể hiện quy tắc tình huống, không chứng minh đã khảo sát một tổ chức thật |
| Đã bao phủ ngưỡng duyệt | R03, R04; V06–V08 | Chưa chứng minh mọi phân quyền vận hành |
| Đã phân tích kết quả đo | B01–B04, A01–A04 và công thức | Mỗi nhóm chỉ có bốn phiếu |
| Đã phát hiện rủi ro chuyển đổi | Danh sách khóa C01–C12 và sai lệch C07/C09 | Chưa có bằng chứng đối soát mọi trường |
| Hiểu quyền quyết định | Bảng phân vai và khuyến nghị hoãn chuyển đổi | BA đề xuất; không tự nhận là người quyết định triển khai |

Giữ phần đóng góp cá nhân trung thực. Nếu một ví dụ là bài tập, hãy viết “tôi xây dựng bộ quy tắc và ca kiểm thử giả lập”, không viết “tôi đã giúp doanh nghiệp giảm thời gian duyệt” dựa trên số liệu dựng.

### Bước 6: Xuất bản sạch, không chỉ sửa bản gốc

Tạo bản chỉ chứa nội dung đã chọn. Kiểm tra tùy định dạng:

- Tài liệu và slide: comment, ghi chú, lịch sử sửa nếu người xem còn truy cập được, tác giả, ảnh nhúng, văn bản thay thế của ảnh.
- Bảng tính: sheet ẩn, hàng/cột ẩn, công thức tham chiếu ngoài, bảng tra, vùng đặt tên, liên kết và dữ liệu nguồn đi kèm.
- Ảnh và PDF: chữ còn đọc hoặc trích xuất được dưới lớp che, tab trình duyệt, thanh địa chỉ, hình đại diện, tên tệp và thông tin trong ảnh.
- Liên kết chia sẻ: đích đến có mở ra tài liệu gốc, phiên bản cũ, thư mục cha hay nguồn dữ liệu thật không; quyền xem có đúng đối tượng không.

Xuất PDF không tự bảo đảm rằng tài liệu sạch. Che bằng một lớp hình cũng không tương đương xóa nội dung. Cách an toàn hơn cho bài tập là dựng tài liệu mới từ dữ liệu giả lập rồi kiểm tra chính bản cuối cùng người xem sẽ nhận.

### Bước 7: Kiểm tra hai cổng trước khi chia sẻ

**Cổng A: thông tin được phép xuất hiện**

- Không còn định danh thật, nội dung truy cập hay dữ kiện không cần thiết.
- Không còn bảng nối về dữ liệu thật.
- Không còn nội dung ẩn hoặc liên kết vô tình mở rộng phạm vi xem.
- Không mô tả tài liệu giả lập như kết quả của một khách hàng thật.

**Cổng B: dữ liệu còn chứng minh đúng điều muốn nói**

- Mọi bản ghi hợp lệ có số tiền nguyên dương.
- Phiếu thiếu chứng từ chưa bị chọn cấp duyệt.
- Đúng 20.000.000 đồng, đủ chứng từ thì thuộc cấp giám đốc.
- Người đề nghị không tự duyệt.
- Khóa và quan hệ giữa các tài liệu khớp nhau.
- Mẫu số, đơn vị, công thức và lỗi cố ý được giữ đúng.
- Kết luận không vượt quá bằng chứng.

Nếu A không đạt, chưa chia sẻ. Nếu B không đạt, bản minh họa chưa dùng được để chứng minh năng lực BA, dù đã bỏ hết tên thật.

## 6. Trình bày số liệu mà không biến giả lập thành thành tích

Với bộ đo ở mục 4.2:

```text
Trung bình trước = (8 + 12 + 10 + 14) / 4 = 11 giờ
Trung bình sau   = (5 + 7 + 6 + 6) / 4 = 6 giờ

Mức giảm = (11 - 6) / 11 × 100% ≈ 45,45%

Tỷ lệ sai cấp trước = 1 / 4 × 100% = 25%
Tỷ lệ sai cấp sau   = 0 / 4 × 100% = 0%
```

Mức giảm trong mẫu đạt mục tiêu ít nhất 30%. Tuy nhiên:

- Hai nhóm nhỏ không đủ để suy rộng hiệu quả cho toàn bộ hoạt động.
- Không có dữ liệu về các yếu tố khác để kết luận chắc chắn thay đổi luồng là nguyên nhân duy nhất.
- Chờ ít hơn 5 giờ trung bình không đồng nghĩa nhân viên làm ít hơn 5 giờ. Không quy toàn bộ phần giảm thành tiết kiệm lương.
- Không có lỗi sai cấp trong bốn phiếu sau không chứng minh hệ thống không bao giờ sai cấp.
- UAT phần duyệt đạt không xóa lỗi chuyển đổi C07/C09.

**Cách viết phù hợp:**

> Bản minh họa dùng dữ liệu giả lập. Tôi xây dựng bảng quy tắc, ca biên và cách đối soát. Trong mẫu bốn phiếu mỗi giai đoạn, trung bình chờ giảm từ 11 xuống 6 giờ, khoảng 45,45%; sai cấp giảm từ 1/4 xuống 0/4. Đây là minh họa cách phân tích, không phải cam kết hiệu quả thực tế. Tôi đề xuất hoãn chuyển đổi vì C07 trùng và C09 thiếu; quyết định triển khai thuộc hội đồng có thẩm quyền.

Một bản portfolio tốt có thể thừa nhận “chưa đủ bằng chứng”. Đây là dấu hiệu biết giới hạn kết luận, không phải điểm yếu cần che đi bằng số liệu đẹp.

## 7. Bài thực hành: làm sạch một trang portfolio giả lập

### Đề bài

Chỉ sử dụng dữ liệu và quy tắc trong bài này. Không lấy hồ sơ thật, không liên hệ bất kỳ ai và không cần truy cập hệ thống ngoài.

Bạn nhận đoạn nháp sau:

> Tôi tự phê duyệt chính sách và triển khai hệ thống. Sau thay đổi, doanh nghiệp tiết kiệm 45,45% chi phí lương. Phiếu 20 triệu thiếu chứng từ được gửi ngay cho giám đốc. Chuyển đổi đủ 12 dòng nên có thể triển khai; dữ liệu đã đổi tên nên hoàn toàn vô danh.

Hãy tạo bản portfolio một trang gồm:

1. Nhãn “tình huống và dữ liệu giả lập”, vấn đề và vai trò cá nhân.
2. Một bảng ba cột: dữ kiện cần giữ, dữ kiện phải bỏ hoặc dựng lại, lý do.
3. Một đoạn mô tả quy tắc, có thứ tự số tiền → chứng từ → cấp duyệt và ràng buộc không tự duyệt.
4. Ít nhất ba ca đối chiếu, trong đó có số tiền không hợp lệ, phiếu 20 triệu thiếu chứng từ và phiếu 20 triệu đủ chứng từ.
5. Hai chỉ số từ hai nhóm đo: thời gian chờ trung bình và tỷ lệ sai cấp; ghi rõ mẫu số.
6. Một nhận xét về C07/C09, điều kiện kiểm tra lại và phạm vi quyết định thuộc BA.
7. Một ghi chú về giới hạn kết luận và một checklist kiểm tra bản xuất.

Không gộp chín ca V hoặc mười hai phiếu C vào tám bản ghi A/B để tăng kích thước mẫu đo. Không “sửa” C07/C09 trong bảng rồi vẫn dùng lỗi cũ làm lý do hoãn.

### Tự đối chiếu

Một bài đạt cần thể hiện:

| Điểm kiểm tra | Nội dung mong đợi |
|---|---|
| Vai trò | BA khảo sát, lập quy tắc, thiết kế UAT và đưa khuyến nghị; nhóm phát triển cấu hình; chủ quy trình duyệt chính sách; hội đồng quyết định triển khai. |
| Đầu vào | Số tiền phải là số nguyên dương trước khi xử lý chứng từ và phân cấp. |
| Chứng từ tại ngưỡng | Phiếu 20.000.000 đồng thiếu chứng từ trả bổ sung, chưa giao giám đốc. |
| Biên duyệt | Phiếu 20.000.000 đồng hợp lệ, đủ chứng từ thuộc cấp giám đốc; vẫn phải ngăn tự duyệt. |
| Phép đo | 11 giờ trước, 6 giờ sau, giảm khoảng 45,45%; sai cấp 25% trước, 0% sau trong mẫu bốn phiếu mỗi nhóm. |
| Chuyển đổi | Đủ dòng nhưng chỉ có 11 khóa duy nhất, C07 trùng và C09 thiếu. Đề xuất hoãn chuyển cho tới khi đủ 12 khóa đúng và kiểm tra đối tượng, số liệu. |
| Giới hạn | Không suy ra tiết kiệm lương; không suy rộng từ mẫu nhỏ; không trình bày số liệu giả lập như thành tích thật. |
| Chia sẻ | Kiểm tra cả nội dung hiển thị, nội dung ẩn, liên kết và phạm vi truy cập của bản cuối. Đổi tên không bảo đảm vô danh. |

Có thể nghiệm thu riêng phần duyệt nếu tiêu chí của phần đó đã đạt và phạm vi được ghi rõ. Điều này không đồng nghĩa đã chấp nhận chuyển đổi hoặc đã có quyết định triển khai toàn bộ.

## 8. Checklist dùng lại cho hồ sơ tiếp theo

Trước khi dùng một minh họa trong phỏng vấn hoặc portfolio, tự trả lời:

- Người xem biết đây là dữ liệu thật đã được phép dùng hay là dữ liệu giả lập chưa?
- Tôi có thật sự cần từng cột, từng ảnh và từng liên kết đang giữ không?
- Mã định danh, khóa và đơn vị có nhất quán giữa mọi phần không?
- Tôi có giữ được ngưỡng, thứ tự quy tắc, ca biên và lỗi cần minh họa không?
- Số liệu có tính lại được từ những bản ghi đã đưa ra không?
- Tôi đã phân biệt đóng góp cá nhân, công việc của nhóm và thẩm quyền phê duyệt chưa?
- Tôi có nói rõ điều chưa thể kết luận không?
- Bản cuối có còn nội dung ẩn, phiên bản hoặc liên kết vượt phạm vi chia sẻ không?

Mục tiêu không phải làm cho hồ sơ giống tài liệu thật nhất. Mục tiêu là tạo bằng chứng đủ rõ để người khác đánh giá tư duy BA, mà không phải đánh đổi sự tin cậy hoặc thông tin nhạy cảm.
