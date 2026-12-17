# Xác minh quyền xuất bản và token cho kho thử nghiệm, công khai hoặc nội bộ trước phát hành

> **Trọng tâm bài học:** đối chiếu ngoại tuyến metadata giả lập về phê duyệt, môi trường, danh tính và artifact để nhận diện hồ sơ trước phát hành chưa đủ điều kiện. **Nguyên tắc cốt lõi:** chỉ chấp nhận quyền tối thiểu khớp đúng chính sách; thiếu bằng chứng hoặc có mâu thuẫn thì dừng, không suy ra hiệu lực thông tin xác thực hay thực hiện xuất bản.

## Mục tiêu học tập

- Phân biệt bằng chứng xác thực, phân quyền và phê duyệt phát hành trong một hồ sơ giả lập.
- Đối chiếu môi trường, danh tính, dự án, phiên bản và manifest với chính sách đã cho.
- Phát hiện quyền vượt mức hoặc cấu hình publisher không khớp mà không mở rộng quyền.
- Xác định tác động của thời hạn rà soát, phê duyệt và thay đổi artifact bằng dữ kiện cố định.
- Lập kết luận ngoại tuyến có mã lý do và giới hạn bằng chứng, không sử dụng bí mật hoặc kết nối kho.

Một ứng dụng Python có thể đã vượt qua kiểm thử, tạo được wheel và có phiên bản chính xác nhưng vẫn chưa đủ điều kiện phát hành. Danh tính được chọn có thể chỉ được đọc gói, quyền ghi có thể thuộc kho thử nghiệm thay vì kho chính thức, hoặc cấu hình đích có thể bị một nguồn khác ghi đè. Với gói nội bộ, chọn sai kho còn có thể làm lộ mã nguồn và metadata kinh doanh.

Trong chương **Đóng gói và kiểm chứng** của module **PYTHON_APPLICATION_DEVELOPMENT**, bài này tập trung vào cổng kiểm soát ngay trước phát hành: gắn đúng sản phẩm đóng gói với đúng kho, đúng danh tính và đúng phạm vi cho phép. Nguyên tắc áp dụng cho công cụ dòng lệnh, thư viện hỗ trợ API, dịch vụ web và tác vụ nền được phân phối dưới dạng gói Python. Quyền xuất bản gói không phải quyền triển khai máy chủ WSGI/ASGI, chạy migration hay truy cập cơ sở dữ liệu của ứng dụng.

Sau bài học, bạn cần phân biệt được xác thực với phân quyền; lập bảng kiểm riêng cho kho thử nghiệm, công khai và nội bộ; đánh giá phạm vi của API token hoặc cấu hình Trusted Publishing bằng metadata; và đưa ra quyết định dừng khi bằng chứng chưa đủ.

> **Ranh giới thực hành:** toàn bộ dữ liệu, danh tính, mã hồ sơ, thời điểm và chính sách ví dụ trong bài đều giả lập. Không có giá trị token, mật khẩu hay thông tin xác thực. Các ví dụ không đọc biến môi trường, keyring hoặc tệp bí mật; không kết nối registry; không thử đăng nhập; không tạo token; không xuất bản và không thực thi ứng dụng. Chỉ đọc, suy luận và đối chiếu chính sách ngoại tuyến. Kết quả đạt của bài tập không phải bằng chứng một token thật còn hợp lệ.

## 1. Hiểu đúng điều đang được xác minh

### Ba câu hỏi không thể thay thế nhau

| Lớp kiểm soát | Câu hỏi | Bằng chứng phù hợp trong hồ sơ trước phát hành |
|---|---|---|
| Xác thực, authentication | Danh tính nào sẽ được dùng? | Mã bản ghi danh tính và cơ chế xác thực được người có thẩm quyền xác nhận |
| Phân quyền, authorization | Danh tính đó được làm gì trên kho và dự án nào? | Vai trò, phạm vi dự án, namespace, hành động được phép và trạng thái quyền trong bản rà soát |
| Phê duyệt phát hành | Nhóm có cho phép đưa đúng phiên bản và artifact này lên đúng đích lúc này không? | Phiếu phê duyệt gắn với phiên bản, manifest artifact và thời hạn hiệu lực |

Có quyền kỹ thuật không đồng nghĩa có phê duyệt nghiệp vụ. Ngược lại, một phiếu phê duyệt không tự tạo quyền trên registry. Trường `Author` trong metadata hay quyền quản trị Git cũng không chứng minh quyền quản lý dự án trên kho gói.

Có thể mô hình hóa điều kiện tiếp tục như sau:

```text
Đúng đích
  VÀ đúng dự án, phiên bản, tập artifact
  VÀ đúng danh tính hoặc publisher
  VÀ quyền đủ nhưng không rộng hơn chính sách cho phép
  VÀ bằng chứng quyền còn trong thời hạn rà soát
  VÀ có phê duyệt phát hành tương ứng
    -> đủ điều kiện chuyển sang bước kiểm soát tiếp theo

Sai bất kỳ điều kiện nào hoặc không biết
    -> DỪNG, không tự đổi kho, không tự tăng quyền
```

Đây là nguyên tắc **fail closed**: dữ liệu thiếu không được hiểu là đồng ý. Trạng thái `UNKNOWN` khác trạng thái `DENIED` về nguyên nhân, nhưng cả hai đều chặn bước phát hành.

```mermaid
flowchart TD
    A["Yêu cầu và chính sách giả lập"] --> B["Đối chiếu môi trường và phân loại artifact"]
    B --> C{"Đúng đích được duyệt?"}
    C -->|Không| X["BLOCKED: ghi điểm mâu thuẫn"]
    C -->|Có| D["Đối chiếu danh tính và quyền tối thiểu"]
    D --> E["Đối chiếu phê duyệt, manifest và thời hạn"]
    E --> F{"Đủ bằng chứng và khớp chính sách?"}
    F -->|Thiếu bằng chứng| Y["EVIDENCE_MISSING: dừng xem xét"]
    F -->|Có mâu thuẫn| X
    F -->|Có| G["POLICY_MATCH: chỉ chuyển vòng xem xét hồ sơ"]
```

Sơ đồ mô tả quyết định trên hồ sơ đã làm sạch, không phải luồng đăng nhập, cấp quyền hay gửi artifact. Nếu dữ kiện đích chưa có thay vì đã biết sai, cũng phải dừng với `EVIDENCE_MISSING`.

### Quyền tối thiểu là một giao của nhiều giới hạn

Một quyền xuất bản nên bị giới hạn đồng thời theo **kho**, **dự án/namespace**, **hành động**, **danh tính thực thi** và **điều kiện sử dụng**. Ví dụ, quyền mô hình hóa là “đưa bản phân phối mới của `acme-orders` vào namespace `team-alpha` trên kho nội bộ”, không phải “quản trị mọi gói của công ty”.

Các từ `upload`, `delete`, `admin` trong ví dụ là nhãn chính sách học tập, không phải tên scope dùng chung cho mọi nhà cung cấp. Khi áp dụng thực tế, phải có bảng ánh xạ sang mô hình quyền của registry cụ thể. Không suy ra một API token luôn có thể tách riêng quyền ghi với quyền xóa chỉ vì mô hình của bài tách chúng.

## 2. Tách biệt kho thử nghiệm, công khai và nội bộ

### Danh tính và sự cho phép phải đi cùng môi trường

| Đích | Điều cần chứng minh | Nhầm lẫn cần tránh |
|---|---|---|
| Kho thử nghiệm | Được phép dùng môi trường thử; danh tính và dự án thuộc đúng kho thử | Thấy cùng tên dự án rồi cho rằng quyền ở kho chính thức cũng áp dụng |
| Kho công khai | Có quyền xuất bản đúng dự án; được phép công khai mã, tài liệu và metadata của bản phân phối | Coi “cài được” hoặc “đã thử thành công” là phê duyệt công khai |
| Kho nội bộ | Đúng tenant/tổ chức, namespace, repository có khả năng nhận ghi, đối tượng được đọc theo chính sách | Mặc định kho có đăng nhập là riêng tư đúng mức hoặc mọi repository đều nhận upload |

TestPyPI và PyPI có cơ sở dữ liệu, tài khoản riêng. Vì vậy, một tài khoản hoặc cấu hình đã dùng ở TestPyPI không chứng minh quyền tương ứng ở PyPI. TestPyPI có thể được dọn dữ liệu định kỳ, nên cũng không nên dùng sự tồn tại lâu dài của dữ liệu thử làm bằng chứng lưu trữ. [Hướng dẫn Using TestPyPI của PyPA](https://packaging.python.org/en/latest/guides/using-testpypi/).

Kho thử nghiệm không mặc nhiên là kho bí mật. Theo chính sách an toàn của bài, một artifact có mã hoặc thông tin chỉ dành cho nội bộ phải bị chặn ở cả đích công khai lẫn đích thử công khai. Muốn thử gói kín, cần môi trường thử riêng được tổ chức phê duyệt.

### Phân biệt địa chỉ tải gói và địa chỉ nhận xuất bản

Địa chỉ phục vụ việc cài đặt không nhất thiết là địa chỉ nhận upload. Trong bài, chỉ phân biệt đích bằng metadata giả lập; không cung cấp hoặc truy cập endpoint thật:

| Môi trường giả lập | Metadata đích cần đối chiếu |
|---|---|
| Công khai | `registry_id: public-demo`, phân loại nội dung được phép công khai |
| Thử công khai | `registry_id: public-test-demo`, phê duyệt riêng cho môi trường thử |
| Nội bộ | `registry_id: internal-demo`, đúng tenant/namespace giả lập và đích ghi đã duyệt |

Không tự sửa đường dẫn đích dựa vào cách đặt tên. [Đặc tả `.pypirc` của PyPA](https://packaging.python.org/en/latest/specifications/pypirc/) là nguồn tra cứu mô hình cấu hình; bài chỉ đối chiếu bản mô tả đã làm sạch và không áp dụng cấu hình lên hệ thống thật.

Một alias như `production` chỉ là nhãn cấu hình. Điều cần đối chiếu là URL hiệu lực đầy đủ, kho/tenant đích và chính sách đã duyệt. Không dùng phép kiểm tra chuỗi kiểu “URL có chứa tên công ty” để quyết định nơi gửi thông tin xác thực. Một đường dẫn khác trên cùng host cũng có thể trỏ đến repository khác. Với kho nội bộ, cả host và đường dẫn phải nằm trong danh sách đích được duyệt.

### Gắn đúng tên dự án với artifact

Tên gói phân phối trên registry có thể khác tên dùng trong câu lệnh import. Cổng kiểm soát cần dựa vào tên phân phối trong metadata của artifact đã được rà soát, không dựa vào tên folder hoặc module import.

Khi so sánh tên dự án theo quy tắc đóng gói Python, chuyển về chữ thường và thay mỗi chuỗi liên tiếp gồm dấu chấm, gạch dưới hoặc gạch ngang thành một dấu gạch ngang. Vì vậy `Acme_Orders` và `acme-orders` biểu diễn cùng tên chuẩn hóa, không phải hai phạm vi quyền tách biệt. Cần kiểm tra định dạng tên trước khi chuẩn hóa. [Đặc tả Names and normalization của PyPA](https://packaging.python.org/en/latest/specifications/name-normalization/).

Việc chuẩn hóa tên không chứng minh quyền sở hữu. Tên trống trên một bản mô phỏng cũng không chứng minh tên đó sẵn có trên kho thật.

## 3. Rà soát API token và Trusted Publishing bằng metadata

### 3.1. Vai trò người dùng không phải quyền quản trị mã nguồn

Trên PyPI, vai trò Maintainer được phép tải lên bản phát hành, còn Owner có thêm quyền quản trị dự án và cộng tác viên. Không cần cấp Owner chỉ để đáp ứng nhu cầu xuất bản thông thường. Mời một người nhưng họ chưa chấp nhận lời mời cũng không nên được ghi nhận như quyền đã có hiệu lực. [Tài liệu Managing Project Collaborators của PyPI](https://docs.pypi.org/project-management/managing-collaborators/).

Trong hồ sơ phát hành, lưu mã bản rà soát vai trò, phạm vi và người xác nhận. Không lưu ảnh có thông tin nhạy cảm không cần thiết. Quyền quản trị source repository, quyền xem dashboard CI và quyền ghi package registry là những quan hệ riêng cần được đối chiếu, không suy diễn qua lại.

### 3.2. API token: xác minh bản ghi quyền, không quan sát giá trị bí mật

API token là thông tin xác thực nhạy cảm. Tên hiển thị “release” hay “test” không chứng minh issuer, phạm vi hoặc trạng thái của nó. Bài học chỉ sử dụng **bản ghi metadata về quyền**, không cần giá trị token.

Một bản ghi rà soát cần trả lời được:

- Token thuộc hệ thống/kho nào, và bản ghi danh tính nào sẽ được job sử dụng?
- Phạm vi là đúng dự án hay toàn tài khoản? Có rộng hơn mục tiêu phát hành không?
- Quyền được cấp bởi ai, theo hồ sơ nào, và lần rà soát gần nhất là khi nào?
- Trạng thái đã thu hồi, chưa rõ hay chưa bị thu hồi tại thời điểm rà soát?
- Nhà cung cấp có thời hạn token không? Nếu không có, nhóm đặt hạn rà soát quyền như thế nào?
- Ai được thay đổi tham chiếu đến danh tính trong quy trình phát hành?

PyPI hỗ trợ API token ở phạm vi toàn tài khoản hoặc một dự án cụ thể; tài liệu khuyến nghị thu hẹp tới các dự án tối thiểu cần thiết khi dùng trong CI. Với CI được hỗ trợ, PyPI khuyến nghị Trusted Publishing thay cho việc tự quản lý token dài hạn. [Tài liệu Publishing to PyPI](https://docs.pypi.org/publishing/publishing-to-pypi/).

Nếu một dự án chưa tồn tại, không thể mặc định đã có token giới hạn vào dự án ấy. Tách quy trình khởi tạo dự án khỏi phát hành định kỳ. Yêu cầu phương án khởi tạo được phê duyệt riêng, ưu tiên cơ chế được nhà cung cấp hỗ trợ; không chữa thiếu quyền bằng cách lấy token toàn tài khoản của người khác. Đối với PyPI, tài liệu có quy trình pending Trusted Publisher cho dự án mới. [Tài liệu Publishing to PyPI](https://docs.pypi.org/publishing/publishing-to-pypi/).

**Thời hạn token và thời hạn phê duyệt khác nhau.** Nhà cung cấp có thể không cung cấp thời điểm hết hạn cho một loại token. Trong trường hợp đó, không được tự ghi một ngày hết hạn rồi coi đó là cơ chế cưỡng chế của registry. Nhóm vẫn có thể yêu cầu bản rà soát quyền chỉ được dùng trong một khoảng thời gian ngắn. Đó là quy tắc nội bộ, không phải tính năng mặc định của PyPI.

### 3.3. Trusted Publishing: kiểm chứng quan hệ tin cậy

Trusted Publishing dùng danh tính do nhà cung cấp CI phát hành để registry cấp quyền ngắn hạn theo cấu hình tin cậy. Đây không phải quyền được suy ra chỉ từ việc workflow chạy thành công. Với GitHub Actions, cấu hình PyPI nhận diện chủ repository, repository và tên tệp workflow; có thể bổ sung tên environment. Phải đối chiếu đúng các trường này, không chỉ tên tổ chức. [Tài liệu Adding a Trusted Publisher của PyPI](https://docs.pypi.org/trusted-publishers/adding-a-publisher/).

Ví dụ metadata giả lập, không phải cấu hình CI có thể thực hiện upload:

```yaml
publisher_review:
  record_id: PUBLISHER-REVIEW-DEMO-03
  registry_id: public-demo
  project: acme-orders
  provider: github-actions
  repository_owner: training-org-demo
  repository_name: application-demo
  workflow_filename: release.yml
  environment: public-release-demo
  environment_approval_required: true
  reviewed_state: matches-approved-policy
```

Trong bài, yêu cầu environment có phê duyệt là **chính sách của nhóm giả lập**, không khẳng định mọi provider đều bắt buộc hoặc đều có cùng tính năng. Metadata `environment_approval_required: true` cũng không tự bật bảo vệ trên hệ thống thật.

Khi rà soát thiết kế, cần giới hạn job có quyền nhận danh tính phát hành, tách công đoạn build/kiểm thử khỏi công đoạn dùng quyền xuất bản, và kiểm soát người được sửa workflow. Trusted Publishing không chứng minh mã nguồn an toàn; quyền ngắn hạn vẫn nhạy cảm và cấu hình tin cậy phải được bảo vệ như một phương tiện cấp quyền. [Mô hình bảo mật Trusted Publishing của PyPI](https://docs.pypi.org/trusted-publishers/security-model/).

Không nên mặc định một publisher chỉ tác động tới một dự án. Trên PyPI, cùng một cấu hình publisher có thể được nhiều dự án tin cậy; phạm vi quyền ngắn hạn có thể bao gồm các dự án cùng khớp. Hồ sơ rà soát phải liệt kê tập dự án thực sự được chính sách cho phép. [Mô tả kỹ thuật Trusted Publishing của PyPI](https://docs.pypi.org/trusted-publishers/internals/).

### 3.4. Kho nội bộ cần ánh xạ riêng

Không áp tên vai trò hoặc cơ chế API token của PyPI lên mọi registry nội bộ. Nhà cung cấp có thể phân quyền theo tổ chức, project, namespace, repository hoặc tài khoản dịch vụ. Một repository chỉ làm proxy/cache có thể không phải đích ghi được phê duyệt.

Bản rà soát nội bộ tối thiểu cần có: tài liệu phiên bản đang dùng; kho/namespace chính xác; quyền nào tương ứng với xuất bản; quyền tạo gói mới và thêm phiên bản khác nhau hay không; phương thức xác thực được hỗ trợ; chính sách TLS/CA; và quyền đọc artifact sau phát hành. Khi một mục chưa được chủ kho xác nhận, ghi `UNKNOWN` và dừng. Không kiểm tra bằng cách thử lần lượt token, đoán namespace hay đổi sang đích ít hạn chế hơn.

## 4. Quy trình preflight không tạo tác động bên ngoài

### Bước A: Chốt yêu cầu phát hành

Lập một yêu cầu chứa tên phân phối đã chuẩn hóa, phiên bản, mã manifest của tập artifact, mức phân loại dữ liệu và đích dự kiến. Manifest ở đây là bản liệt kê artifact đã được công đoạn đóng gói chuẩn bị và kiểm chứng, không phải wildcard lấy mọi tệp đang có trong thư mục.

Mã manifest giúp gắn phê duyệt với đúng tập tệp. Nếu build lại tạo artifact khác, kể cả giữ nguyên phiên bản, cần đánh giá lại sự ràng buộc này. Kiểm tra quyền không thay cho kiểm thử ứng dụng, kiểm tra nội dung wheel/sdist hay rà soát phụ thuộc.

### Bước B: Xác định đích hiệu lực và nguồn cấu hình

Đối chiếu bản mô tả cấu hình đã được làm sạch với chính sách đích. Bản mô tả chỉ cần chứa tên nguồn, alias, URL và trạng thái đối chiếu, không chứa credential. Phải tính đến tham số công cụ, biến cấu hình của job, tệp cấu hình và cơ chế cấp danh tính của runner.

Twine có thể đọc `.pypirc`, tham số dòng lệnh và biến môi trường. Tài liệu nêu tùy chọn dòng lệnh ưu tiên hơn tùy chọn qua biến môi trường; `--repository-url` ghi đè lựa chọn `--repository`. Do đó không đủ để chỉ nhìn alias của repository. Chế độ non-interactive chỉ ngăn nhắc nhập dữ liệu khi thiếu, không phải dry-run hoặc bằng chứng có quyền. [Tài liệu cấu hình và tùy chọn Twine](https://twine.readthedocs.io/en/stable/).

Trong bài tập, không mở hoặc xuất toàn bộ môi trường, `.pypirc`, keyring hay kho bí mật. Không dùng log debug chứa header xác thực. Với thiết kế thực tế, chỉ dùng bản xuất metadata đã được làm sạch và kiểm soát nguồn của nó. Trường password trong `.pypirc` lưu dạng văn bản thuần nên tệp có chứa bí mật không phải tài liệu có thể đưa vào repository hoặc hồ sơ chia sẻ. [Đặc tả `.pypirc`](https://packaging.python.org/en/latest/specifications/pypirc/).

### Bước C: Đối chiếu bằng chứng phân quyền

So sánh yêu cầu với bản rà soát quyền do chủ thể có thẩm quyền cung cấp: đúng registry, đúng danh tính, đúng dự án, quyền cần thiết và trạng thái chưa bị thu hồi **tại thời điểm rà soát**. Không biến một trường tự khai trong metadata ứng dụng thành bằng chứng phân quyền.

Đặt thời hạn cho phép sử dụng bản rà soát. Nếu quyền thay đổi sau khi đã chụp metadata, snapshot cũ không còn đủ cơ sở quyết định. Khoảng cách giữa kiểm tra và sử dụng là một rủi ro cần quản lý, không thể xóa bỏ bằng việc ghi chữ “đã kiểm tra”. Trong vận hành thực, khi có sự kiện thay đổi danh tính hoặc chính sách phải rà soát lại trước hành động được phép; bài này không thực hiện hành động đó.

### Bước D: Đối chiếu phê duyệt và độ bí mật của artifact

Phê duyệt cần khớp đích, phiên bản và manifest. Đặc biệt, gói công khai phải được phép công khai cả nội dung phân phối lẫn metadata và tài liệu đi kèm. Một phiên bản nội bộ đã được duyệt không tự động được duyệt cho PyPI.

Kết quả kiểm tra mô tả gói bằng công cụ đóng gói không xác minh quyền registry. Chẳng hạn, tài liệu Twine mô tả `check` là kiểm tra khả năng hiển thị long description; kết quả đó không chứng minh token hay vai trò xuất bản hợp lệ. [Tài liệu lệnh Twine](https://twine.readthedocs.io/en/stable/).

### Bước E: Kết luận có giới hạn

Chỉ dùng một trong ba kết luận trong hồ sơ học tập:

- `POLICY_MATCH`: metadata đủ và khớp chính sách ngoại tuyến, được chuyển sang vòng xem xét tiếp theo.
- `BLOCKED`: có điểm mâu thuẫn cụ thể, ghi mã lý do và điều kiện cần sửa.
- `EVIDENCE_MISSING`: chưa có bằng chứng có thẩm quyền hoặc bằng chứng đã cũ; không đoán kết quả.

Không dùng từ “token hoạt động” khi chỉ mới đối chiếu metadata. Cũng không dùng upload thử làm phép kiểm tra không tác động: một lần gửi thành công có thể đã tạo bản phát hành thật.

## 5. Sản phẩm mẫu: đối chiếu metadata ngoại tuyến bằng Python thuần

### Dữ kiện giả lập

Nhóm có ứng dụng `acme-orders`, phiên bản `1.4.0`, chỉ được đưa vào kho nội bộ `internal-demo`. Hồ sơ phê duyệt chỉ áp dụng cho manifest `ARTIFACT-SET-DEMO-07`. Bản rà soát quyền ghi nhận danh tính `publisher-demo` có quyền upload đúng dự án. Dữ kiện thời gian dưới đây là đồng hồ cố định của tình huống, không phải thời gian hiện tại.

Toàn bộ URL thực hành dùng miền `.invalid`; chúng là ký hiệu dữ liệu, không được truy cập. `GRANT-RECORD-DEMO-04` chỉ là mã hồ sơ tham chiếu, không phải token và không thể dùng xác thực. Đoạn mã chỉ minh họa nhánh kiểm tra **metadata API token**, không mô phỏng cấp OIDC hoặc kiểm tra chữ ký token.

```python
from datetime import datetime, timedelta
import re

policy = {
    "registry_id": "internal-demo",
    "upload_url": "https://packages.example.invalid/team-alpha/python/",
    "project": "acme-orders",
    "version": "1.4.0",
    "artifact_set_id": "ARTIFACT-SET-DEMO-07",
    "grant_record_id": "GRANT-RECORD-DEMO-04",
    "subject": "publisher-demo",
    "review_id": "REVIEW-DEMO-12",
    "review_valid_until": "2030-06-12T12:00:00+00:00",
    "approval_valid_until": "2030-06-12T11:00:00+00:00",
    "max_review_age_hours": 24,
}

snapshot = {
    "registry_id": "internal-demo",
    "upload_url": "https://packages.example.invalid/team-alpha/python/",
    "project": "Acme_Orders",
    "version": "1.4.0",
    "artifact_set_id": "ARTIFACT-SET-DEMO-07",
    "grant_record_id": "GRANT-RECORD-DEMO-04",
    "subject": "publisher-demo",
    "review_id": "REVIEW-DEMO-12",
    "reviewed_at": "2030-06-12T08:00:00+00:00",
    "grant_state": "not-revoked-at-review",
    "permissions": ["upload"],
    "project_scope": ["acme-orders"],
    "provider_expires_at": None,
}

AS_OF = "2030-06-12T10:00:00+00:00"
```

`provider_expires_at: None` biểu diễn tình huống bản rà soát xác nhận loại quyền này không có thời điểm hết hạn do provider cung cấp. Không dùng `None` để che việc chưa biết thời hạn; nếu chưa xác định được thì bản rà soát chưa hoàn chỉnh. Hai trường `review_valid_until` và `approval_valid_until` là giới hạn nội bộ do chính sách bài đặt ra.

### Logic đối chiếu chỉ dùng dữ liệu đã cho

```python
def canonical_name(value):
    if not isinstance(value, str) or re.fullmatch(
        r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?", value
    ) is None:
        raise ValueError("invalid project name")
    return re.sub(r"[-_.]+", "-", value).lower()


def instant(value):
    result = datetime.fromisoformat(value)
    if result.utcoffset() is None:
        raise ValueError("timezone required")
    return result


def preflight_metadata(policy, snapshot, as_of):
    reasons = []
    try:
        when = instant(as_of)
        if (snapshot["registry_id"], snapshot["upload_url"]) != (
            policy["registry_id"], policy["upload_url"]
        ):
            reasons.append("E_TARGET")

        project = canonical_name(policy["project"])
        if canonical_name(snapshot["project"]) != project:
            reasons.append("E_PROJECT")
        if (snapshot["version"], snapshot["artifact_set_id"]) != (
            policy["version"], policy["artifact_set_id"]
        ):
            reasons.append("E_ARTIFACT_APPROVAL")

        if (snapshot["grant_record_id"], snapshot["subject"]) != (
            policy["grant_record_id"], policy["subject"]
        ):
            reasons.append("E_IDENTITY")
        if snapshot["grant_state"] != "not-revoked-at-review":
            reasons.append("E_GRANT_STATE")
        if snapshot["permissions"] != ["upload"]:
            reasons.append("E_PERMISSION")
        scope = [canonical_name(name) for name in snapshot["project_scope"]]
        if scope != [project]:
            reasons.append("E_SCOPE")

        reviewed = instant(snapshot["reviewed_at"])
        review_end = instant(policy["review_valid_until"])
        max_age = timedelta(hours=policy["max_review_age_hours"])
        if (snapshot["review_id"] != policy["review_id"]
                or not reviewed <= when < review_end
                or when - reviewed > max_age):
            reasons.append("E_REVIEW")
        if when >= instant(policy["approval_valid_until"]):
            reasons.append("E_APPROVAL_TIME")
        expiry = snapshot["provider_expires_at"]
        if expiry is not None and when >= instant(expiry):
            reasons.append("E_PROVIDER_EXPIRY")
    except (KeyError, TypeError, ValueError, OverflowError):
        reasons.append("E_INVALID_METADATA")

    return {
        "decision": "BLOCKED" if reasons else "POLICY_MATCH",
        "reason_codes": sorted(set(reasons)),
    }
```

Đây là ví dụ đối chiếu dữ liệu có cấu trúc cố định để đọc và suy luận, không phải chương trình xác thực production. Nó không nhận bí mật, không đọc tệp, không đọc môi trường và không có lời gọi mạng hay công cụ xuất bản. `policy` cũng là đầu vào tin cậy của tình huống, không được để người gửi artifact tự thay đổi để làm kết quả đạt. Một hệ thống thật còn cần kiểm tra schema chặt, nguồn gốc dữ liệu, cơ chế bảo vệ chính sách và thẩm quyền của người duyệt.

Phép so sánh URL cố ý là so sánh chính xác với danh sách đích đã duyệt. Đoạn mã không tự sửa URL hay đi theo redirect. Phiên bản được so sánh chính xác với phiếu phát hành, không cố diễn giải mọi dạng phiên bản tương đương. Các giới hạn này giữ rõ phạm vi của ví dụ.

### Kết quả dự kiến khi đọc logic

Không cần chạy mã. Với mỗi dòng sau, bắt đầu lại từ bộ dữ kiện ban đầu và chỉ thay đổi điều được nêu:

| Thay đổi độc lập | Kết luận dự kiến | Vì sao |
|---|---|---|
| Không thay đổi | `POLICY_MATCH`, danh sách lý do rỗng | Mọi giá trị khớp; 10:00 nằm trong hai khoảng hiệu lực |
| `registry_id` thành `public-demo` | `BLOCKED`, `E_TARGET` | Yêu cầu chỉ được duyệt cho kho nội bộ |
| Thêm `admin` vào `permissions` | `BLOCKED`, `E_PERMISSION` | Quyền rộng hơn chính sách dù vẫn có upload |
| Thêm `another-project` vào `project_scope` | `BLOCKED`, `E_SCOPE` | Phạm vi không còn chỉ đúng dự án |
| Đổi `grant_state` thành `unknown` | `BLOCKED`, `E_GRANT_STATE` | Không đủ bằng chứng trạng thái |
| Đổi manifest thành `ARTIFACT-SET-DEMO-08` | `BLOCKED`, `E_ARTIFACT_APPROVAL` | Phê duyệt không bao phủ tập artifact mới |
| Đặt `AS_OF` đúng 11:00 cùng ngày | `BLOCKED`, `E_APPROVAL_TIME` | Mốc kết thúc phê duyệt không được tính là còn hiệu lực |
| Đặt `AS_OF` đúng 12:00 cùng ngày | `BLOCKED`, `E_REVIEW` và `E_APPROVAL_TIME` | Cả bản rà soát và phê duyệt đều không còn dùng được |

Kết quả `POLICY_MATCH` chỉ có nghĩa **các bản ghi giả lập nhất quán với chính sách giả lập**. Không có chữ ký, tính toàn vẹn artifact, hiệu lực token thật hay trạng thái registry nào được xác minh bởi đoạn mã này.

### Phân tích thiết kế của sản phẩm mẫu

1. **Gắn phê duyệt với artifact:** so sánh cả phiên bản và manifest giúp phát hiện tập tệp bị thay dù phiên bản giữ nguyên. Vì vậy nhánh đổi sang `ARTIFACT-SET-DEMO-08` phải bị chặn, không kế thừa phê duyệt cũ.
2. **Chỉ cho phép phạm vi tối thiểu:** yêu cầu đúng một dự án và đúng hành động `upload` để phát hiện phần quyền dư. Đây là chính sách mô hình hóa, không phải thao tác thay đổi quyền của registry.
3. **Tách các cửa sổ thời gian:** hạn rà soát, hạn phê duyệt và hạn do provider cung cấp có ý nghĩa khác nhau. Mốc kết thúc bị loại khỏi khoảng hợp lệ, nên đúng 11:00 cũng bị chặn dù bản rà soát còn hạn.
4. **Đầu ra có thể rà soát nhưng không chứa bí mật:** chỉ trả quyết định và mã lý do trên dữ liệu cố định. Trường thiếu hoặc sai kiểu được chặn bằng `E_INVALID_METADATA`; hồ sơ thiếu bằng chứng có thẩm quyền vẫn phải phân loại `EVIDENCE_MISSING` ở vòng rà soát, không coi việc đối chiếu cấu trúc là xác thực thật.

Kịch bản đầu-cuối gồm yêu cầu nội bộ, chính sách và snapshot giả lập, các bước đối chiếu, rồi quyết định cùng mã lý do. Biên đổi manifest hoặc hết hạn đã có kết quả mong đợi trong bảng; người học chỉ đọc và suy luận, không chạy mã.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai trong hồ sơ đã làm sạch | Nguyên nhân và hệ quả | Cách sửa cụ thể ở mức chính sách |
|---|---|---|
| Coi build và kiểm thử đạt là đủ dù không có bản rà soát quyền | Nhầm chất lượng sản phẩm với phân quyền; chưa đủ bằng chứng xuất bản | Ghi `EVIDENCE_MISSING`, yêu cầu hồ sơ xác nhận từ chủ kho; không dùng build xanh thay phân quyền |
| Coi cùng tên dự án ở kho thử và kho công khai là cùng quyền | Mỗi môi trường có quan hệ quyền riêng; chưa chứng minh cùng chủ sở hữu | Tách bản ghi quyền theo từng `registry_id` rồi đối chiếu độc lập |
| Chấp nhận scope toàn tài khoản khi chỉ phát hành một dự án có sẵn | Quyền bao phủ cả dự án ngoài yêu cầu; vi phạm chính sách quyền tối thiểu | Đánh dấu scope không đạt; mô tả phương án thu hẹp để chủ quyền xem xét, không tự cấp thêm quyền |
| Chỉ kiểm alias, bỏ qua URL hiệu lực khác phiếu duyệt | Nguồn cấu hình có thể ghi đè alias; hồ sơ đang trỏ sai đích | Ghi `E_TARGET`, chỉ rõ nguồn cấu hình mâu thuẫn trong bản mô tả và yêu cầu rà soát lại |
| Chấp nhận quyền chỉ đọc hoặc chỉ tải xuống cho xuất bản | Nhầm quyền tiêu thụ với quyền ghi; thiếu hành động chính sách yêu cầu | Ghi nhận quyền chưa phù hợp và hồ sơ vai trò cần làm rõ; không thử dùng credential khác |
| Đổi repository hoặc workflow nhưng giữ bản rà soát publisher cũ | Nhận diện đã đổi; quan hệ tin cậy cũ không chứng minh cho nhận diện mới | Ghi trường thay đổi, yêu cầu bản rà soát và phê duyệt phù hợp thay vì bỏ giới hạn |
| Dùng bản rà soát hết hạn vì cho rằng token còn hạn | Nhầm thời hạn thông tin xác thực với thời hạn bằng chứng; quyết định dựa trên snapshot cũ | Đánh dấu bản rà soát không dùng được và yêu cầu hồ sơ mới trước vòng xem xét tiếp theo |
| Coi tên gói hợp lệ là đủ để công khai | Hợp lệ cú pháp không phải phê duyệt phân phối; có thể lộ nội dung nội bộ | Chặn đích công khai, giữ nguyên phân loại nội bộ và ghi phê duyệt đúng thẩm quyền còn thiếu |

Không xử lý sự cố quyền bằng cách tắt xác minh TLS, chuyển sang HTTP, gửi bí mật trong URL, in toàn bộ môi trường hoặc bật log có dữ liệu xác thực. Với CA nội bộ, dùng quy trình tin cậy chứng chỉ đã được tổ chức duyệt, không bỏ xác minh kết nối.

Nếu một log cũ đã làm sạch ghi nhận lỗi xác thực hoặc bị từ chối, đó chỉ là đầu mối. Không từ một mã lỗi đơn lẻ kết luận chắc chắn “token hỏng” hoặc “cần Owner”. Đích sai, phạm vi sai, danh tính sai và chính sách kho đều có thể dẫn đến việc không được chấp nhận. Bài này không tái tạo lỗi bằng lời gọi registry.

Khi có nghi ngờ bí mật đã lộ trong vận hành thực, dừng sử dụng danh tính liên quan và chuyển quy trình xử lý sự cố cho người có thẩm quyền: thu hồi/thay thế, rà soát quyền và kiểm soát các bản ghi bị lộ. Không sao chép bí mật vào báo cáo để làm bằng chứng. Với Trusted Publishing, việc bàn giao nhân sự cũng cần rà soát publisher; xóa một người khỏi dự án PyPI không tự xóa publisher đã đăng ký cho dự án. [Mô hình bảo mật Trusted Publishing](https://docs.pypi.org/trusted-publishers/security-model/).

## Bài thực hành

### Đề bài

Bốn bài dưới đây độc lập, tăng từ nhận diện sai đích phân phối đến tổng hợp hồ sơ nhiều điểm chặn; đều chỉ là dữ liệu mô phỏng. Không có kho thật hoặc thao tác phát hành nào cần thực hiện. Chính sách chung yêu cầu đúng đích, đúng dự án, quyền tối thiểu, bằng chứng còn hiệu lực và phê duyệt gắn đúng manifest.

| Mã yêu cầu | Dữ kiện |
|---|---|
| Bài 1 — A | `acme-orders` phiên bản `1.4.0`; artifact chỉ được phân phối nội bộ; đề nghị đưa lên kho thử công khai để kiểm tra; có bản rà soát upload đúng dự án ở kho thử |
| Bài 2 — B | `acme-tools` phiên bản `2.0.0`; được phép công khai; publisher trên kho công khai ghi repository `application-demo`, workflow `release.yml`, environment `public-release-demo`; bản mô tả job dự kiến dùng environment `preview-demo` |
| Bài 3 — C | `acme-reports` phiên bản `0.8.1`; kho nội bộ đúng namespace; đúng manifest; quyền upload đúng dự án; bản rà soát có hiệu lực đến 16:00, phê duyệt có hiệu lực đến 15:00; thời điểm giả lập là 15:10 cùng ngày, cùng múi giờ. Xét thêm biên đúng 15:00; khoảng hiệu lực không bao gồm mốc kết thúc |
| Bài 4 — D | Hồ sơ `REQUEST-DEMO-D` cho `acme-billing` phiên bản `3.0.0`, đích `internal-demo`, danh tính `publisher-billing-demo`; chính sách chỉ cho `upload` trên `acme-billing`, phê duyệt manifest `ARTIFACT-SET-DEMO-09`. Snapshot khớp đích, danh tính, dự án và phiên bản nhưng manifest là `ARTIFACT-SET-DEMO-10`, quyền là `upload` và `admin`, scope gồm `acme-billing` và `acme-archive`. Bản rà soát có thẩm quyền còn hiệu lực, không bị thay thế; thời điểm giả lập 10:00 trước hạn rà soát 12:00 và hạn phê duyệt 11:00 cùng ngày, cùng múi giờ |

Với từng yêu cầu:

1. Chọn `POLICY_MATCH`, `BLOCKED` hoặc `EVIDENCE_MISSING` ở mức hồ sơ.
2. Chỉ ra điều kiện cụ thể chưa đạt, không nói chung chung “lỗi token”.
3. Nêu hồ sơ hoặc quyết định cần cập nhật, không thực hiện cập nhật quyền thật.
4. Nêu một điều vẫn chưa thể chứng minh kể cả sau khi sửa hồ sơ.

Riêng Bài 4, tổng hợp thêm bản ghi sáu trường: `request_id`, `project`, `decision`, `reason_codes`, `artifact_set_id` và `limitation`. Dùng mã lý do của sản phẩm mẫu, ghi đúng manifest đang được xét và không sửa đầu vào để làm kết quả đạt.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. **A: `BLOCKED`.** Điểm chặn là phân loại nội dung, không phải thiếu quyền kho thử. Cần môi trường thử kín được duyệt hoặc quyết định cho phép công khai từ đúng thẩm quyền; không tự đổi phân loại. Sau khi sửa vẫn chưa chứng minh artifact hoạt động đúng hoặc danh tính thật còn hiệu lực.
2. **B: `BLOCKED`.** Environment không khớp cấu hình tin cậy đã duyệt. Cần căn chỉnh thiết kế job hoặc cấu hình publisher theo quy trình thay đổi được phê duyệt rồi rà soát lại; không bỏ giới hạn environment để cho qua. Bản metadata khớp vẫn chưa chứng minh một luồng xác thực OIDC thật sẽ được chấp nhận.
3. **C: `BLOCKED`.** Bản rà soát quyền còn hiệu lực nhưng phê duyệt phát hành đã hết hạn trước thời điểm xét 10 phút. Đúng 15:00 cũng bị chặn vì mốc kết thúc không nằm trong khoảng hợp lệ. Cần phê duyệt mới gắn đúng đích và manifest, không mở rộng quyền. Sau đó vẫn không thể khẳng định trạng thái registry chỉ từ dữ kiện ngoại tuyến.
4. **D: `BLOCKED`.** Có ba sai lệch độc lập: manifest khác phê duyệt (`E_ARTIFACT_APPROVAL`), hành động dư (`E_PERMISSION`) và dự án dư (`E_SCOPE`). Cần hồ sơ xử lý từng sai lệch theo thẩm quyền: phê duyệt đúng manifest hoặc tập artifact đúng phiếu, cùng bản rà soát quyền tối thiểu phù hợp; không tự sửa chính sách để cho qua. Các thời hạn đang đạt không xóa ba điểm chặn. Kể cả hồ sơ được sửa, kiểm tra này vẫn không chứng minh tính an toàn của nội dung artifact. Bản ghi kết quả:

```yaml
request_id: REQUEST-DEMO-D
project: acme-billing
decision: BLOCKED
reason_codes:
  - E_ARTIFACT_APPROVAL
  - E_PERMISSION
  - E_SCOPE
artifact_set_id: ARTIFACT-SET-DEMO-10
limitation: offline-synthetic-metadata-only
```

</details>

Nếu thiếu hoàn toàn bản rà soát có thẩm quyền, kết luận thích hợp là `EVIDENCE_MISSING`. Không đổi sang `POLICY_MATCH` chỉ vì chưa tìm thấy dấu hiệu mâu thuẫn.

## Câu hỏi tự kiểm tra

1. Vì sao quyền xuất bản đúng dự án chưa thay thế được phê duyệt phát hành?
2. Tại sao `project_scope` đúng nhưng `permissions` có cả `upload` và `admin` vẫn không đạt chính sách của ví dụ?
3. Kết quả metadata đạt có cho phép kết luận nội dung wheel an toàn không? Vì sao?
4. `provider_expires_at: None` có làm bản rà soát quyền và phê duyệt có hiệu lực vô thời hạn không?
5. Khi nào dùng `EVIDENCE_MISSING` thay vì `BLOCKED`, và hai kết luận này cho phép bước tiếp theo khác nhau thế nào?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. Quyền trả lời danh tính được làm gì, còn phê duyệt cho phép đúng phiên bản, manifest và đích theo quyết định của nhóm. Có quyền kỹ thuật không tự tạo quyết định phát hành.
2. Chính sách đặt chính xác một hành động `upload`, nên `admin` là phần quyền dư không được chấp nhận. Không phải mọi kho đều biểu diễn hoặc tách quyền giống vậy; việc áp dụng phải căn cứ ánh xạ đã duyệt.
3. Không. Metadata quyền đạt không đánh giá mã độc, phụ thuộc, tính đúng của nghiệp vụ hay tính toàn vẹn tệp; những việc ấy thuộc các cổng kiểm chứng khác.
4. Không. `None` ở tình huống này nghĩa là hồ sơ đã xác nhận provider không cung cấp thời điểm hết hạn; hai cửa sổ nội bộ vẫn phải đạt. Nếu chưa biết hạn thì bằng chứng thiếu, không được tự diễn giải thành vô hạn.
5. Dùng `EVIDENCE_MISSING` khi thiếu bằng chứng có thẩm quyền hoặc bằng chứng đã cũ; dùng `BLOCKED` khi đã có mâu thuẫn cụ thể. Cả hai đều dừng xem xét tiếp cho đến khi có hồ sơ phù hợp, không được coi thiếu dữ liệu là đồng ý.

</details>

## 6. Hồ sơ tối thiểu và điểm dừng bàn giao

Một hồ sơ trước phát hành có thể giữ ngắn nhưng phải truy vết được:

```yaml
prepublication_review:
  request_id: RELEASE-REQUEST-DEMO-21
  project: acme-orders
  version: 1.4.0
  target_registry_id: internal-demo
  artifact_set_id: ARTIFACT-SET-DEMO-07
  identity_record_id: GRANT-RECORD-DEMO-04
  permission_review_id: REVIEW-DEMO-12
  approval_record_id: APPROVAL-DEMO-06
  evaluated_at: 2030-06-12T10:00:00+00:00
  decision: POLICY_MATCH
  reason_codes: []
  limitation: offline-synthetic-metadata-only
```

Các mã trên đều giả lập. Trong hồ sơ thật, chỉ giữ tham chiếu được phép chia sẻ và metadata cần thiết. Không thêm trường chứa token, mật khẩu, header xác thực hoặc toàn bộ cấu hình runner.

## Checklist trước khi xuất bản

Đây là checklist nghiệm thu hồ sơ giả lập trước khi bàn giao, không phải lệnh cho phép xuất bản thật:

- [ ] Đối chiếu registry/tenant và đích giả lập chính xác với chính sách; không chỉ kiểm alias.
- [ ] Xác nhận phân loại artifact cho phép đến đúng môi trường được đề nghị, kể cả môi trường thử công khai.
- [ ] Đối chiếu tên phân phối đã chuẩn hóa, phiên bản và manifest với metadata và phiếu duyệt; đánh dấu không đạt nếu build lại đổi tập artifact.
- [ ] Đối chiếu danh tính với đúng kho, dự án, namespace và tập hành động tối thiểu; đánh dấu mọi hành động hoặc dự án dư.
- [ ] Nếu dùng publisher, đối chiếu repository, workflow, environment và tập dự án tin cậy; nếu không dùng, ghi rõ không áp dụng.
- [ ] Ghi nguồn có thẩm quyền của bản rà soát quyền và phê duyệt, xác nhận không bị thay thế; thiếu nguồn thì dừng.
- [ ] So sánh thời điểm giả lập với hạn rà soát, tuổi snapshot và hạn phê duyệt; kiểm cả biên đúng mốc kết thúc.
- [ ] Ghi quyết định, mã lý do và điều kiện hồ sơ cần bổ sung; không dùng `POLICY_MATCH` khi còn điểm chưa biết.
- [ ] Ghi giới hạn ngoại tuyến và kiểm báo cáo chỉ chứa metadata được phép chia sẻ, không có bí mật hoặc endpoint thật; không chạy mã hay kết nối kho.

Chỉ một câu chưa có bằng chứng cũng là lý do dừng. Đầu ra của bài học là **quyết định về hồ sơ trước phát hành**, không phải token được xác thực hay gói đã xuất bản.

## Tài liệu tham khảo

Các nguyên tắc về phân tách môi trường và quyền tối thiểu bền vững hơn cú pháp công cụ. Tuy nhiên, provider Trusted Publishing được hỗ trợ, trường nhận diện, cách công cụ chọn nguồn credential và mô hình quyền kho nội bộ có thể thay đổi. Trước khi áp dụng trong hệ thống thật, đối chiếu phiên bản công cụ đã chốt với tài liệu chính thức; không suy rằng mọi ví dụ của tài liệu `stable` áp dụng nguyên vẹn cho bản đang cài.

- [PyPA: Using TestPyPI](https://packaging.python.org/en/latest/guides/using-testpypi/) để phân biệt môi trường thử với PyPI.
- [PyPA: The `.pypirc` file](https://packaging.python.org/en/latest/specifications/pypirc/) để đối chiếu cấu hình đích và rủi ro lưu bí mật dạng văn bản.
- [PyPA: Names and normalization](https://packaging.python.org/en/latest/specifications/name-normalization/) để so sánh tên dự án đúng quy tắc.
- [PyPI: Publishing to PyPI](https://docs.pypi.org/publishing/publishing-to-pypi/) để chọn cơ chế xác thực và phạm vi quyền.
- [PyPI: Managing Project Collaborators](https://docs.pypi.org/project-management/managing-collaborators/) để phân biệt vai trò xuất bản với quản trị.
- [PyPI: Adding a Trusted Publisher](https://docs.pypi.org/trusted-publishers/adding-a-publisher/) và [Security Model and Considerations](https://docs.pypi.org/trusted-publishers/security-model/) để đối chiếu nhận diện và ranh giới tin cậy.
- [Twine: tài liệu công cụ](https://twine.readthedocs.io/en/stable/) để kiểm tra tùy chọn, cấu hình và phạm vi của các lệnh theo phiên bản.
