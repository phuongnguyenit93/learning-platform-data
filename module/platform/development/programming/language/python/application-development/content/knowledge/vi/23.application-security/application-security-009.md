# Kiểm tra phụ thuộc và xử lý lỗ hổng trong vòng đời phát hành

> **Trọng tâm bài học:** nối kiểm kê của đúng bản dựng Python với dữ liệu advisory, quyết định triage và cổng phát hành có bằng chứng. **Nguyên tắc cốt lõi:** chỉ cho đi tiếp khi dữ liệu đủ điều kiện, thay đổi phụ thuộc đã được kiểm thử và hiện vật triển khai chính là hiện vật đã kiểm tra; thiếu bằng chứng phải giữ trạng thái chưa đủ điều kiện phát hành.

## Mục tiêu học tập

- Phân biệt danh sách khai báo, tập phụ thuộc đã phân giải và tập thành phần thực sự có trong sản phẩm.
- Kiểm kê cả phụ thuộc trực tiếp, bắc cầu, phụ thuộc dựng gói và phụ thuộc theo môi trường.
- Phân loại một thông báo bảo mật thành phát hiện cần xử lý, nhận định cần xác minh hoặc trường hợp không áp dụng có bằng chứng.
- Lựa chọn bản sửa, cập nhật tập phiên bản khóa và kiểm thử lại ứng dụng thay vì chỉ xóa một cảnh báo.
- Thiết kế điều kiện chặn phát hành, ngoại lệ có thời hạn và hồ sơ kiểm toán gắn với đúng bản dựng.
- Vận hành lại vòng kiểm tra khi có thông báo mới sau khi phần mềm đã được triển khai.

Một ứng dụng Python có thể đã kiểm thử thành công nhưng vẫn mang theo một phụ thuộc có cảnh báo bảo mật. Ngược lại, một công cụ có thể báo cảnh báo cho gói không hề xuất hiện trong bản dựng đang chuẩn bị phát hành. Công việc của nhóm phát triển là nối ba loại bằng chứng: **bản dựng thực sự chứa gì, thông báo bảo mật nói chính xác điều gì, và quyết định phát hành được kiểm soát như thế nào**.

Bài này thuộc phạm vi xây dựng và phát hành ứng dụng Python, từ công cụ dòng lệnh đến dịch vụ web. Các quyết định được áp dụng cho ứng dụng do nhóm sở hữu, bao gồm API, truy cập cơ sở dữ liệu, tác vụ nền và tiến trình WSGI hoặc ASGI. Mục tiêu là quản lý phụ thuộc, sửa pin phiên bản, kiểm thử và đặt cổng kiểm soát phát hành. Không cần tái hiện lỗ hổng để thực hiện quy trình đó.

## 1. Bối cảnh và giới hạn thực hành

**Giới hạn:** chỉ kiểm kê và đánh giá bản dựng thuộc quyền quản lý của mình. Phần thực hành dùng dữ liệu tổng hợp cục bộ, không tải gói bị cảnh báo, không gọi API tra cứu, không gửi yêu cầu đến dịch vụ đang chạy và không đọc bí mật. Những tên gói, mã cảnh báo và thời điểm trong fixture chỉ là ký hiệu học tập. Không dùng chúng để tìm, cài đặt hay kiểm chứng một lỗ hổng thật.

## 2. Bắt đầu từ đúng đối tượng kiểm kê

### 2.1. Ba danh sách khác nhau

Giả sử dịch vụ có khai báo một thư viện HTTP và một thư viện cơ sở dữ liệu. Thư viện HTTP lại yêu cầu bộ mã hóa, còn công cụ dựng gói cần một bộ dựng riêng. Ba danh sách sau không đồng nhất:

| Danh sách | Trả lời câu hỏi | Không tự chứng minh được |
|---|---|---|
| Khai báo dự án | Nhóm muốn dùng thư viện và nhóm tùy chọn nào? | Phiên bản cuối cùng được resolver chọn |
| Tập đã phân giải hoặc lock | Trong điều kiện đã khóa, các phiên bản và hiện vật nào được chọn? | Máy đích thực sự đã cài đúng tập đó |
| Kiểm kê bản dựng/môi trường đích | Hiện vật hoặc môi trường cụ thể chứa gì? | Toàn bộ rủi ro đã được nhận diện |

`pyproject.toml` có thể biểu diễn một khoảng phiên bản hợp lệ. Tệp khóa hoặc requirements đã biên dịch cố định quyết định triển khai cho từng cấu hình được hỗ trợ. Kiểm kê sau khi dựng xác nhận kết quả cuối cùng. Đọc riêng một trong ba lớp thường để lại khoảng trống.

Đối với ứng dụng, cần triển khai từ một tập phiên bản xác định. Nếu dự án đồng thời phát hành thư viện dùng chung, metadata của thư viện có thể phải giữ khoảng tương thích cho người dùng thư viện; tập khóa của ứng dụng và metadata công bố của thư viện phục vụ hai mục tiêu khác nhau.

### 2.2. Các chiều cần ghi lại

Một dòng kiểm kê có giá trị nên cho biết:

- Hệ sinh thái, tên distribution và phiên bản chính xác, không chỉ tên được dùng trong câu lệnh `import`.
- Trực tiếp hay bắc cầu, và chuỗi phụ thuộc nào đưa gói vào bản dựng.
- Phạm vi: runtime, build, test hoặc công cụ phát triển; một thành phần có thể xuất hiện ở nhiều phạm vi.
- Python, hệ điều hành, kiến trúc, extras và điều kiện môi trường đã dùng khi phân giải.
- Nguồn hiện vật đã được phê duyệt, định danh hiện vật và giá trị băm khi quy trình có hỗ trợ.
- Mã commit, mã bản dựng, dấu thời gian và định danh hiện vật triển khai để truy ngược.

Tên distribution không nhất thiết trùng tên module import. Khi đối chiếu tên gói Python, cần chuẩn hóa chữ hoa/thường và các nhóm ký tự `.`, `_`, `-` theo quy tắc chuẩn của hệ sinh thái, thay vì coi mỗi cách viết là một gói khác. [Quy định chuẩn hóa tên của PyPA](https://packaging.python.org/en/latest/specifications/name-normalization/).

Không dựa vào phép so sánh chuỗi để xác định khoảng phiên bản: chẳng hạn thứ tự chữ của `1.10` và `1.9` không thể thay thế thứ tự phiên bản. Phiên bản tiền phát hành, bản hậu phát hành và phiên bản cục bộ còn có ngữ nghĩa riêng. Công cụ thực tế cần dùng bộ phân tích phiên bản phù hợp với Python và định dạng khoảng ảnh hưởng của nguồn advisory. [Đặc tả phiên bản của PyPA](https://packaging.python.org/en/latest/specifications/version-specifiers/).

### 2.3. Không quên những thành phần ngoài môi trường web

Một dịch vụ ASGI có thể đã được cập nhật nhưng worker hàng đợi vẫn dùng image cũ. Một lệnh CLI được đóng gói sẵn có thể chứa bản thư viện khác với môi trường phát triển. Cần gắn kiểm kê với từng đơn vị phát hành: web, worker, tác vụ định kỳ và gói phân phối độc lập.

Phụ thuộc build cũng cần được quản lý dù không nằm trong runtime cuối cùng, vì nó tham gia tạo sản phẩm. Phụ thuộc phát triển không được tự động miễn kiểm tra: nó có thể chạy trong CI hoặc tiếp xúc với dữ liệu nội bộ. Phạm vi quyết định người xử lý và biện pháp kiểm soát, không phải lý do để bỏ qua mà không đánh giá.

Kiểm kê gói Python không bao phủ đầy đủ Python interpreter, thư viện hệ thống, thư viện native được đóng kèm và image nền. Hãy ghi rõ phạm vi báo cáo rồi chuyển phần còn lại sang quy trình kiểm kê tương ứng. Không đổi nhãn một báo cáo “Python dependencies” thành “toàn bộ image an toàn”.

### 2.4. Quan sát môi trường của bản dựng do mình sở hữu

Trong môi trường ảo sạch đã được nhóm chuẩn bị từ tập phiên bản được duyệt, `pip inspect` tạo báo cáo JSON về các gói đã cài. Chạy bằng đúng interpreter của môi trường cần kiểm kê để tránh đọc nhầm môi trường toàn cục. [Tài liệu `pip inspect`](https://pip.pypa.io/en/stable/cli/pip_inspect/).

```sh
# Ví dụ vận hành trên môi trường của chính dự án, không thuộc lab fixture.
# Thư mục evidence là nơi lưu bằng chứng nội bộ đã được kiểm soát truy cập.
python -m pip inspect > evidence/python-environment.json
python -m pip check
```

`pip check` kiểm tra tính tương thích của các phụ thuộc đã cài. Kết quả thành công không có nghĩa là đã tra cứu cảnh báo bảo mật và cũng không thay thế kiểm thử chức năng. [Tài liệu `pip check`](https://pip.pypa.io/en/stable/cli/pip_check/).

Không chạy các lệnh này trên môi trường người khác hoặc gửi nguyên báo cáo ra dịch vụ bên ngoài theo thói quen. Metadata có thể chứa đường dẫn nội bộ và thông tin nguồn cài đặt. Khi cần chia sẻ, chỉ xuất trường cần thiết, loại bỏ thông tin nhạy cảm và dùng đúng nơi lưu trữ đã được cho phép. Phần thực hành bên dưới không thu thập môi trường thật.

## 3. Hiểu đúng kết quả kiểm tra phụ thuộc

### 3.1. Kiểm tra phụ thuộc là phép đối chiếu có điều kiện

Phân tích thành phần phần mềm, thường gọi là SCA, thường nối tên gói và phiên bản trong kiểm kê với dữ liệu cảnh báo. Một phát hiện ban đầu có ý nghĩa: “phiên bản thành phần này khớp thông tin ảnh hưởng đã biết trong tập dữ liệu được kiểm tra”. Nó chưa tự kết luận rằng ứng dụng đã bị xâm nhập.

Một lần kiểm tra cần lưu ít nhất:

1. Định danh và phiên bản công cụ, cấu hình, phạm vi đầu vào.
2. Định danh bản dựng và tập kiểm kê đã kiểm tra.
3. Nguồn dữ liệu advisory, thời điểm dữ liệu và thời điểm chạy.
4. Kết quả xử lý dữ liệu: hoàn tất, thiếu phần nào hay lỗi.
5. Danh sách phát hiện, thông tin đối chiếu và quyết định triage.

“Không có phát hiện” chỉ có nghĩa khi công cụ đã chạy thành công, đọc đúng thành phần và sử dụng dữ liệu đáp ứng chính sách về độ mới. Dữ liệu rỗng do lỗi mạng hoặc parser không được đổi thành danh sách không có lỗ hổng.

### 3.2. Chọn và lưu nguồn advisory

Ưu tiên thông báo bảo mật và hướng dẫn sửa của bên duy trì, kết hợp nguồn dữ liệu có cấu trúc mà tổ chức chấp nhận. Giữ đường dẫn và bản chụp thông tin đã dùng cho quyết định, đặc biệt là dải phiên bản ảnh hưởng và bản sửa.

OSV là một ví dụ về hạ tầng tổng hợp cơ sở dữ liệu cảnh báo theo định dạng chung. Việc dùng nguồn tổng hợp vẫn đòi hỏi xác nhận danh tính thành phần và nội dung thông báo liên quan, thay vì chỉ lấy số lượng cảnh báo làm kết luận. [Tài liệu giới thiệu OSV](https://google.github.io/osv.dev/).

Một vấn đề có thể có nhiều mã định danh. Cần gom các alias đã được nguồn xác nhận để tránh đếm cùng một vấn đề nhiều lần; nhưng không được gộp hai vấn đề độc lập chỉ vì chúng cùng nằm trong một gói. Nếu hai nguồn mâu thuẫn về phiên bản ảnh hưởng, giữ nhận định ở trạng thái cần xác minh và ghi người xử lý.

### 3.3. Những giới hạn phải thể hiện trong báo cáo

- Cơ sở dữ liệu chỉ phản ánh các vấn đề đã được ghi nhận trong phạm vi của nó; không chứng minh không có lỗi chưa biết.
- Một kiểm kê thiếu gói sẽ làm mất phát hiện dù nguồn advisory đầy đủ trong phạm vi đã công bố.
- Một gói đóng kèm mã nguồn hoặc được vá riêng có thể không ánh xạ chính xác bằng tên và phiên bản thông thường.
- Khả năng đi đến đoạn chức năng liên quan có thể phụ thuộc cấu hình động, plugin hoặc tiến trình khác, không chỉ một đường import tĩnh.
- Dữ liệu advisory và kết quả phân loại có thể thay đổi; bản dựng không đổi vẫn có thể cần đánh giá lại.

## 4. Triage: chuyển cảnh báo thành quyết định có căn cứ

### 4.1. Trình tự đánh giá

Với mỗi phát hiện, người phụ trách trả lời lần lượt:

**Đúng thành phần chưa?** Kiểm tra hệ sinh thái, tên chuẩn hóa, phiên bản, nguồn và hiện vật. Xác nhận gói nằm trong đơn vị phát hành nào, không lấy báo cáo của máy phát triển để kết luận cho container sản xuất.

**Đúng điều kiện ảnh hưởng chưa?** Đọc điều kiện do thông báo nêu và đối chiếu với cấu hình của ứng dụng mình. Chỉ cần bằng chứng cấu hình, thiết kế và kiểm thử hành vi phòng vệ thông thường; không cần tạo đầu vào khai thác hay dựng lại môi trường dễ bị tấn công.

**Mức ưu tiên trong bối cảnh này là gì?** Mức độ nghiêm trọng của nguồn là đầu vào. Tính chất dữ liệu, vai trò tiến trình, mức tiếp xúc, đặc quyền và biện pháp kiểm soát đang có quyết định mức ưu tiên vận hành. Thiếu bằng chứng phải được ghi là chưa biết, không suy ra an toàn.

**Có lựa chọn sửa nào?** Xác định bản sửa được hỗ trợ, gói cha cần nâng, khả năng loại bỏ phụ thuộc hoặc thay thế chức năng. Nếu chưa có bản sửa, xem xét biện pháp giảm thiểu mà bên duy trì hướng dẫn và đánh giá rủi ro còn lại.

**Ai chịu trách nhiệm và khi nào kiểm tra lại?** Ghi người phụ trách, việc cần làm, thời hạn theo chính sách nội bộ và bằng chứng đóng việc. Không để “đã xem” trở thành trạng thái cuối cùng vô thời hạn.

### 4.2. Dùng trạng thái rõ nghĩa

| Trạng thái triage | Ý nghĩa | Bằng chứng tối thiểu |
|---|---|---|
| Cần xác minh | Chưa đủ thông tin để kết luận | Điểm còn thiếu, người xử lý và hạn bổ sung |
| Áp dụng, cần sửa | Thành phần và điều kiện ảnh hưởng khớp | Bản dựng, advisory, phạm vi và phương án xử lý |
| Không áp dụng | Có căn cứ cụ thể cho bản dựng/cấu hình này | Lý do có thể kiểm tra lại, phạm vi và điều kiện làm mất hiệu lực |
| Chấp nhận tạm thời | Rủi ro được người có thẩm quyền chấp thuận trong giới hạn | Phê duyệt, biện pháp giảm thiểu, thời điểm hết hạn |
| Đã khắc phục | Sản phẩm mới và nơi triển khai đã được kiểm chứng theo phạm vi đóng việc | Pin/hiện vật mới, kết quả kiểm tra, bằng chứng triển khai |

“Không áp dụng” khác với “chấp nhận tạm thời”. Trường hợp đầu là kết luận về tính áp dụng; trường hợp sau thừa nhận rủi ro còn tồn tại. Không đổi nhãn rủi ro thành false positive chỉ để cổng CI chuyển xanh.

Không nhập một module trong một kiểm thử không chứng minh module đó không bao giờ được dùng. Không tìm thấy một chuỗi trong mã cũng chưa đủ cho kết luận không áp dụng. Với thành phần đã được nhà phân phối vá riêng, cần bằng chứng từ nguồn cung cấp và định danh hiện vật thực tế; không đoán theo số phiên bản hiển thị.

### 4.3. Hồ sơ triage mẫu

Đây là bản ghi học tập cho dữ liệu giả lập, không phải thông tin về một gói thật:

```yaml
finding: LOCAL-ADVISORY-001
build: fixture-release-17
component: fixture-codec
version: "1.4.0"
scope: runtime
introduced_by: fixture-web
assessment: applies
priority: high
owner: application-maintainer
next_action: update_resolved_dependency_set
candidate_version: "1.4.1"
closure_requires:
  - approved_pin_and_artifact_change
  - clean_build_inventory
  - application_regression_results
  - release_gate_results
  - deployment_inventory_when_deployed
```

Trong hệ thống thật, thêm thời điểm, nguồn advisory, định danh hiện vật và liên kết công việc nội bộ. Không đặt token truy cập kho gói, mật khẩu hay bản sao dữ liệu người dùng vào hồ sơ.

## 5. Sửa phụ thuộc bằng thay đổi có thể tái lập

### 5.1. Chọn thay đổi nhỏ nhưng đầy đủ

Bản sửa gần nhất phù hợp có thể giảm phạm vi thay đổi, nhưng không được chọn một bản chỉ vì số phiên bản lớn hơn. Cần xác nhận nó thực sự nằm ngoài phạm vi ảnh hưởng, còn được hỗ trợ, tương thích Python và có hiện vật cho nền tảng đích. Nếu không có bản vá nhỏ phù hợp, nâng gói cha hoặc nâng phiên bản lớn là lựa chọn cần được đánh giá rõ ràng.

Với phụ thuộc bắc cầu, xác định gói cha nào giữ ràng buộc cũ. Sửa khai báo hoặc nâng gói cha rồi chạy lại resolver theo quy trình của dự án. Thêm một pin cưỡng ép để cài được phiên bản mới nhưng phá hợp đồng của gói cha có thể tạo ra lỗi vận hành. Một tệp constraints có thể giới hạn lựa chọn của resolver, nhưng bản thân nó không phải bằng chứng rằng tổ hợp đó được hỗ trợ.

Không sửa trực tiếp mã trong `site-packages` rồi coi việc đã hoàn tất. Cách đó khó tái lập, dễ mất khi dựng lại và có thể để metadata không phản ánh mã đang chạy. Nếu tổ chức dùng bản vá riêng, nó cần được dựng, định danh, đánh giá và phân phối như một hiện vật riêng có nguồn gốc rõ ràng.

### 5.2. Chuỗi thay đổi được rà soát

Một yêu cầu thay đổi tốt thể hiện:

1. Phát hiện và lý do cần cập nhật.
2. Phiên bản đã khóa trước và sau, kể cả phụ thuộc bắc cầu bị resolver đổi theo.
3. Phạm vi Python, hệ điều hành và các nhóm phụ thuộc đã được phân giải lại.
4. Thay đổi API/cấu hình/định dạng dữ liệu phải xử lý trong ứng dụng.
5. Kiểm thử đã chạy và giới hạn còn tồn tại.
6. Kết quả kiểm kê và kiểm tra lại trên hiện vật mới.
7. Kế hoạch triển khai và lựa chọn phục hồi đã được đánh giá.

Không gộp một đợt nâng toàn bộ hệ sinh thái vào bản sửa khẩn nếu không có lý do tương thích. Tuy vậy, cũng không xóa các thay đổi bắc cầu cần thiết chỉ để làm diff trông nhỏ. Người rà soát cần hiểu từng thay đổi, không chỉ đếm số dòng.

### 5.3. Pin và hash phục vụ việc gì?

Pin phiên bản giúp cố định lựa chọn triển khai. Hash giúp kiểm tra hiện vật nhận được có khớp hiện vật đã được duyệt hay không. Trong cơ chế hash-checking của pip, requirements cần được pin và bao phủ hash cho các phụ thuộc; có thể chủ động yêu cầu chế độ đó bằng `--require-hashes`. Với nhiều nền tảng, cần tính đến các hiện vật khác nhau được cho phép. [Hướng dẫn cài đặt có kiểm soát của pip](https://pip.pypa.io/en/stable/topics/secure-installs/).

Pin không làm phiên bản cũ tự được sửa. Hash khớp cũng không chứng minh nội dung gói không có lỗ hổng. Phải kết hợp lựa chọn nguồn cung cấp, đánh giá bản sửa, kiểm thử và quản lý hiện vật. Không chép hash từ một nơi không được tin cậy chỉ để vượt lỗi cài đặt, và không vô hiệu hóa kiểm tra hash để làm bản dựng đi tiếp.

Nếu dự án phải dựng từ source distribution, phụ thuộc của bước dựng cần được quản lý riêng. Không mặc định rằng khóa runtime đã kiểm soát mọi môi trường build tạm thời. Nếu quy trình chọn chỉ dùng wheel đã duyệt, cần xử lý trường hợp nền tảng không có wheel phù hợp thay vì âm thầm chuyển sang nguồn chưa được kiểm soát.

## 6. Kiểm chứng sau khi nâng phiên bản

Một lần kiểm tra advisory hết phát hiện không thay thế việc kiểm chứng ứng dụng. Hãy dựng lại từ đầu trong điều kiện tương ứng môi trường đích, rồi kiểm tra các lớp sau.

| Lớp | Điều cần kiểm chứng | Ví dụ bằng chứng |
|---|---|---|
| Phân giải và cài đặt | Các pin đồng nhất, không thiếu hoặc xung đột phụ thuộc | Lock mới, báo cáo cài đặt, kiểm tra tương thích |
| Đóng gói | Sản phẩm thực sự mang phiên bản dự kiến | Kiểm kê wheel/image/bundle cuối cùng |
| Chức năng | Hợp đồng ứng dụng còn được giữ | Unit test, integration test với dữ liệu tổng hợp |
| Cấu hình phòng vệ | Các kiểm soát liên quan vẫn bật đúng | Kiểm thử cấu hình, quyền tối thiểu, giới hạn dữ liệu theo thiết kế |
| Vận hành | Tiến trình chạy ổn và được quan sát | Smoke test, chỉ số lỗi, log đã lọc thông tin nhạy cảm |
| Phát hành | Báo cáo thuộc đúng hiện vật sẽ được triển khai | Liên kết mã bản dựng, digest, kết quả gate |

Đối với ứng dụng Python, chọn các kiểm thử bám vào vai trò của thành phần vừa đổi:

- **CLI:** mã thoát, tùy chọn dòng lệnh, thông báo lỗi và định dạng đầu ra mà script khác phụ thuộc.
- **API:** hợp đồng request/response thông thường, xác thực và phân quyền theo thiết kế, xử lý lỗi, timeout và đóng tài nguyên.
- **Cơ sở dữ liệu:** kết nối, transaction, ánh xạ kiểu dữ liệu và tương thích migration trên dữ liệu thử đã tạo riêng.
- **Tác vụ nền:** định dạng thông điệp, retry, tính lặp an toàn, tương thích producer/consumer trong thời gian hai phiên bản cùng chạy.
- **WSGI/ASGI:** khởi động và dừng tiến trình, cấu hình worker, vòng đời tài nguyên và hành vi đồng thời đã quy định.

Đây là kiểm thử hồi quy và kiểm soát phòng vệ trên hệ thống của nhóm, không phải hướng dẫn tái hiện khai thác. Nếu kiểm thử thất bại sau nâng phiên bản, bản sửa cần tiếp tục được xử lý; không đổi gate sang “bỏ qua” chỉ vì cảnh báo đã hết.

## 7. Đặt cổng kiểm soát phát hành có thể giải thích

### 7.1. Tách kết quả phát hiện khỏi quyết định chính sách

Công cụ đối chiếu trả về các phát hiện. Bộ chính sách quyết định có cho chuyển bước hay không. Hai phần này nên tách biệt để:

- Nâng cấp công cụ mà không âm thầm thay đổi ngưỡng chấp nhận rủi ro.
- Rà soát thay đổi chính sách như một thay đổi có ảnh hưởng đến phát hành.
- Giải thích bản dựng bị chặn vì rủi ro, thiếu bằng chứng hay kiểm thử lỗi.

Ví dụ chính sách học tập dưới đây không phải thời hạn hay tiêu chuẩn bắt buộc cho mọi tổ chức:

| Điều kiện | Kết quả gate |
|---|---|
| Báo cáo lỗi, dữ liệu quá cũ, kiểm kê chưa đủ, mức độ chưa được hiểu | Cần xem xét; không cho phát hành |
| Kiểm thử bắt buộc không đạt | Chặn phát hành |
| Phát hiện high/critical chưa xử lý trong phạm vi chính sách | Chặn phát hành |
| Chỉ còn medium/low đã được ghi nhận, có luồng xử lý theo chính sách | Có thể cho đi tiếp kèm theo dõi |
| Không có phát hiện trong dữ liệu và phạm vi hợp lệ | Cho đi tiếp ở cổng này |

Một nhóm có thể đặt ngưỡng nghiêm ngặt hơn cho một sản phẩm cụ thể. Không lấy chính sách ví dụ để bỏ qua yêu cầu của sản phẩm thực tế.

“Cần xem xét” và “bị chặn” đều là kết quả không đủ điều kiện phát hành, nhưng cách khắc phục khác nhau. Trường hợp đầu có thể cần thu thập lại bằng chứng; trường hợp sau có thể cần sửa sản phẩm. Trong CI, cả hai phải ngăn bước phát hành, không bị nuốt bởi `|| true` hay một tùy chọn tiếp tục khi lỗi.

### 7.2. Đánh giá cả phát hiện mới lẫn tồn đọng

So sánh với baseline giúp phát hiện phần rủi ro tăng thêm trong một yêu cầu thay đổi. Tuy nhiên, một phát hiện high đã tồn tại từ tuần trước vẫn có thể chặn bản phát hành hôm nay. Baseline không phải giấy phép vĩnh viễn cho tồn đọng, và không thay thế hạn xử lý hoặc thời điểm hết ngoại lệ.

Khi thay đổi nguồn dữ liệu hoặc phiên bản công cụ, có thể xuất hiện nhiều phát hiện mới dù sản phẩm không đổi. Cần phân biệt “mới được phát hiện” với “mới được đưa vào”. Cả hai đều cần triage; thông tin khác nhau giúp chọn người xử lý và đánh giá nguyên nhân.

### 7.3. Ngoại lệ phải bị giới hạn

Một ngoại lệ cần gắn tối thiểu với mã vấn đề, thành phần, phiên bản hoặc hiện vật, sản phẩm/môi trường, lý do, rủi ro còn lại, người phê duyệt có thẩm quyền và thời điểm hết hạn. Thêm công việc khắc phục lâu dài và điều kiện phải đánh giá lại sớm.

Không lưu một danh sách bỏ qua toàn cục chỉ có tên gói. Không để yêu cầu thay đổi tự thêm ngoại lệ rồi tự phê duyệt. Việc cấp hoặc gia hạn ngoại lệ phải được bảo vệ độc lập với nhánh mã đang xin phát hành. Khi ngoại lệ hết hạn hoặc bản dựng ra ngoài phạm vi, gate phải xem phát hiện như chưa được miễn trừ.

Một thay đổi cấu hình có thể làm mất căn cứ “không áp dụng”. Vì vậy, cả kết luận không áp dụng và ngoại lệ tạm thời đều cần điểm kích hoạt đánh giá lại, chứ không chỉ ngày tạo bản ghi.

## 8. Sản phẩm mẫu: cổng phát hành cục bộ bằng fixture tổng hợp

### 8.1. Bối cảnh và đầu vào

Nhóm giả lập chuẩn bị `fixture-release-17`. Đơn vị học tập có ba thành phần:

| Thành phần ký hiệu | Phiên bản ban đầu | Vai trò | Phạm vi |
|---|---|---|---|
| `fixture-web` | `2.3.0` | Trực tiếp | runtime |
| `fixture-codec` | `1.4.0` | Bắc cầu từ `fixture-web` | runtime |
| `fixture-docs` | `0.8.0` | Trực tiếp | dev |

Nguồn giả lập có hai thông báo:

- `LOCAL-ADVISORY-001`: mức high, chỉ liệt kê `fixture-codec` phiên bản `1.4.0` là bị ảnh hưởng; ứng viên sửa trong bài là `1.4.1`.
- `LOCAL-ADVISORY-002`: mức medium, chỉ liệt kê `fixture-docs` phiên bản `0.8.0` là bị ảnh hưởng; ứng viên sửa trong bài là `0.8.1`.

Ngày đánh giá là **2030-04-10** trong đồng hồ mô phỏng. Dữ liệu nguồn cũng mang ngày đó. Chính sách ví dụ chấp nhận tuổi dữ liệu tối đa bảy ngày, chặn high/critical ở mọi phạm vi đã kiểm kê, và cho theo dõi medium/low nếu kiểm thử bắt buộc đạt. `complete` biểu thị công việc nhập dữ liệu đã hoàn tất trong phạm vi fixture, không phải tuyên bố nguồn biết mọi lỗ hổng.

Lab chỉ thao tác bản sao từ điển trong bộ nhớ. “Nâng phiên bản” ở đây là thay giá trị trong kiểm kê giả lập để học cách ra quyết định; không phải đã sửa một ứng dụng thật. Không có package bị cài, không có kết nối mạng và không có dữ liệu bí mật.

### 8.2. Mã mô phỏng

Có thể lưu đoạn sau thành một tệp Python riêng trong thư mục học tập rồi chạy với Python 3.10 trở lên. Đoạn mã chỉ dùng thư viện chuẩn. Nó nhận các literal đáng tin cậy được viết ngay trong ví dụ, không phải parser cho báo cáo bên ngoài.

```python
from copy import deepcopy
from datetime import date
import re


INVENTORY = {
    "build_id": "fixture-release-17",
    "coverage_complete": True,
    "dependencies": [
        {"name": "fixture-web", "version": "2.3.0", "scope": "runtime"},
        {"name": "fixture-codec", "version": "1.4.0", "scope": "runtime"},
        {"name": "fixture-docs", "version": "0.8.0", "scope": "dev"},
    ],
}

FEED = {
    "complete": True,
    "as_of": "2030-04-10",
    "records": [
        {
            "id": "LOCAL-ADVISORY-001",
            "ecosystem": "PyPI",
            "package": "fixture-codec",
            "affected_versions": ["1.4.0"],
            "fixed_candidate": "1.4.1",
            "severity": "high",
        },
        {
            "id": "LOCAL-ADVISORY-002",
            "ecosystem": "PyPI",
            "package": "fixture-docs",
            "affected_versions": ["0.8.0"],
            "fixed_candidate": "0.8.1",
            "severity": "medium",
        },
    ],
}


def normalize_name(value):
    return re.sub(r"[-_.]+", "-", value).lower()


def evaluate(inventory, feed, *, today, tests_passed):
    # Tất cả nhánh NEEDS_REVIEW đều không cho phép phát hành.
    if not inventory["coverage_complete"] or not feed["complete"]:
        return "NEEDS_REVIEW", ["incomplete-evidence"]

    try:
        age = (today - date.fromisoformat(feed["as_of"])).days
    except (TypeError, ValueError):
        return "NEEDS_REVIEW", ["invalid-feed-date"]

    if age < 0 or age > 7:
        return "NEEDS_REVIEW", ["feed-date-outside-policy"]

    allowed_scopes = {"runtime", "build", "test", "dev"}
    if any(d["scope"] not in allowed_scopes
           for d in inventory["dependencies"]):
        return "NEEDS_REVIEW", ["unknown-scope"]

    allowed_severities = {"low", "medium", "high", "critical"}
    if any(a["severity"] not in allowed_severities
           or a["ecosystem"] != "PyPI"
           for a in feed["records"]):
        return "NEEDS_REVIEW", ["unsupported-advisory"]

    findings = []
    for dependency in inventory["dependencies"]:
        for advisory in feed["records"]:
            same_name = (
                normalize_name(dependency["name"])
                == normalize_name(advisory["package"])
            )
            # Chỉ khớp danh sách phiên bản literal trong fixture này.
            # Đây không phải thuật toán xử lý khoảng phiên bản PEP 440.
            same_version = (
                dependency["version"] in advisory["affected_versions"]
            )
            if same_name and same_version:
                findings.append({
                    "id": advisory["id"],
                    "package": dependency["name"],
                    "version": dependency["version"],
                    "scope": dependency["scope"],
                    "severity": advisory["severity"],
                })

    if not tests_passed:
        return "BLOCK", ["required-tests-failed", *findings]
    if any(f["severity"] in {"high", "critical"} for f in findings):
        return "BLOCK", findings
    if findings:
        return "ALLOW_WITH_TRACKING", findings
    return "ALLOW", []


def show(label, inventory, feed, *, today, tests_passed):
    decision, reasons = evaluate(
        inventory, feed, today=today, tests_passed=tests_passed
    )
    print(f"{label}: {decision}")
    return decision, reasons


def main():
    simulated_today = date(2030, 4, 10)
    before = deepcopy(INVENTORY)
    after_runtime = deepcopy(before)
    after_runtime["build_id"] = "fixture-release-18"
    for dependency in after_runtime["dependencies"]:
        if dependency["name"] == "fixture-codec":
            dependency["version"] = "1.4.1"

    after_all = deepcopy(after_runtime)
    after_all["build_id"] = "fixture-release-19"
    for dependency in after_all["dependencies"]:
        if dependency["name"] == "fixture-docs":
            dependency["version"] = "0.8.1"

    stale_feed = deepcopy(FEED)
    stale_feed["as_of"] = "2030-04-01"
    incomplete_feed = deepcopy(FEED)
    incomplete_feed["complete"] = False

    # tests_passed là kết quả mô phỏng cho từng tình huống, không chạy test thật.
    show("before", before, FEED, today=simulated_today, tests_passed=True)
    show("after-runtime", after_runtime, FEED,
         today=simulated_today, tests_passed=True)
    show("after-all", after_all, FEED,
         today=simulated_today, tests_passed=True)
    show("stale-feed", after_all, stale_feed,
         today=simulated_today, tests_passed=True)
    show("incomplete-feed", after_all, incomplete_feed,
         today=simulated_today, tests_passed=True)
    show("failed-tests", after_all, FEED,
         today=simulated_today, tests_passed=False)


if __name__ == "__main__":
    main()
```

Hàm `evaluate` trả về cả quyết định và lý do; `show` chỉ in dòng tóm tắt cho dễ so sánh. Có thể quan sát giá trị trả về trong môi trường học tập để đọc các phát hiện. Không có chức năng tự sửa tệp, tự phê duyệt ngoại lệ hoặc gọi lệnh cài đặt.

### 8.3. Kết quả và cách đọc

```text
before: BLOCK
after-runtime: ALLOW_WITH_TRACKING
after-all: ALLOW
stale-feed: NEEDS_REVIEW
incomplete-feed: NEEDS_REVIEW
failed-tests: BLOCK
```

- `before` khớp cả hai thông báo. Phát hiện high của `fixture-codec` đủ để chặn; việc nó là phụ thuộc bắc cầu không làm thay đổi điều đó.
- `after-runtime` không còn khớp thông báo thứ nhất trong dữ liệu bài học nhưng vẫn còn medium của `fixture-docs`. Theo chính sách ví dụ, kết quả cho đi tiếp kèm theo dõi, không phải đã xử lý hết mọi phát hiện.
- `after-all` không còn phiên bản nào khớp hai danh sách tổng hợp và các điều kiện mô phỏng đều đạt. `ALLOW` chỉ phản ánh bộ dữ kiện này, không chứng nhận an toàn tổng quát.
- `stale-feed` có tuổi dữ liệu chín ngày, vượt ngưỡng bảy ngày. `incomplete-feed` chưa hoàn tất nhập dữ liệu. Hai ca đều thiếu bằng chứng đủ điều kiện.
- `failed-tests` cho thấy sửa phụ thuộc và giữ ứng dụng hoạt động là hai điều kiện cùng phải thỏa mãn.

So khớp literal trong bài chỉ hợp lệ vì fixture liệt kê đầy đủ các phiên bản bị ảnh hưởng được dùng trong bài. Trong sản phẩm thật, không được thay kiểm tra khoảng phiên bản bằng phép `in` trên một danh sách tự suy ra, và không được tự coi mọi phiên bản chưa liệt kê là an toàn.

### 8.4. Phân tích lựa chọn thiết kế

1. **Tách đối chiếu khỏi trình bày:** `evaluate` trả quyết định cùng lý do, còn `show` chỉ in tóm tắt. Nhờ đó có thể kiểm tra lý do chặn mà không lấy màu sắc hay số dòng đầu ra làm bằng chứng phát hành.
2. **Giữ bản trước và sau độc lập:** `deepcopy` tạo các kiểm kê mô phỏng riêng, mỗi lần thay đổi có `build_id` mới. Cách này giúp giải thích bước nào xử lý high và bước nào xử lý medium, thay vì ghi đè mất dấu vết ban đầu.
3. **Kiểm tra chất lượng bằng chứng trước kết luận:** cờ hoàn tất, tuổi dữ liệu, scope và severity được kiểm tra trước nhánh cho phép. Nguồn quá cũ hoặc chưa nhập xong trả `NEEDS_REVIEW` dù kiểm kê sau nâng không còn khớp thông báo; đây là nhánh ngoại lệ bắt buộc, không phải kết quả sạch.
4. **Dùng đồng hồ và dữ liệu cố định:** ngày mô phỏng cùng danh sách phiên bản literal làm đầu ra tái lập được, không cần tra nguồn trực tuyến hoặc cài gói. Giới hạn này phục vụ học chính sách, không thay thế bộ xử lý phiên bản và nguồn dữ liệu của hệ thống thật.

### 8.5. Những phần cố ý không mô phỏng

Chương trình không xác thực nguồn, chữ ký, schema báo cáo bên ngoài, alias, nhiều hệ sinh thái, định danh hiện vật hoặc chính sách ngoại lệ. Cũng không phân giải hay cài gói thật. Trong hệ thống vận hành, các lớp đó phải được xây dựng hoặc dùng từ công cụ phù hợp; đầu vào không hợp lệ phải làm job thất bại hoặc trả về cần xem xét, không bị chuyển thành `ALLOW`.

`tests_passed=True` là một dữ kiện của bài tập. Trong CI thật, một nhánh mã không được tự đặt cờ đó để thay bằng chứng kiểm thử. Tương tự, không cho phép người gửi thay đổi tự sửa ngày nguồn, cờ đầy đủ hoặc báo cáo kiểm kê để vượt gate. Các dữ kiện quyết định phát hành cần đến từ bước được kiểm soát và gắn với cùng hiện vật.

## 9. Đưa quy trình vào vòng đời phát hành

### 9.1. Trước và trong quá trình hợp nhất mã

Khi thêm phụ thuộc mới, ghi lý do chọn, chủ sở hữu, nguồn cung cấp và phạm vi sử dụng. Khi cập nhật, rà soát thay đổi khai báo cùng tập phiên bản được phân giải. Kiểm tra sớm giúp giảm chi phí sửa, nhưng kết quả của nhánh phát triển không thay thế kết quả của hiện vật cuối cùng.

Có thể tự động mở đề xuất nâng phiên bản để giảm công việc lặp lại. Đề xuất đó vẫn phải qua kiểm thử, rà soát và gate như các thay đổi khác. Không bật tự động hợp nhất mọi bản cập nhật chỉ dựa trên việc “là bản vá”.

### 9.2. Trong CI của bản phát hành

Một chuỗi kiểm soát dễ theo dõi là:

```mermaid
flowchart TD
    A["Khai báo và tập phiên bản được duyệt"] --> B["Dựng trong môi trường kiểm soát"]
    B --> C["Kiểm kê sản phẩm cuối và kiểm thử ứng dụng"]
    C --> D{"Bằng chứng đầy đủ và còn mới?"}
    D -->|Không| E["Giữ phát hành và bổ sung bằng chứng"]
    E --> C
    D -->|Có| F["Đối chiếu advisory và triage"]
    F --> G{"Đạt chính sách và kiểm thử?"}
    G -->|Không| H["Sửa tập phụ thuộc hoặc xử lý quyết định còn mở"]
    H --> A
    G -->|Có| I["Lưu kết quả gate theo định danh hiện vật"]
    I --> J["Triển khai đúng hiện vật đã kiểm tra"]
    J --> K["Xác nhận từng tiến trình và đánh giá lại khi có advisory mới"]
    K --> F
```

Điều quan trọng là không dựng một sản phẩm khác sau khi đã kiểm tra rồi đem sản phẩm khác đó đi phát hành. Nếu phải dựng lại hoặc thay đổi tập phụ thuộc, cần tạo lại bằng chứng tương ứng. Bản báo cáo tốt nên chỉ ra được hiện vật triển khai chính là hiện vật đã qua cổng.

Các job triển khai chỉ được chạy khi các bước bắt buộc hoàn tất theo chính sách. Hủy job, timeout, không tải được dữ liệu hoặc không đọc được báo cáo không được diễn giải thành thành công. Với báo cáo nội bộ, phân quyền đọc theo nhu cầu và giữ trong thời gian lưu trữ mà tổ chức quy định.

### 9.3. Khi triển khai và sau triển khai

Kiểm tra đơn vị triển khai thực sự đã chuyển sang định danh mới, bao gồm worker và tác vụ định kỳ. Theo dõi lỗi và các chỉ số liên quan trong khoảng quan sát đã chọn. Chỉ đóng việc khắc phục ở mức sản xuất khi phạm vi sản xuất đã được xác nhận; việc hợp nhất một pull request chỉ hoàn tất phần thay đổi mã.

Chuẩn bị phương án phục hồi, nhưng không mặc định quay về bản trước luôn là lựa chọn an toàn. Bản cũ có thể chứa vấn đề vừa sửa. Tùy mức rủi ro và khả năng tương thích dữ liệu, nhóm có thể cần sửa tiến lên, tắt tính năng liên quan hoặc dùng một hiện vật phục hồi khác đã được đánh giá. Quyết định vận hành cần có người chịu trách nhiệm và bằng chứng, không phải một bước rollback máy móc.

Khi có advisory mới sau phát hành, đối chiếu lại kiểm kê của các hiện vật còn đang được dùng, thay vì chỉ kiểm tra nhánh mã mới nhất. Chọn lịch kiểm tra và độ mới dữ liệu theo yêu cầu sản phẩm. Khi tổ chức ngừng hỗ trợ một phiên bản triển khai, ghi rõ phạm vi dừng theo dõi và trách nhiệm chuyển đổi, tránh để một instance cũ nằm ngoài danh sách quản lý.

## 10. Tình huống ra quyết định thường gặp

### Không có bản sửa được hỗ trợ

Xác nhận lại với thông tin nguồn, đánh giá khả năng loại bỏ hoặc thay thế phụ thuộc. Nếu có biện pháp giảm thiểu chính thức phù hợp, áp dụng và kiểm chứng cấu hình của mình. Nếu vẫn cần phát hành, phải đi theo quy trình chấp nhận rủi ro có thẩm quyền và thời hạn. Không tự phát minh trạng thái “đã sửa” khi chỉ giảm một phần rủi ro.

### Bản sửa gây lỗi tương thích

Giữ phát hiện và lỗi hồi quy thành hai việc có liên hệ. Xác định hợp đồng bị thay đổi, sửa ứng dụng hoặc chọn một bản sửa khác được xác nhận phù hợp. Không bỏ pin để resolver chọn bất kỳ phiên bản nào, không bỏ kiểm thử và không ép cài bỏ qua ràng buộc chỉ để tạo một bản dựng xanh.

### Cảnh báo có vẻ không áp dụng

Ghi điều kiện của advisory và bằng chứng cấu hình/đóng gói cụ thể. Cho người phù hợp rà soát kết luận, giới hạn nó vào đúng sản phẩm và hiện vật. Nếu chưa có bằng chứng đủ chắc, để trạng thái cần xác minh; một dự đoán hợp lý chưa phải kết luận để miễn gate.

### Nguồn dữ liệu hoặc công cụ không hoạt động

Thử lại theo quy trình vận hành và giữ nguyên dấu hiệu lỗi. Có thể dùng bản chụp cục bộ đã được phê duyệt nếu chính sách cho phép và còn đáp ứng độ mới. Không đổi cấu hình sang bỏ qua toàn bộ phát hiện. Đường phát hành khẩn, nếu có, vẫn phải ghi nhận người phê duyệt và rủi ro cụ thể.

### Cùng lỗi xuất hiện trong nhiều sản phẩm

Gom việc xử lý theo thành phần để phối hợp nâng cấp, nhưng giữ trạng thái đóng riêng cho từng hiện vật và nơi triển khai. Một image web đã sửa không chứng minh gói CLI hay worker độc lập đã sửa theo.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao không đủ | Cách làm thay thế |
|---|---|---|
| Chỉ xem phụ thuộc khai báo trực tiếp | Bỏ sót thành phần do gói cha kéo vào | Kiểm kê tập phân giải và sản phẩm cuối |
| Chỉ chạy kiểm tra trên máy lập trình | Không đại diện các nền tảng và tiến trình phát hành | Gắn báo cáo với từng hiện vật đích |
| Dùng `pip check` như công cụ tra advisory | Chỉ xác nhận quan hệ tương thích đã khai báo | Tách kiểm tra tương thích và đối chiếu advisory |
| Chỉ đếm số lượng cảnh báo | Mất ngữ cảnh, alias và phạm vi | Quản lý từng phát hiện với bằng chứng triage |
| Coi không có phát hiện là không có rủi ro | Dữ liệu và công cụ có giới hạn | Báo cả phạm vi, độ mới và chất lượng lần chạy |
| Xóa pin hoặc bỏ hash để cài được | Mất khả năng kiểm soát đầu vào | Phân giải lại có chủ đích và duyệt hiện vật mới |
| Tự miễn mọi gói dev | Có thể bỏ qua rủi ro trong CI/build | Đánh giá theo phạm vi và vai trò thực tế |
| Dùng allowlist không hạn | Rủi ro trở thành tồn đọng vô hình | Ngoại lệ hẹp, có người duyệt và hết hạn |
| Đóng việc khi pull request hợp nhất | Chưa xác nhận sản phẩm đang chạy | Kiểm tra hiện vật và triển khai theo phạm vi đóng việc |

## Bài thực hành

### Đề bài

Dùng duy nhất fixture ở mục 8. Mỗi bài là một tình huống độc lập, bắt đầu từ bản sao mới, mặc định dùng `INVENTORY`, `FEED`, ngày `2030-04-10` và `tests_passed=True` trừ khi đề ghi khác. Chỉ đọc và thay dữ liệu tổng hợp trong bộ nhớ; không tìm gói thật hoặc bổ sung thao tác mạng.

1. **Đối chiếu chính sách:** giữ `fixture-codec` ở `1.4.0` nhưng đổi scope của nó thành `"dev"`. Ghi quyết định gate, mã advisory gây chặn và một câu giải thích theo chính sách ví dụ.
2. **Đầu vào không được hỗ trợ:** trong một bản sao dữ liệu, đổi mức độ của `LOCAL-ADVISORY-001` thành `"unknown"`. Ghi quyết định, mã lý do và việc cần làm để tiếp tục mà không tự hạ mức độ.
3. **Biên thời gian:** đặt ngày đánh giá thành `2030-04-17` rồi `2030-04-18`, vẫn dùng nguồn có ngày `2030-04-10` và kiểm kê `after_all` sau hai lần thay phiên bản ở mục 8. Lập bảng hai dòng gồm ngày, tuổi dữ liệu và quyết định; giữ kiểm thử mô phỏng đạt.
4. **Đóng việc theo triển khai:** nhóm đã tạo `fixture-release-19`, nhưng một worker còn dùng `fixture-release-17`. Viết trạng thái công việc trong hai câu và nêu bằng chứng còn thiếu để đóng phạm vi worker; không dùng câu “đã sửa hoàn toàn”.
5. **Tổng hợp hồ sơ thay đổi:** ứng dụng API và worker dùng chung định dạng thông điệp; một phụ thuộc bắc cầu cần nâng từ phiên bản cũ sang ứng viên sửa đã được nguồn nội bộ duyệt. Chưa có bằng chứng kiểm thử hay triển khai. Viết danh sách bằng chứng phải có trong đề xuất nâng và điều kiện đóng việc cho từng tiến trình. Không viết ca khai thác hoặc tự coi ứng viên đã được kiểm chứng trên ứng dụng.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Vẫn `BLOCK` do `LOCAL-ADVISORY-001`. Mô hình ví dụ chặn high/critical ở mọi scope hợp lệ và không có chức năng miễn tự động cho dev; đổi phạm vi không thay đổi phiên bản khớp cảnh báo.
2. `NEEDS_REVIEW`, lý do `unsupported-advisory`, vì mức độ không được chính sách hiểu. Cần bổ sung/chuẩn hóa thông tin từ nguồn được chấp nhận và đánh giá lại; không tự đổi về low để làm gate xanh.
3. Kết quả hai mốc như sau; điều kiện kiểm tra là `age > 7`, không phải `age >= 7`. Ngưỡng bảy ngày chỉ là chính sách giả lập.

   | Ngày đánh giá | Tuổi dữ liệu | Quyết định |
   |---|---:|---|
   | `2030-04-17` | 7 ngày | `ALLOW` |
   | `2030-04-18` | 8 ngày | `NEEDS_REVIEW` |

4. Có thể ghi: “Bản dựng mới đã có tập phiên bản sửa trong dữ liệu mô phỏng; việc khắc phục triển khai còn mở vì worker vẫn dùng bản dựng cũ.” Cần cập nhật và xác minh worker trước khi đóng phạm vi đó.
5. Cần chuỗi phụ thuộc và ràng buộc của gói cha, diff tập pin, hiện vật mục tiêu, lý do ứng viên sửa phù hợp, kiểm thử API/serialization/retry/idempotency bằng dữ liệu tổng hợp, báo cáo advisory mới và bằng chứng từng tiến trình được triển khai đúng hiện vật.

</details>

## Câu hỏi tự kiểm tra

Các câu hỏi sau dùng sản phẩm mẫu ở mục 8 để kiểm tra lập luận, không yêu cầu sửa mã hay chạy môi trường thật.

1. Vì sao một phụ thuộc bắc cầu lại chặn bản phát hành ban đầu?
2. Vì sao nâng riêng `fixture-codec` chưa cho kết quả `ALLOW`? `ALLOW_WITH_TRACKING` khác `ALLOW` ở điểm nào?
3. Khi mọi phiên bản đều đã thay đổi, dữ liệu cũ hoặc nhập chưa xong còn có thể chặn không? Vì sao?
4. Vì sao `tests_passed=False` vẫn chặn khi không còn khớp advisory nào?
5. Nếu đổi cách viết `fixture-codec` thành `Fixture_Codec` trong một bản sao, phần nào của chương trình giữ được việc đối chiếu tên? Điều đó có xử lý luôn khoảng phiên bản không?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Thành phần bắc cầu vẫn có mặt trong kiểm kê của bản dựng. `fixture-codec` ở phiên bản literal khớp `LOCAL-ADVISORY-001` mức high nên thuộc điều kiện chặn; nguồn gốc trực tiếp hay bắc cầu không tự tạo miễn trừ.
2. `fixture-docs` vẫn khớp advisory medium. `ALLOW_WITH_TRACKING` cho đi tiếp kèm phát hiện phải theo dõi theo chính sách ví dụ, còn `ALLOW` không có phát hiện trong tập dữ liệu và phạm vi đang kiểm tra; cả hai đều không phải chứng nhận an toàn tuyệt đối.
3. Có. Nhánh kiểm tra chất lượng bằng chứng trả `NEEDS_REVIEW` trước khi xét phát hiện, bởi thiếu dữ liệu đủ điều kiện thì kết quả không khớp không đáng dùng để cho phát hành.
4. Gate kết hợp điều kiện về advisory với kiểm thử ứng dụng. Sửa phiên bản nhưng làm hỏng hợp đồng ứng dụng vẫn không đáp ứng yêu cầu phát hành, nên trả `BLOCK` với lý do `required-tests-failed`.
5. `normalize_name` thay các nhóm `.`, `_`, `-` bằng `-` rồi chuyển về chữ thường, nên hai tên cùng trở thành `fixture-codec`. Hàm chỉ chuẩn hóa tên; so phiên bản trong fixture vẫn là khớp literal, không phải xử lý khoảng phiên bản PEP 440.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi mã bản dựng và định danh hiện vật cho từng CLI, web, worker hoặc tác vụ định kỳ thuộc phạm vi phát hành.
- [ ] Đối chiếu khai báo, tập đã phân giải và kiểm kê hiện vật cuối; ghi đủ phụ thuộc trực tiếp, bắc cầu và các scope được kiểm tra.
- [ ] Ghi Python, nền tảng, extras và giới hạn báo cáo để không coi kiểm kê gói Python là kiểm kê toàn bộ image.
- [ ] Xác nhận công cụ hoàn tất, nguồn advisory đúng phạm vi và dữ liệu còn trong ngưỡng độ mới của chính sách đã duyệt.
- [ ] Lưu triage cho từng phát hiện, bao gồm người phụ trách và bằng chứng cho kết luận không áp dụng nếu có.
- [ ] Rà soát diff pin, hash và ràng buộc gói cha; ứng viên sửa có nguồn xác nhận và phù hợp nền tảng đích.
- [ ] Dựng lại từ tập phụ thuộc được duyệt và lưu kiểm kê cùng kết quả hồi quy ứng dụng cho chính hiện vật mới.
- [ ] Kiểm chứng nhánh lỗi dữ liệu, dữ liệu quá hạn và kiểm thử thất bại đều ngăn phát hành; không chuyển lỗi thành báo cáo sạch.
- [ ] Kiểm tra ngoại lệ có phạm vi, người duyệt độc lập và hạn còn hiệu lực; không dùng allowlist toàn cục vô thời hạn.
- [ ] Lưu kết quả gate, bằng chứng triển khai từng tiến trình và phương án phục hồi đã đánh giá; chưa đóng việc nếu còn đơn vị chạy hiện vật cũ.

## Kết luận

Quản lý lỗ hổng phụ thuộc là một vòng lặp: **kiểm kê đúng bản dựng → đối chiếu dữ liệu có chất lượng → triage có căn cứ → sửa tập phiên bản → kiểm thử và dựng lại → qua cổng phát hành → xác nhận triển khai → đánh giá lại khi thông tin thay đổi**.

Một quy trình tốt không chỉ tạo báo cáo xanh. Nó trả lời được thành phần nào đã được thay đổi, vì sao thay đổi đó phù hợp, hiện vật nào đã qua kiểm tra và rủi ro nào vẫn còn người chịu trách nhiệm xử lý.

## Tài liệu tham khảo

- [PyPA: Names and normalization](https://packaging.python.org/en/latest/specifications/name-normalization/): tra quy tắc chuẩn hóa tên distribution trước khi nối kiểm kê với dữ liệu advisory.
- [PyPA: Version specifiers](https://packaging.python.org/en/latest/specifications/version-specifiers/): tra ngữ nghĩa phiên bản và ràng buộc phiên bản Python; không dùng thứ tự chuỗi thay cho bộ phân tích phù hợp.
- [pip: pip inspect](https://pip.pypa.io/en/stable/cli/pip_inspect/): tra báo cáo JSON của môi trường đã cài để xây dựng bằng chứng kiểm kê đúng interpreter.
- [pip: pip check](https://pip.pypa.io/en/stable/cli/pip_check/): tra phạm vi kiểm tra tương thích phụ thuộc, phân biệt với đối chiếu advisory và kiểm thử ứng dụng.
- [pip: Secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/): tra hash-checking và yêu cầu kiểm soát hiện vật khi cài đặt từ requirements.
- [OSV: Documentation](https://google.github.io/osv.dev/): tra mô hình dữ liệu và hạ tầng advisory để hiểu nguồn đối chiếu; lab trong bài không gọi dịch vụ trực tuyến.
