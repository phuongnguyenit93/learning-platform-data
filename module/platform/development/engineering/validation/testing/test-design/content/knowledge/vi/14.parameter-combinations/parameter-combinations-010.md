# Thiết kế ma trận cấu hình, nền tảng hoặc quyền truy cập

Một chức năng có thể hoạt động trong nhiều cấu hình, nền tảng hoặc ngữ cảnh quyền khác nhau. Ví dụ, ứng dụng chạy trên nhiều hệ điều hành và trình duyệt; API có nhiều phiên bản xác thực; một tài nguyên có thể được truy cập bởi nhiều vai trò với các quyền khác nhau. Mỗi yếu tố có nhiều giá trị, và sự kết hợp giữa chúng có thể làm thay đổi hành vi.

Nếu kiểm tra mọi tổ hợp, số lượng test có thể tăng rất nhanh. Nếu chỉ chọn vài cấu hình quen thuộc, nhóm có thể bỏ sót lỗi chỉ xuất hiện khi hai hoặc nhiều yếu tố tương tác. Thiết kế ma trận tham số giúp chọn các tổ hợp có mục tiêu, đo được mức bao phủ và ưu tiên các kết hợp có rủi ro cao.

Bài học này trình bày cách xác định yếu tố và giá trị, lập ma trận đầy đủ hoặc rút gọn, dùng pairwise và t-wise, xử lý ràng buộc, thiết kế ma trận nền tảng và quyền truy cập, đồng thời giữ khả năng truy vết từ yêu cầu đến từng lần chạy.

Sau bài học, người học có thể:

- Xác định yếu tố (factor), giá trị (level), cấu hình và kết quả cần quan sát.
- Tính số tổ hợp khi kiểm thử toàn bộ và nhận biết khi nào cần rút gọn.
- Chọn pairwise, t-wise hoặc kiểm thử toàn bộ dựa trên rủi ro.
- Xây dựng ma trận nền tảng, phiên bản, cấu hình và quyền truy cập.
- Mô hình hóa tổ hợp không hợp lệ hoặc bị ràng buộc.
- Đo mức bao phủ, ghi nhận kết quả và truy vết tổ hợp tới yêu cầu.

## 1. Ma trận kết hợp tham số là gì?

Một ma trận kết hợp tham số (parameter combination matrix) liệt kê các tổ hợp giá trị của nhiều yếu tố đầu vào hoặc điều kiện môi trường. Mỗi hàng đại diện cho một cấu hình cần kiểm thử; mỗi cột đại diện cho một yếu tố.

Ví dụ, một ứng dụng web có thể phụ thuộc vào:

- Hệ điều hành: Windows, macOS.
- Trình duyệt: Chrome, Firefox.
- Vai trò: Viewer, Editor.
- MFA: tắt, bật.

Một hàng như `Windows + Chrome + Editor + MFA bật` là một tổ hợp cấu hình. Test chạy trên tổ hợp đó cần xác định hành vi mong đợi: ứng dụng khởi chạy được, người dùng đăng nhập được, và quyền Editor được thực thi đúng.

### 1.1. Các khái niệm cơ bản

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Factor (yếu tố) | Một chiều có thể thay đổi và ảnh hưởng đến hành vi | Hệ điều hành |
| Level (giá trị) | Một giá trị cụ thể của yếu tố | Windows, macOS |
| Combination (tổ hợp) | Một lựa chọn giá trị cho mỗi yếu tố | Windows + Chrome + Viewer + MFA tắt |
| Constraint (ràng buộc) | Quy tắc loại bỏ hoặc giới hạn tổ hợp | Admin bắt buộc bật MFA |
| Expected result | Hành vi phải quan sát được với tổ hợp đó | Đăng nhập thành công, quyền đúng |
| Coverage (bao phủ) | Mức độ các yếu tố, cặp hoặc tổ hợp đã được kiểm tra | Mọi cặp giá trị giữa hai yếu tố xuất hiện ít nhất một lần |

Không phải mọi yếu tố đều là tham số mà người dùng nhập. Hệ điều hành, phiên bản trình duyệt, cấu hình máy chủ, feature flag, vai trò và trạng thái MFA cũng là yếu tố có thể đưa vào ma trận.

### 1.2. Khi nào nên dùng ma trận?

Ma trận hữu ích khi:

- Sản phẩm hỗ trợ nhiều hệ điều hành, trình duyệt, thiết bị hoặc phiên bản.
- Một chức năng có nhiều cấu hình, feature flag hoặc nhà cung cấp tích hợp.
- Hành vi phụ thuộc vào vai trò, quyền, loại tài nguyên hoặc trạng thái xác thực.
- Có nhiều lựa chọn nghiệp vụ kết hợp như loại khách hàng, phương thức thanh toán và khu vực.
- Cần chứng minh một tập cấu hình đã được kiểm tra trước khi phát hành.

Nếu chỉ có một điều kiện đơn giản với một vài giá trị, bảng quyết định hoặc phân lớp tương đương có thể đủ. Ma trận kết hợp phát huy giá trị khi nhiều yếu tố có thể tương tác.

## 2. Xác định yếu tố và giá trị

Chất lượng ma trận phụ thuộc vào việc chọn đúng yếu tố. Nếu bỏ sót một yếu tố quan trọng, thuật toán pairwise cũng không thể tạo ra độ bao phủ cho yếu tố đó.

### 2.1. Tìm yếu tố từ yêu cầu và kiến trúc

Có thể rà soát các nguồn sau:

- Yêu cầu sản phẩm và tiêu chí chấp nhận.
- Ma trận nền tảng được hỗ trợ.
- Hợp đồng API và phiên bản giao thức.
- Cấu hình triển khai và feature flag.
- Cơ chế xác thực, vai trò và quyền.
- Dữ liệu hoặc trạng thái có thể thay đổi hành vi.
- Lịch sử lỗi và các tích hợp từng phát sinh vấn đề.

Đặt câu hỏi: “Nếu giá trị của yếu tố này thay đổi, hành vi, khả năng tương thích hoặc kết quả mong đợi có thể thay đổi không?” Nếu có, yếu tố đó có thể cần xuất hiện trong ma trận.

### 2.2. Chọn mức chi tiết phù hợp

Không nên tạo một factor quá rộng nếu các giá trị bên trong có hành vi khác nhau. Ví dụ, `Browser=Chromium-based` có thể gộp Chrome và Edge nếu chúng thực sự dùng cùng đường xử lý và cùng mức hỗ trợ. Nhưng nếu sản phẩm có tích hợp riêng hoặc lỗi lịch sử khác nhau, cần tách chúng.

Ngược lại, không nên tách những yếu tố không tạo khác biệt hành vi. Mỗi factor bổ sung làm tăng số tổ hợp và chi phí bảo trì. Hãy ghi căn cứ khi gộp hoặc tách.

### 2.3. Giá trị phải đại diện và có thể kiểm thử

Với một factor có nhiều phiên bản, không nhất thiết liệt kê mọi phiên bản nếu chính sách hỗ trợ cho phép nhóm tương đương. Có thể chọn:

- Phiên bản tối thiểu còn được hỗ trợ.
- Phiên bản mới nhất được hỗ trợ.
- Phiên bản có thay đổi lớn hoặc có lịch sử lỗi.
- Một phiên bản đại diện cho từng họ nền tảng.

Việc chọn phải phù hợp với chính sách hỗ trợ thực tế. Không đưa phiên bản đã hết hỗ trợ vào ma trận phát hành như thể sản phẩm còn cam kết tương thích, trừ khi mục tiêu là kiểm tra hành vi từ chối hoặc khả năng chuyển đổi.

### 2.4. Mẫu định nghĩa yếu tố

| Factor ID | Yếu tố | Các giá trị | Nguồn/căn cứ | Ghi chú |
|---|---|---|---|---|
| F-OS | Hệ điều hành | Windows, macOS | Ma trận nền tảng được hỗ trợ | Xác định phiên bản cụ thể trong môi trường chạy |
| F-BROWSER | Trình duyệt | Chrome, Firefox | Yêu cầu tương thích web | Ghi phiên bản trình duyệt |
| F-ROLE | Vai trò | Viewer, Editor | Ma trận phân quyền | Dùng tài khoản kiểm thử riêng |
| F-MFA | MFA | Tắt, bật | Cấu hình xác thực | Khi bật, dùng tài khoản có thể hoàn tất bước MFA |

Mỗi factor cần có tên, danh sách level, nguồn xác nhận và cách thiết lập trong môi trường. Tránh dùng các tên mơ hồ như `Config A`, `Mode 1` hoặc `Type B` mà không giải thích.

## 3. Kiểm thử toàn bộ tổ hợp (full factorial)

Full factorial tạo một test cho mọi tổ hợp có thể có của các factor. Nếu factor thứ nhất có (L_1) level, factor thứ hai có (L_2) level và tiếp tục như vậy, số tổ hợp là:

\[
N = \prod_{i=1}^{k} L_i
\]

Trong đó `k` là số factor và `L_i` là số level của factor thứ `i`.

Ví dụ, 4 factor nhị phân có:

\[
2 \times 2 \times 2 \times 2 = 16
\]

Nếu có 5 factor với lần lượt 3, 3, 2, 2 và 4 level, số tổ hợp là:

\[
3 \times 3 \times 2 \times 2 \times 4 = 144
\]

Số lượng tăng theo phép nhân, không phải phép cộng. Đây là lý do ma trận cần được thiết kế có chủ đích.

### 3.1. Khi nào full factorial phù hợp?

- Số factor và level nhỏ, chi phí chạy thấp.
- Mọi tổ hợp đều có ý nghĩa và đều được hỗ trợ.
- Hậu quả của lỗi tương tác cao, chẳng hạn quyền tài chính hoặc dữ liệu nhạy cảm.
- Cần chứng minh tất cả tổ hợp đã được kiểm tra.
- Các tổ hợp có phụ thuộc phức tạp mà phương pháp rút gọn khó đảm bảo.

Full factorial cũng hữu ích ở cấp unit test hoặc test mô hình thuần túy, nơi mỗi tổ hợp có thể chạy nhanh và không cần dựng môi trường thật.

### 3.2. Khi nào full factorial không thực tế?

Nếu một ứng dụng hỗ trợ 6 trình duyệt, 5 hệ điều hành, 4 loại tài khoản, 3 phương thức xác thực và 4 khu vực, toàn bộ tích có thể lên đến hàng nghìn tổ hợp. Việc dựng và chạy tất cả trên thiết bị thật có thể tốn thời gian, chi phí và khó bảo trì.

Khi đó, có thể dùng pairwise hoặc t-wise để bao phủ tương tác ở bậc thấp, sau đó bổ sung các tổ hợp rủi ro cao bằng kiểm thử chuyên biệt.

## 4. Pairwise: bao phủ mọi cặp giá trị

Pairwise testing là kỹ thuật chọn một tập nhỏ các tổ hợp sao cho với mọi cặp factor, mọi cặp level hợp lệ giữa chúng đều xuất hiện ít nhất một lần.

Ví dụ, với factor `OS`, `Browser`, `Role` và `MFA`, pairwise bảo đảm:

- Mỗi cặp OS-Browser cần kiểm tra đều xuất hiện.
- Mỗi cặp OS-Role cần kiểm tra đều xuất hiện.
- Mỗi cặp OS-MFA cần kiểm tra đều xuất hiện.
- Tương tự cho Browser-Role, Browser-MFA và Role-MFA.

Pairwise dựa trên giả thuyết thực dụng rằng nhiều lỗi cấu hình phát sinh từ tương tác giữa hai yếu tố. Đây là cách giảm số test, không phải bằng chứng rằng mọi lỗi đều được phát hiện.

### 4.1. Ma trận minh họa 4 factor nhị phân

Giả sử cả bốn yếu tố đều có hai giá trị và mọi tổ hợp đều được hỗ trợ:

- OS: Windows (W), macOS (M).
- Browser: Chrome (C), Firefox (F).
- Role: Viewer (V), Editor (E).
- MFA: tắt (0), bật (1).

Full factorial cần 16 tổ hợp. Ma trận pairwise sau dùng 8 tổ hợp:

| Test | OS | Browser | Role | MFA |
|---|---|---|---|---|
| CFG-01 | Windows | Chrome | Viewer | Tắt |
| CFG-02 | Windows | Chrome | Editor | Bật |
| CFG-03 | Windows | Firefox | Viewer | Bật |
| CFG-04 | Windows | Firefox | Editor | Tắt |
| CFG-05 | macOS | Chrome | Viewer | Bật |
| CFG-06 | macOS | Chrome | Editor | Tắt |
| CFG-07 | macOS | Firefox | Viewer | Tắt |
| CFG-08 | macOS | Firefox | Editor | Bật |

Với ma trận này, mọi cặp level giữa hai factor đều xuất hiện. Ví dụ, Windows kết hợp với Chrome và Firefox; Viewer kết hợp với MFA tắt và bật; Editor cũng kết hợp với cả hai trạng thái MFA.

*Ma trận là ví dụ pairwise cho bốn factor nhị phân không có ràng buộc. Nếu sản phẩm có ràng buộc hoặc level khác, cần sinh và xác minh ma trận theo mô hình thực tế.*

### 4.2. Expected result phải được xác định theo từng yếu tố

Ma trận chỉ cho biết cấu hình nào được chạy. Nó chưa tự mô tả kết quả mong đợi. Với ví dụ này, giả sử:

- Mọi cặp OS-Browser trong ma trận đều được hỗ trợ và ứng dụng hiển thị được.
- Viewer đăng nhập được, xem dữ liệu được nhưng không được chỉnh sửa.
- Editor đăng nhập được, xem và chỉnh sửa dữ liệu được.
- MFA tắt thì đăng nhập không yêu cầu bước xác minh thứ hai.
- MFA bật thì đăng nhập phải hoàn tất bước xác minh thứ hai.

Mỗi lần chạy cần xác minh cả khả năng tương thích nền tảng và hành vi quyền. Nếu chỉ ghi “ứng dụng mở được” thì ma trận chưa kiểm tra được quyền truy cập.

### 4.3. Pairwise không bảo đảm tương tác ba hoặc bốn chiều

Một lỗi có thể chỉ xuất hiện khi đồng thời có Windows, Firefox, Editor và MFA bật. Pairwise bảo đảm từng cặp giá trị xuất hiện, nhưng không bảo đảm mọi tổ hợp bốn chiều đều xuất hiện.

Vì vậy, cần bổ sung tổ hợp cụ thể nếu:

- Có lịch sử lỗi chỉ xuất hiện ở một cấu hình nhiều yếu tố.
- Một luồng bảo mật phụ thuộc đồng thời vào vai trò, MFA và loại tài nguyên.
- Một feature flag chỉ tương tác với một nền tảng hoặc phiên bản cụ thể.
- Một thay đổi lớn làm tăng rủi ro cho một nhóm tổ hợp.

## 5. T-wise: bao phủ tổ hợp từ t yếu tố trở lên

T-wise testing mở rộng ý tưởng pairwise. Với `t=2` là pairwise; `t=3` là three-wise; `t=4` là four-wise. Mục tiêu là mọi tổ hợp level hợp lệ của mọi nhóm `t` factor đều xuất hiện ít nhất một lần.

| Kỹ thuật | Điều được bao phủ | Khi nên cân nhắc |
|---|---|---|
| 1-wise | Mỗi level của từng factor xuất hiện | Kiểm tra cơ bản, giá trị đại diện |
| Pairwise (2-wise) | Mọi cặp level giữa hai factor | Nhiều cấu hình, rủi ro tương tác hai chiều |
| 3-wise | Mọi bộ ba level giữa ba factor | Lỗi có thể phụ thuộc ba điều kiện cùng lúc |
| 4-wise | Mọi bộ bốn level | Luồng có nhiều điều kiện liên kết và rủi ro cao |
| Full factorial | Toàn bộ tổ hợp | Không gian nhỏ hoặc yêu cầu bao phủ đầy đủ |

Tăng `t` thường làm số tổ hợp tăng. Không cần chọn `t` cao cho mọi factor. Có thể áp dụng pairwise rộng cho ma trận tổng thể và three-wise cho nhóm yếu tố có liên quan trực tiếp đến một chức năng quan trọng.

### 5.1. Chọn bậc bao phủ theo rủi ro

Ví dụ:

- OS-Browser: pairwise có thể phù hợp cho kiểm tra tương thích chung.
- Role-Action-Resource sensitivity: cần bao phủ ba chiều hoặc bảng quyết định vì quyền truy cập phụ thuộc đồng thời vào chúng.
- MFA-Role-Region-Identity provider: cân nhắc three-wise hoặc test chuyên biệt nếu có luồng xác thực nhạy cảm.
- Một tổ hợp từng gây mất dữ liệu: kiểm thử trực tiếp tổ hợp đó dù đã có pairwise.

T-wise không thay thế việc phân tích nghiệp vụ. Một tổ hợp hiếm nhưng có hậu quả nghiêm trọng vẫn cần được kiểm tra riêng.

## 6. Ràng buộc giữa các yếu tố

Trong thực tế, không phải mọi tổ hợp đều hợp lệ hoặc có thể triển khai.

Ví dụ:

- Một trình duyệt không được hỗ trợ trên một hệ điều hành cụ thể.
- Môi trường production không cho phép bật debug mode.
- Vai trò quản trị viên bắt buộc bật MFA.
- Một phương thức xác thực chỉ khả dụng ở một khu vực.
- Một phiên bản API không hỗ trợ một tính năng mới.

Các quy tắc này được gọi là constraint. Khi sinh ma trận, cần đưa constraint vào mô hình để tránh tạo tổ hợp không thể chạy hoặc không có ý nghĩa.

### 6.1. Phân loại ràng buộc

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| Tổ hợp không hỗ trợ | Safari trên nền tảng không nằm trong ma trận hỗ trợ | Loại khỏi tập cấu hình được yêu cầu kiểm thử hoặc kiểm tra thông báo không hỗ trợ nếu cần |
| Điều kiện bắt buộc | Admin phải bật MFA | Chỉ cho phép tổ hợp Admin + MFA bật |
| Điều kiện loại trừ | Production không được bật debug | Cấm tổ hợp Production + Debug bật |
| Phụ thuộc phiên bản | Tính năng X chỉ có từ API v2 | Chỉ cho phép X bật khi API v2 |
| Điều kiện dữ liệu | Một quyền chỉ áp dụng cho tài nguyên thuộc tổ chức | Thiết lập dữ liệu phù hợp trước khi chạy |

### 6.2. Không nhầm tổ hợp không hợp lệ với lỗi cần kiểm thử

Có hai mục tiêu khác nhau:

1. **Kiểm thử cấu hình hợp lệ:** chỉ chạy các tổ hợp được phép và xác minh hành vi.
2. **Kiểm thử xác thực cấu hình:** cố ý đưa một tổ hợp bị cấm để xác minh hệ thống từ chối, giải thích đúng và không khởi chạy cấu hình sai.

Ví dụ Admin + MFA tắt có thể không phải cấu hình triển khai hợp lệ. Tuy nhiên, API quản trị cấu hình vẫn cần test rằng nó từ chối yêu cầu tạo cấu hình này. Đừng âm thầm loại bỏ trường hợp invalid nếu mục tiêu là kiểm tra bộ xác thực cấu hình.

### 6.3. Pairwise khi có constraint

Constraint có thể làm một số cặp level không thể xuất hiện. Ví dụ, nếu Admin bắt buộc MFA bật, cặp `Role=Admin + MFA=Off` không phải cặp hợp lệ và không nằm trong mẫu số bao phủ hợp lệ.

Khi dùng công cụ sinh ma trận có constraint:

- Ghi rõ constraint bằng biểu thức hoặc quy tắc có thể kiểm tra.
- Xác minh không có hàng vi phạm constraint.
- Xác minh mọi cặp hợp lệ đều được bao phủ.
- Ghi các cặp không thể xuất hiện và lý do.
- Không báo 100% pairwise nếu công cụ chỉ tạo ma trận mà chưa kiểm tra coverage.

## 7. Thiết kế ma trận nền tảng và cấu hình

Ma trận nền tảng thường kết hợp hệ điều hành, trình duyệt, thiết bị, phiên bản, độ phân giải hoặc môi trường triển khai. Mục tiêu là kiểm tra sản phẩm hoạt động trong phạm vi được cam kết.

### 7.1. Chọn factor cho ma trận nền tảng

Ví dụ các factor:

| Factor | Level ví dụ | Cần xác định |
|---|---|---|
| Hệ điều hành | Windows, macOS, Linux, iOS, Android | Phiên bản và kiến trúc CPU |
| Trình duyệt | Chrome, Firefox, Safari, Edge | Phiên bản được hỗ trợ và engine |
| Thiết bị | Desktop, tablet, phone | Kích thước màn hình, cảm ứng, bộ nhớ |
| Locale | vi-VN, en-US, ja-JP | Định dạng ngày, số, tiền và ngôn ngữ |
| Network | Wi-Fi ổn định, mạng chậm, mất kết nối | Băng thông, độ trễ và khả năng phục hồi |
| Feature flag | Bật, tắt | Phạm vi người dùng và cấu hình rollout |
| API version | v1, v2 | Tương thích và hành vi từng phiên bản |

Không nên gộp thiết bị với hệ điều hành nếu mục tiêu cần phân biệt hành vi cảm ứng, bộ nhớ hoặc kích thước màn hình. Cũng không nên xem locale chỉ là ngôn ngữ; nó có thể ảnh hưởng định dạng ngày, số thập phân và tiền tệ.

### 7.2. Ma trận nền tảng theo mức ưu tiên

Một cách thực tế là chia cấu hình thành các nhóm:

- **Bắt buộc:** tổ hợp đại diện cho nền tảng phổ biến và được cam kết hỗ trợ.
- **Biên hỗ trợ:** phiên bản tối thiểu, phiên bản mới nhất hoặc cấu hình có khác biệt lớn.
- **Rủi ro cao:** tổ hợp có lịch sử lỗi hoặc tác động đến luồng quan trọng.
- **Bổ sung theo pairwise:** các tổ hợp còn lại được chọn để bao phủ các cặp yếu tố.

Nhóm bắt buộc và rủi ro cao cần được giữ lại ngay cả khi thuật toán pairwise không chọn chúng.

### 7.3. Expected result trong ma trận nền tảng

Không phải mọi tổ hợp đều chỉ có kết quả “Pass”. Cần xác định các tiêu chí quan sát phù hợp:

- Ứng dụng tải và hiển thị đúng.
- Điều hướng, biểu mẫu và thao tác chính hoạt động.
- Dữ liệu không bị thay đổi do locale hoặc encoding.
- Không có lỗi console hoặc lỗi giao diện nghiêm trọng thuộc phạm vi.
- Tính năng được hỗ trợ hoạt động đúng; tính năng không hỗ trợ được ẩn hoặc báo rõ theo hợp đồng.
- Hành vi khi mạng chậm hoặc mất kết nối phù hợp chính sách retry và phục hồi.

Ghi kết quả theo từng tổ hợp, phiên bản và môi trường để có thể tái tạo lỗi.

## 8. Thiết kế ma trận quyền truy cập

Kiểm thử quyền truy cập cần xem xét nhiều yếu tố cùng lúc: vai trò, hành động, loại tài nguyên, quan hệ sở hữu, trạng thái tài nguyên, mức nhạy cảm và trạng thái xác thực bổ sung.

### 8.1. Xác định các yếu tố quyền

Ví dụ một ứng dụng quản lý tài liệu có:

| Factor | Level | Câu hỏi cần xác minh |
|---|---|---|
| Role | Admin, Editor, Viewer | Người dùng có vai trò nào? |
| Action | Read, Update, Delete | Hành động nào được yêu cầu? |
| Resource sensitivity | Standard, Restricted | Tài nguyên có yêu cầu bảo vệ bổ sung không? |
| MFA | Verified, Not verified | Bước xác minh thứ hai đã hoàn tất chưa? |
| Ownership | Own, Other team | Tài nguyên thuộc phạm vi nào? |
| Resource state | Draft, Published, Archived | Trạng thái hiện tại có cho phép hành động không? |

Không nhất thiết đưa mọi factor vào một ma trận duy nhất. Có thể chia thành các ma trận liên quan đến quyền cơ bản, quyền theo sở hữu, trạng thái tài nguyên và xác thực tăng cường.

### 8.2. Bảng quyền cơ bản

Giả sử chính sách cơ bản:

| Vai trò | Read | Update | Delete |
|---|---|---|---|
| Admin | Cho phép | Cho phép | Cho phép |
| Editor | Cho phép | Cho phép | Từ chối |
| Viewer | Cho phép | Từ chối | Từ chối |

Bảng này là một decision table cho hai yếu tố Role và Action. Nó xác định expected result trước khi thêm các yếu tố khác.

### 8.3. Thêm điều kiện tài nguyên nhạy cảm và MFA

Giả sử quy tắc bổ sung: tài nguyên `Restricted` yêu cầu MFA đã xác minh; nếu MFA chưa xác minh thì mọi hành động bị từ chối. Khi MFA đã xác minh hoặc tài nguyên là `Standard`, quyền được quyết định theo bảng vai trò.

Để tránh mơ hồ, quy tắc ưu tiên là:

1. Nếu tài nguyên Restricted và MFA chưa xác minh, từ chối với lý do cần MFA.
2. Nếu qua điều kiện MFA, kiểm tra Role-Action theo bảng quyền cơ bản.
3. Nếu vai trò không có quyền, từ chối theo quyền.

### 8.4. Các tổ hợp cần kiểm tra có mục tiêu

| Test | Role | Action | Resource | MFA | Kết quả mong đợi |
|---|---|---|---|---|---|
| ACL-01 | Admin | Read | Standard | Not verified | Cho phép theo quyền cơ bản |
| ACL-02 | Editor | Update | Standard | Not verified | Cho phép |
| ACL-03 | Viewer | Update | Standard | Verified | Từ chối do vai trò không có quyền |
| ACL-04 | Editor | Update | Restricted | Not verified | Từ chối, yêu cầu MFA |
| ACL-05 | Editor | Update | Restricted | Verified | Cho phép |
| ACL-06 | Viewer | Read | Restricted | Verified | Cho phép |
| ACL-07 | Viewer | Delete | Restricted | Verified | Từ chối do vai trò không có quyền |
| ACL-08 | Admin | Delete | Restricted | Not verified | Từ chối, yêu cầu MFA dù là Admin |

Các trường hợp ACL-04 và ACL-08 xác minh điều kiện MFA có ưu tiên trước quyền vai trò. ACL-05 và ACL-07 xác minh sau khi qua MFA, quyền vẫn phải được áp dụng. Đây là các tổ hợp tương tác quan trọng cần giữ lại ngay cả khi ma trận chung được rút gọn.

### 8.5. Kiểm tra quyền âm tính và không rò rỉ dữ liệu

Khi từ chối quyền, cần xác minh:

- Không đọc hoặc trả về nội dung tài nguyên bị cấm.
- Không cập nhật hoặc xóa dữ liệu.
- Không phát sự kiện thành công.
- Phản hồi không tiết lộ dữ liệu nhạy cảm hoặc xác nhận sự tồn tại của tài nguyên khi chính sách không cho phép.
- Quyền bị từ chối ở API phía máy chủ, không chỉ ẩn nút trên giao diện.

Một ma trận quyền chỉ kiểm tra HTTP status chưa đủ. Cần xác minh dữ liệu thực tế và tác động phụ.

## 9. Kết hợp full factorial, pairwise và kiểm thử theo rủi ro

Không cần chọn duy nhất một kỹ thuật cho toàn bộ hệ thống. Có thể kết hợp nhiều cách:

1. Dùng full factorial cho các nhóm factor nhỏ nhưng nhạy cảm.
2. Dùng pairwise cho ma trận nền tảng rộng.
3. Dùng three-wise cho những tương tác có nhiều điều kiện liên quan.
4. Thêm test trực tiếp cho các tổ hợp từng gây lỗi hoặc có hậu quả nghiêm trọng.
5. Giữ một tập smoke test nhỏ chạy trên mọi bản build.

Ví dụ:

- Ma trận OS-Browser-Device-Locale: pairwise cho tương thích chung.
- Role-Action-Resource sensitivity-MFA: bảng quyền kết hợp test ba chiều cho các luồng Restricted.
- Payment provider-Currency-Region: full factorial nếu số lượng nhỏ hoặc test theo rủi ro nếu có nhiều provider.
- Feature flag-API version-Data schema: test các tổ hợp chuyển đổi và tương thích ngược được hỗ trợ.

### 9.1. Ưu tiên theo rủi ro

Có thể chấm điểm mỗi tổ hợp theo:

- Mức ảnh hưởng nếu lỗi xảy ra.
- Khả năng lỗi do thay đổi hoặc lịch sử lỗi.
- Mức độ sử dụng của cấu hình.
- Độ phức tạp của tương tác.
- Khả năng phát hiện lỗi bằng test khác.

Ưu tiên cao cho tổ hợp ảnh hưởng tới bảo mật, quyền, giao dịch, dữ liệu quan trọng hoặc khả năng khởi động ứng dụng. Không nên loại bỏ tổ hợp ít phổ biến nếu hậu quả lỗi rất lớn.

## 10. Xây dựng ma trận từng bước

### Bước 1: xác định mục tiêu kiểm thử

Nêu rõ ma trận nhằm xác minh tương thích nền tảng, cấu hình triển khai, quyền truy cập hay hành vi tích hợp. Một ma trận có thể có nhiều mục tiêu, nhưng mỗi test phải biết đang kiểm tra điều gì.

### Bước 2: lập danh sách factor và level

Ghi tên, giá trị, nguồn, phiên bản và cách thiết lập. Mỗi level cần đủ cụ thể để dựng lại môi trường.

### Bước 3: xác định constraint

Liệt kê tổ hợp bị cấm, phụ thuộc và điều kiện bắt buộc. Tách constraint nghiệp vụ khỏi giới hạn kỹ thuật và ghi người xác nhận.

### Bước 4: tính số tổ hợp toàn phần

Tính tích số level để hiểu quy mô. Nếu có constraint, tính trên tập tổ hợp hợp lệ thay vì tích thô; công cụ sinh có thể giúp liệt kê tập khả thi.

### Bước 5: chọn mức bao phủ

Chọn full factorial, pairwise, t-wise hoặc kết hợp dựa trên rủi ro, chi phí và bằng chứng lỗi tương tác.

### Bước 6: giữ các tổ hợp bắt buộc

Thêm cấu hình chuẩn, phiên bản biên, tổ hợp quan trọng về bảo mật, tổ hợp có lịch sử lỗi và các kịch bản chuyển đổi. Không để thuật toán rút gọn loại bỏ những trường hợp này.

### Bước 7: sinh và rà soát ma trận

Nếu dùng công cụ, ghi phiên bản công cụ, đầu vào, constraint và seed nếu có. Kiểm tra không có hàng trùng, không có tổ hợp vi phạm ràng buộc và mức bao phủ đúng mục tiêu.

### Bước 8: gắn expected result và test data

Mỗi hàng cần có tài khoản, dữ liệu, cấu hình và kết quả mong đợi cụ thể. Với ma trận quyền, ghi rõ tài nguyên, chủ sở hữu và trạng thái. Với ma trận nền tảng, ghi phiên bản OS/browser và thiết bị.

### Bước 9: thực thi và lưu bằng chứng

Lưu test ID, tổ hợp, môi trường thực tế, phiên bản build, kết quả, lỗi và log phù hợp. Nếu một hàng không chạy được vì môi trường không sẵn sàng, ghi `Blocked` hoặc `Not Run`, không tính là Pass.

### Bước 10: đánh giá khoảng trống và cập nhật

Khi thêm nền tảng, vai trò, feature flag hoặc phiên bản mới, cập nhật factor/level, constraint, ma trận và test liên quan. Không chỉ thêm một hàng tùy ý mà bỏ qua ảnh hưởng tới coverage.

## 11. Đo lường mức bao phủ ma trận

Các chỉ số bao phủ khác nhau trả lời những câu hỏi khác nhau.

| Chỉ số | Ý nghĩa | Hạn chế |
|---|---|---|
| Factor-level coverage | Mọi level của mỗi factor đã xuất hiện chưa? | Không bảo đảm tương tác giữa các factor |
| Pairwise coverage | Mọi cặp level hợp lệ giữa mọi cặp factor đã xuất hiện chưa? | Không bảo đảm tổ hợp ba chiều trở lên |
| T-wise coverage | Mọi tổ hợp hợp lệ của từng nhóm t factor đã xuất hiện chưa? | Không bảo đảm mọi tổ hợp bậc cao hơn t |
| Constraint coverage | Các ràng buộc đã được kiểm tra và không có hàng vi phạm chưa? | Không tự chứng minh mọi hành vi nghiệp vụ đúng |
| Risk coverage | Các tổ hợp rủi ro cao đã được kiểm tra chưa? | Phụ thuộc chất lượng đánh giá rủi ro |
| Requirement coverage | Mỗi yêu cầu có test liên quan chưa? | Có liên kết chưa chắc test đủ tốt |

Với pairwise, cần xác định rõ mẫu số là số cặp level hợp lệ theo constraint. Nếu một cặp không thể xảy ra, không tính nó là cặp bị bỏ sót; nhưng phải ghi lại lý do không khả thi.

## 12. Quản lý dữ liệu, môi trường và tính lặp lại

Một ma trận tốt vẫn không đáng tin nếu mỗi hàng chạy trên dữ liệu hoặc cấu hình không xác định.

### 12.1. Ghi cấu hình thực tế

Mỗi lần chạy nên lưu:

- OS, phiên bản và kiến trúc.
- Trình duyệt hoặc runtime, phiên bản.
- Build hoặc commit của ứng dụng.
- Feature flag và cấu hình liên quan.
- Vai trò, quyền và trạng thái MFA của tài khoản test.
- Khu vực, locale, múi giờ và dịch vụ phụ thuộc.
- Thời điểm chạy và kết quả.

Không chỉ dựa vào tên môi trường như “Windows latest”. Ghi phiên bản cụ thể hoặc thông tin đủ để tái tạo.

### 12.2. Cô lập tài khoản và quyền

Với ma trận quyền, mỗi role nên có tài khoản hoặc fixture xác định. Không thay đổi role của cùng một tài khoản giữa các test song song nếu có thể gây nhiễu. Dữ liệu tài nguyên phải xác định chủ sở hữu, nhóm, trạng thái và mức nhạy cảm.

### 12.3. Tránh phụ thuộc vào thứ tự chạy

Một test không nên cần hàng trước đó chạy thành công để thiết lập quyền hoặc trạng thái. Nếu ma trận có chuỗi thay đổi cấu hình, hãy ghi rõ dependency và tách test setup. Dọn dữ liệu sau test để lần chạy tiếp theo không bị ảnh hưởng.

### 12.4. Chạy song song có kiểm soát

Các test cấu hình có thể chạy song song nếu môi trường và dữ liệu được cô lập. Không chạy đồng thời hai test cùng sửa feature flag toàn cục hoặc cùng dùng một tài khoản có trạng thái dùng một lần. Nếu không thể cô lập, đánh dấu nhóm test cần tuần tự hóa.

## 13. Mẫu hồ sơ ma trận và kết quả

Một hàng ma trận nên được truy vết bằng ID ổn định. Ví dụ:

| Trường | Ví dụ |
|---|---|
| Matrix ID | MAT-WEB-PAIR-01 |
| Test ID | CFG-05 |
| OS | macOS, phiên bản đã ghi trong môi trường |
| Browser | Chrome, phiên bản đã ghi trong môi trường |
| Role | Viewer |
| MFA | Bật |
| Constraint | Không vi phạm |
| Mục tiêu | Tương thích nền tảng và xác thực Viewer |
| Expected result | Đăng nhập thành công sau MFA; xem được; không chỉnh sửa được |
| Build | Build ID cụ thể |
| Actual result | Ghi sau khi thực thi |
| Status | Pass / Fail / Blocked / Not Run |
| Evidence | Log, ảnh, request ID hoặc báo cáo chạy |

Ma trận thiết kế và kết quả thực thi nên được quản lý riêng hoặc có trường phân biệt rõ. Việc một hàng được chọn vào kế hoạch chưa có nghĩa nó đã được chạy.

## 14. Những sai lầm thường gặp

**Chọn factor theo cảm tính.** Bỏ sót yếu tố ảnh hưởng trực tiếp sẽ khiến mọi thuật toán bao phủ đều không đầy đủ. Hãy dựa trên yêu cầu, kiến trúc, lịch sử lỗi và rủi ro.

**Dùng pairwise rồi tuyên bố đã kiểm tra mọi tổ hợp.** Pairwise chỉ bảo đảm cặp level. Tổ hợp ba hoặc nhiều yếu tố có thể chưa xuất hiện.

**Không đưa constraint vào khi sinh ma trận.** Kết quả có thể chứa tổ hợp không thể triển khai hoặc bỏ sót các cặp hợp lệ. Ghi constraint và xác minh coverage sau khi sinh.

**Loại bỏ mọi tổ hợp ít phổ biến.** Một cấu hình ít dùng vẫn có thể có hậu quả nghiêm trọng nếu lỗi. Cần ưu tiên theo rủi ro, không chỉ theo tần suất.

**Chỉ kiểm tra ứng dụng tải được.** Với ma trận quyền, cần xác minh hành động được phép và bị cấm; với ma trận nền tảng, cần kiểm tra luồng chính và dữ liệu.

**Không ghi phiên bản môi trường.** Lỗi không thể tái tạo nếu không biết OS, browser, build và cấu hình cụ thể.

**Coi hàng không chạy được là Pass.** Môi trường không sẵn sàng phải được ghi Blocked hoặc Not Run và theo dõi riêng.

**Không cập nhật ma trận khi sản phẩm thay đổi.** Level mới, phiên bản mới hoặc constraint mới làm thay đổi tập tổ hợp và mẫu số coverage.

## 15. Checklist rà soát ma trận

Trước khi phê duyệt ma trận, hãy kiểm tra:

- Mục tiêu kiểm thử đã rõ chưa?
- Factor có liên quan trực tiếp đến hành vi hoặc rủi ro không?
- Mỗi factor có level cụ thể, nguồn và cách thiết lập chưa?
- Đã xác định constraint và tổ hợp không hỗ trợ chưa?
- Đã tính số tổ hợp full factorial chưa?
- Mức bao phủ được chọn có phù hợp rủi ro không?
- Các tổ hợp bắt buộc và rủi ro cao đã được giữ lại chưa?
- Pairwise/t-wise đã được kiểm chứng theo tập tổ hợp hợp lệ chưa?
- Mỗi hàng có expected result và dữ liệu test xác định chưa?
- Mỗi lần chạy có phiên bản môi trường, build và bằng chứng chưa?
- Hàng Blocked/Not Run có được phân biệt với Pass không?
- Ma trận có liên kết với yêu cầu và được cập nhật khi factor/level thay đổi không?

## 16. Tự kiểm tra kiến thức

1. Một hệ thống có 3 factor lần lượt 2, 3 và 4 level. Full factorial cần bao nhiêu tổ hợp?
2. Pairwise bảo đảm điều gì và không bảo đảm điều gì?
3. Nếu Admin bắt buộc bật MFA, cặp `Admin + MFA tắt` nên được xử lý thế nào trong ma trận cấu hình hợp lệ? Khi nào vẫn cần test cặp đó?
4. Vì sao một ma trận quyền cần kiểm tra cả hành động bị cấm, không chỉ hành động được phép?
5. Khi nào nên chọn three-wise hoặc full factorial thay vì pairwise?
6. Một hàng không chạy được vì môi trường lỗi có được tính là Pass không?

**Gợi ý trả lời:**

1. (2 \times 3 \times 4 = 24) tổ hợp.
2. Pairwise bảo đảm mọi cặp level hợp lệ giữa từng cặp factor xuất hiện ít nhất một lần; nó không bảo đảm mọi tổ hợp ba chiều hoặc toàn bộ tổ hợp.
3. Loại khỏi ma trận cấu hình hợp lệ theo constraint. Vẫn cần test xác thực cấu hình để xác minh hệ thống từ chối Admin khi MFA tắt.
4. Vì lỗi phân quyền có thể cho phép hành động trái phép hoặc làm lộ/thay đổi dữ liệu. Phải xác minh cả quyền được cấp và quyền bị từ chối.
5. Khi rủi ro hoặc lịch sử lỗi cho thấy tương tác nhiều yếu tố, hoặc số tổ hợp đủ nhỏ để kiểm tra toàn bộ.
6. Không. Ghi Blocked hoặc Not Run và xử lý nguyên nhân môi trường trước khi kết luận coverage thực thi.

## 17. Ghi nhớ khi thiết kế ma trận kết hợp

- Factor là yếu tố; level là giá trị; mỗi hàng là một tổ hợp cấu hình cần kiểm tra.
- Full factorial bao phủ mọi tổ hợp nhưng số lượng tăng theo tích số level.
- Pairwise bao phủ mọi cặp level hợp lệ; t-wise mở rộng sang nhóm t yếu tố.
- Constraint phải được ghi rõ và đưa vào quá trình sinh, kiểm tra ma trận.
- Giữ các tổ hợp bắt buộc, rủi ro cao và lịch sử lỗi ngoài tập pairwise khi cần.
- Ma trận nền tảng cần ghi phiên bản; ma trận quyền cần kiểm tra cả cho phép và từ chối.
- Mỗi hàng cần expected result, dữ liệu, môi trường, trạng thái chạy và bằng chứng truy vết.
- Không xem tổ hợp được chọn là đã thực thi; phân biệt Pass, Fail, Blocked và Not Run.
