# Tài liệu kiểm thử, đóng gói, triển khai và phục hồi

> **Trọng tâm bài học:** nối kế hoạch kiểm thử, danh tính gói, hợp đồng môi trường và phương án phục hồi thành một hồ sơ bàn giao truy xuất được. **Nguyên tắc cốt lõi:** chỉ mở cổng phát hành khi bằng chứng thuộc đúng artifact và quyền quyết định đã rõ; dữ liệu minh họa hoặc thông tin còn thiếu phải giữ quyết định dừng, không được suy thành kết quả đạt.

## Mục tiêu học tập

- Phân biệt kế hoạch, quan sát, quyết định và bằng chứng tổng hợp trong hồ sơ bàn giao.
- Thiết kế chuỗi truy xuất từ ca kiểm thử đến artifact, môi trường, schema và quyết định phát hành.
- Rà soát manifest để chỉ ra thông tin còn thiếu về nguồn tạo, phụ thuộc và tính toàn vẹn của gói.
- Xác định cổng dừng khi quay lui ứng dụng chưa được chứng minh tương thích dữ liệu hoặc khi bản sao chưa hợp lệ.
- Tính khoảng mất dữ liệu tiềm tàng và thời gian phục hồi từ các mốc giả định, rồi đối chiếu riêng với RPO và RTO.

## Mục đích của bộ tài liệu bàn giao

Một nhóm nhận ứng dụng Python cần trả lời được bốn câu hỏi trước khi chịu trách nhiệm vận hành:

1. Bản nào đã được kiểm tra, bằng cách nào và còn rủi ro gì?
2. Gói được chuyển giao chứa những gì, chạy trên môi trường nào và có tái tạo được môi trường đó không?
3. Ai được phép đưa bản mới vào sử dụng, điều kiện tiếp tục hoặc dừng là gì?
4. Khi bản mới lỗi hoặc dữ liệu hỏng, quay lại bằng cách nào và có thể mất bao nhiêu dữ liệu?

Bài học thuộc phạm vi xây dựng và phát hành ứng dụng Python từ công cụ dòng lệnh đến dịch vụ web. Trọng tâm là **ghi lại hợp đồng vận hành và bằng chứng**, nối mã nguồn, môi trường, phụ thuộc, cơ sở dữ liệu, API, tác vụ nền và máy chủ ASGI vào cùng một phiên bản bàn giao. Đây không phải bài hướng dẫn chạy một hệ thống đang hoạt động.

> **Ranh giới thực hành:** toàn bộ ứng dụng, phiên bản, vai trò, mã hồ sơ, số liệu và diễn biến sự cố dưới đây là giả định phục vụ học tập. Các mẫu là tài liệu tĩnh, không phải cấu hình đã được kiểm chứng hoặc chỉ thị thực thi. Không có cài đặt, build, kiểm thử, chạy CI, phát hành, triển khai hay phục hồi nào được thực hiện để tạo bài học này. Không có địa chỉ dịch vụ, tài khoản, khóa hoặc đích vận hành thật. Không dùng số liệu giả lập làm bằng chứng nghiệm thu.

Sau khi đọc, người học có thể soạn bộ bàn giao có truy xuất phiên bản, phân biệt kết quả thật với minh họa và đặt cổng dừng rõ ràng cho từng giai đoạn.

## 1. Một tình huống xuyên suốt và các giả định

Ứng dụng hư cấu **Sổ Tay Nhóm** do nhóm học tập sở hữu dùng để lưu ghi chú và tạo bản xuất văn bản. Ứng dụng có:

- CLI `sotay` dùng cùng lớp nghiệp vụ với API; mã thoát và đầu ra là một phần giao diện cần bàn giao.
- Đối tượng ASGI giả định `sotay.api:app`, dự kiến được phục vụ bằng Uvicorn sau một lớp tiếp nhận yêu cầu do đội vận hành quản lý.
- Một cơ sở dữ liệu SQLite trên ổ đĩa cục bộ của một máy giả định; không giả định hệ thống tệp mạng hoặc nhiều máy cùng ghi.
- Một tiến trình nền riêng đọc bảng công việc xuất dữ liệu. Tác vụ có khóa chống xử lý trùng và đầu ra phát sinh có thể tạo lại từ ghi chú.
- Không gửi thư, không thanh toán và không gọi dịch vụ ngoài trong tình huống này.

Các lựa chọn sau là **đặc tả học tập**, không phải khả năng đã đo được:

| Thuộc tính | Giá trị giả định | Hệ quả cần ghi vào bàn giao |
|---|---|---|
| Bản đang dùng trong kịch bản | `1.3.2`, lược đồ `6` | Phải giữ đủ gói cũ và cấu hình tương ứng |
| Bản ứng viên | `1.4.0`, dự kiến lược đồ `7` | Chưa được phép phát hành khi thiếu bằng chứng |
| Thay đổi dữ liệu | Thêm trường ghi chú tùy chọn, không xóa dữ liệu cũ | Cần chứng minh bản cũ vẫn dùng được lược đồ mới |
| Nền tảng hỗ trợ dự kiến | CPython 3.12, Linux x86-64 | Phải ghi bản vá Python và phiên bản SQLite cụ thể khi có kết quả thật |
| Mô hình vận hành | Một máy, một worker web, một worker xuất | Không có cam kết không gián đoạn hoặc tự động chuyển vùng |
| Mục tiêu phục hồi | RPO 15 phút, RTO 60 phút | Phải diễn tập và đo trước khi cam kết |
| Dữ liệu kiểm thử | Ghi chú và tài khoản tổng hợp | Không lấy dữ liệu người dùng để minh họa |

RPO là giới hạn mất dữ liệu chấp nhận được theo thời gian; RTO là thời gian mục tiêu để khôi phục dịch vụ. Mục tiêu không tự trở thành kết quả chỉ vì được viết trong tài liệu. Mọi thay đổi về số worker, hệ điều hành, Python hoặc cách lưu dữ liệu cần rà soát lại giả định.

## 2. Tổ chức hồ sơ theo một định danh phát hành

Không để báo cáo kiểm thử ghi một phiên bản, gói phân phối thuộc phiên bản khác và hướng dẫn phục hồi chỉ ghi “bản gần nhất”. Định danh xuyên suốt trong ví dụ là `REL-SYN-0140`; tiền tố `SYN` đánh dấu hồ sơ tổng hợp.

Cây sau chỉ mô tả **cấu trúc dự kiến**, không khẳng định các tệp đã tồn tại:

```text
handover/REL-SYN-0140/
  index.md                    # Phạm vi, người phụ trách, trạng thái bàn giao
  test-plan.md                # Rủi ro, ma trận ca, dữ liệu, điều kiện đạt
  test-report.md              # Quan sát thực tế, sai lệch, lỗi còn mở
  artifact-manifest.json      # Danh tính gói, phụ thuộc, checksum, nguồn tạo
  environment-contract.md     # Python, OS, cấu hình, quyền truy cập
  release-plan.md             # Điều kiện mở cổng và thứ tự thay đổi
  rollback-plan.md            # Quay lui mã/cấu hình, giới hạn dữ liệu
  recovery-plan.md            # Phục hồi từ bản sao lưu và đối soát
  acceptance-record.md        # Quyết định nhận bàn giao và phần loại trừ
  evidence/                   # Chỉ chứa bằng chứng đã phân loại và khử bí mật
```

Mỗi tài liệu nên có định danh hồ sơ, phiên bản tài liệu, người chịu trách nhiệm theo vai trò, ngày lập hoặc cập nhật, phiên bản ứng dụng, phạm vi môi trường và trạng thái. Hồ sơ thực phải ghi mốc thời gian kèm múi giờ. Không tự điền thời điểm chạy cho một công việc chưa chạy.

Phân biệt ba loại thông tin:

- **Kế hoạch:** việc dự kiến làm và kết quả mong đợi, chưa phải bằng chứng.
- **Quan sát:** điều đã xảy ra, kèm nguồn, phiên bản, người hoặc hệ thống ghi nhận.
- **Quyết định:** tiếp tục, dừng, chấp nhận ngoại lệ hoặc yêu cầu sửa; có người được quyền phê duyệt.

Một báo cáo dùng dữ liệu tổng hợp phải gắn nhãn ngay trong báo cáo và từng khối kết quả dễ bị trích ra ngoài. Việc đặt nhãn ở cuối một tập tài liệu là không đủ.

## 3. Tài liệu kiểm thử: từ rủi ro đến quyết định

### 3.1. Kế hoạch cần nhiều hơn danh sách công cụ

Một kế hoạch kiểm thử dùng được phải mô tả đối tượng, phần không kiểm tra, điều kiện đầu vào, dữ liệu và cách xác định đúng sai. Với ứng dụng Python, phân biệt kiểm thử mã nguồn với kiểm thử **gói đã đóng**, vì chạy trong thư mục nguồn có thể che việc thiếu template, dữ liệu gói hoặc entry point.

Ma trận minh họa dưới đây là **thiết kế dự kiến**, số ca không phải thống kê từ lần chạy:

| Nhóm | Số ca dự kiến | Rủi ro chính | Đầu vào và kỳ vọng đại diện |
|---|---:|---|---|
| Đơn vị | 24 | Quy tắc tiêu đề, phân quyền nghiệp vụ, chuẩn hóa Unicode | Tiêu đề toàn khoảng trắng bị từ chối; nội dung tiếng Việt giữ nguyên |
| Tích hợp SQLite | 12 | Giao dịch, quan hệ dữ liệu, nâng lược đồ | Giao dịch lỗi không để lại một nửa ghi chú; dữ liệu cũ còn nguyên sau chuyển đổi |
| Hợp đồng CLI và API | 8 | Hai cửa vào trả kết quả khác nhau | Cùng dữ kiện cho cùng quy tắc; đầu vào sai có mã lỗi ổn định, không lộ đường dẫn nội bộ |
| Gói phân phối | 6 | Thiếu tài nguyên, sai entry point, thiếu phụ thuộc | Gói đã cài trong môi trường sạch có CLI và mẫu xuất cần thiết |
| Phục hồi | 3 | Bản sao không dùng được hoặc tác vụ bị chạy trùng | Đọc được bản phục hồi, số bản ghi đối chiếu khớp, không xuất trùng công việc |
| **Tổng** | **53** | | |

Mỗi ca cần mã ổn định, yêu cầu được bao phủ, dữ liệu đầu vào, tiền điều kiện, thao tác dự kiến, kết quả mong đợi và bằng chứng cần lưu. Đối với API, ghi cả schema và trạng thái phản hồi; đối với CLI, ghi stdout, stderr, mã thoát và quy tắc mã hóa. Không coi một chuỗi thông báo tình cờ xuất hiện là toàn bộ hợp đồng.

Ví dụ **thẻ ca kiểm thử dự kiến**, chưa thực thi:

```text
Nhãn: SYNTHETIC / TEST DESIGN ONLY
Mã ca: TC-PKG-02
Rủi ro: gói wheel thiếu mẫu xuất văn bản tiếng Việt.
Đối tượng: wheel của ứng viên 1.4.0, đúng checksum trong manifest thật.
Tiền điều kiện: môi trường kiểm tra cô lập, không dùng checkout nguồn;
               phụ thuộc đã được duyệt; cơ sở dữ liệu tổng hợp mới.
Dữ liệu: ghi chú N-SYN-01, tiêu đề "Lịch đọc sách", nội dung có dấu.
Thao tác dự kiến: tạo bản xuất bằng CLI từ gói đã cài.
Kỳ vọng: có bản xuất đúng nội dung, đúng mã hóa; CLI kết thúc thành công.
Không chấp nhận: đọc ngầm template từ checkout nguồn hoặc từ thư mục người viết.
Bằng chứng thật cần có: tên gói, checksum, môi trường, kết quả, log đã khử bí mật.
Trạng thái hiện tại: CHƯA THỰC THI.
```

### 3.2. Báo cáo phải giữ được thất bại và phần chưa kiểm tra

Một báo cáo cần ghi phiên bản mã nguồn, danh tính artifact nếu kiểm tra artifact, tập ca được chọn, cấu hình công cụ, môi trường, thời điểm, kết quả từng nhóm và lỗi còn mở. Nếu ca bị bỏ qua, phải nêu lý do và tác động, không chỉ đưa tỷ lệ đạt chung. Báo cáo từ môi trường cũ không chứng minh cho artifact mới.

Pytest có khả năng xuất kết quả JUnit XML để hệ thống khác đọc. Trong hồ sơ thật, lưu cả cách tạo báo cáo và đầu ra gốc, rồi liên kết tới bản tóm tắt đã khử thông tin nhạy cảm. [Tài liệu đầu ra của pytest](https://docs.pytest.org/en/stable/how-to/output.html#creating-junitxml-format-files).

Mã thoát `0` thể hiện kiểm thử đã thu thập và đạt; `1` có ca thất bại; `5` nghĩa là không thu thập được ca nào. Vì vậy “không có dòng báo lỗi” không đủ để ghi PASS. Các mã còn lại và ảnh hưởng của phiên bản công cụ cần đối chiếu với tài liệu của phiên bản được sử dụng. [Mã thoát của pytest](https://docs.pytest.org/en/stable/reference/exit-codes.html).

Khối sau là **bằng chứng tổng hợp cố ý có lỗi**, không phải đầu ra thật:

```text
SYNTHETIC EVIDENCE / NOT AN EXECUTION RECORD
Hồ sơ: REL-SYN-0140
Đối tượng giả định: ứng viên 1.4.0, chưa có checksum thật
Thu thập: 53 ca; đạt: 52; thất bại: 1; bỏ qua: 0
Đối chiếu tổng: 52 + 1 + 0 = 53
Ca thất bại giả lập: TC-PKG-02
Quan sát giả lập: không tìm thấy mẫu xuất trong gói wheel.
Lỗi giả định: DEF-SYN-07, chặn phát hành.
Quyết định minh họa: HOLD; sửa nội dung gói rồi kiểm tra artifact mới.
Giá trị nghiệm thu thực: KHÔNG CÓ.
```

Không sửa một dòng kết quả thành đạt sau khi sửa mã. Artifact mới cần danh tính mới, checksum thật và lần kiểm tra tương ứng. Nếu chưa có dữ liệu đó, báo cáo ghi “chưa kiểm tra lại”. Tỷ lệ bao phủ mã có thể hỗ trợ phát hiện vùng thiếu kiểm tra nhưng không thay thế ca nghiệp vụ, kiểm tra gói, tương thích dữ liệu hoặc phục hồi.

## 4. Tài liệu đóng gói và tái tạo môi trường

### 4.1. Phân biệt nguồn, bản phân phối và môi trường chạy

Kho nguồn là nơi phát triển. Sdist là bản phân phối dạng nguồn; wheel là dạng phân phối đã đóng gói để cài đặt. Cần chỉ rõ loại artifact được chuyển giao, không gọi chung tất cả là “file build”. Quy trình đóng gói hiện đại khai báo backend trong `pyproject.toml`; frontend gọi backend đó để tạo artifact. [Hướng dẫn đóng gói của PyPA](https://packaging.python.org/en/latest/tutorials/packaging-projects/).

Một wheel của ứng dụng không mặc nhiên chứa trình thông dịch Python, toàn bộ phụ thuộc, bí mật cấu hình hoặc dữ liệu người dùng. Nếu bàn giao thêm một image hay bộ wheel phụ thuộc, phải có manifest riêng và liên kết tới cùng hồ sơ phát hành.

Mẫu dưới đây là **trích đoạn metadata**, không phải dự án hoàn chỉnh hoặc cấu hình có thể đưa thẳng vào vận hành:

```toml
# SYNTHETIC DOCUMENT EXCERPT; không dùng để build trong bài học.
[project]
name = "sotay-nhom-training"
version = "1.4.0"
requires-python = ">=3.12,<3.13"
description = "Ung dung ghi chu hu cau cho bai hoc ban giao"

[project.scripts]
sotay = "sotay.cli:main"
```

`[project.scripts]` ánh xạ tên lệnh tới callable Python. Vì vậy bàn giao CLI phải kiểm tra đúng entry point của gói, không chỉ thử gọi trực tiếp một tệp trong nguồn. Trích đoạn trên cố ý không có backend, cấu hình đưa tài nguyên vào gói hoặc danh sách phụ thuộc; những phần này phải được hoàn thiện và kiểm chứng trong dự án thật. [Hướng dẫn viết pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/#creating-executable-scripts).

### 4.2. Những thông tin không được bỏ khỏi manifest

| Hạng mục | Cần ghi trong hồ sơ thật | Sai sót thường gặp |
|---|---|---|
| Nguồn tạo | Mã sửa đổi bất biến, nhãn phiên bản, nguồn tin cậy | Chỉ ghi tên nhánh đang thay đổi |
| Danh tính artifact | Tên, kích thước, thuật toán và giá trị checksum | Chỉ dựa vào tên tệp |
| Chuỗi công cụ | Python, frontend, backend, OS, kiến trúc, cấu hình | Dùng chữ “mới nhất” |
| Phụ thuộc chạy | Cả trực tiếp và bắc cầu, phiên bản đã phân giải, điều kiện nền tảng | Chỉ liệt kê framework chính |
| Phụ thuộc kiểm tra và build | Nhóm riêng, công cụ và phiên bản riêng | Lẫn thư viện kiểm thử vào môi trường vận hành |
| Tài nguyên gói | Template, tệp tĩnh, cấu hình mẫu không chứa bí mật | Chỉ kiểm kê tệp `.py` |
| Quyền và giấy phép | Điều kiện phân phối mã và phụ thuộc, thông báo cần kèm | Tự giả định ứng dụng nội bộ không cần xem xét |
| Bằng chứng | Báo cáo tương ứng chính artifact, giới hạn kiểm tra | Lấy log từ gói khác |

Ghim phiên bản giúp giảm thay đổi ngoài ý muốn; hash kiểm tra nội dung nhận được. Bộ wheelhouse có thể giúp khi kho gói không sẵn sàng nhưng có thể phụ thuộc OS và kiến trúc, nên không được xem là dùng được trên mọi máy. Các lớp kiểm soát này cần ghi rõ thay vì hứa chung “cài đâu cũng chạy”. [Repeatable Installs của pip](https://pip.pypa.io/en/stable/topics/repeatable-installs/).

Checksum chỉ có giá trị đối chiếu khi manifest được lấy từ nguồn tin cậy. Nếu cả gói lẫn manifest đều bị thay, phép so khớp đơn thuần không xác thực được người tạo. Hồ sơ thật cần nêu cách bảo vệ và phê duyệt manifest; không chèn chữ ký hay digest giả trông như đã tính.

Ví dụ **manifest chưa đủ điều kiện phát hành**:

```json
{
  "evidence_kind": "SYNTHETIC_TEMPLATE_NOT_BUILT",
  "release_id": "REL-SYN-0140",
  "application_version": "1.4.0",
  "source_revision": null,
  "candidate_artifact_name": "sotay_nhom_training-1.4.0-py3-none-any.whl",
  "artifact_exists": false,
  "sha256": null,
  "python_patch_version": null,
  "dependency_resolution_record": null,
  "schema_target": 7,
  "test_evidence_status": "SYNTHETIC_ONLY",
  "approval_status": "HOLD"
}
```

Tên wheel ở đây chỉ minh họa quy ước tên của một gói Python thuần dự kiến. Nó không chứng minh ứng dụng và các phụ thuộc thực sự độc lập nền tảng. Những trường `null` là thiếu thông tin và **chặn phát hành**, không phải lời mời bỏ qua kiểm tra.

## 5. Hợp đồng môi trường và cấu hình vận hành

Đừng chỉ viết “dùng Python 3.12 và chạy server”. Người nhận cần biết interpreter nào, gói nào, biến nào bắt buộc và ai có quyền cung cấp chúng. Không bàn giao nguyên thư mục môi trường ảo như bằng chứng rằng môi trường sẽ chạy trên máy khác.

Với tình huống Sổ Tay Nhóm, hợp đồng dự kiến gồm:

| Nhóm | Nội dung cần làm rõ |
|---|---|
| Runtime | Bản vá CPython, phiên bản SQLite thực tế đi kèm, locale, múi giờ, quyền đọc mã và ghi dữ liệu |
| Cấu hình ứng dụng | Chế độ chạy, đường dẫn dữ liệu tuyệt đối theo môi trường, giới hạn kích thước ghi chú, nơi đặt tệp xuất |
| Bí mật | Chỉ ghi tên tham chiếu và vai trò được truy cập; không ghi giá trị khóa, token, mật khẩu trong tài liệu |
| Máy chủ | ASGI import string, số worker, thời gian chờ dừng, người quản lý vòng đời tiến trình |
| Lớp tiếp nhận yêu cầu | Trách nhiệm TLS, giới hạn yêu cầu, quy tắc chuyển tiếp header và ranh giới tin cậy |
| Tác vụ nền | Đầu vào, trạng thái công việc, cách ngừng nhận việc, thời gian chờ và nguyên tắc xử lý lại |
| Lưu trữ | Dữ liệu bền vững khác thư mục artifact; quyền sở hữu, dung lượng dự phòng, chính sách giữ tệp xuất |
| Quan sát | Nơi xem log và số liệu, mã tương quan, cách che nội dung ghi chú và bí mật |

Uvicorn nhận đối tượng ASGI theo dạng `<module>:<attribute>`; tùy chọn `reload` và `workers` không dùng đồng thời. Tài liệu phải nêu cấu hình được chọn, không chép nguyên lệnh phát triển có tự nạp lại mã vào kế hoạch vận hành. [Thiết lập Uvicorn](https://uvicorn.dev/settings/).

Ứng dụng ASGI trong ví dụ không được thay bằng entry point WSGI chỉ vì đều là Python. Nếu dự án bàn giao dùng WSGI, cần thay hợp đồng giao diện và máy chủ bằng cặp phù hợp rồi kiểm tra lại. Bài học không chọn cấu hình WSGI thay thế và không khẳng định kết quả tương đương.

Một mẫu khai báo biến cấu hình có thể ghi `SOTAY_DATA_PATH = <DUONG_DAN_DU_LIEU_DUOC_DUYET>`, kèm quy tắc không có giá trị mặc định ở môi trường vận hành. Không điền đường dẫn hệ thống thật vào bài tập. Khi thiếu cấu hình bắt buộc, ứng dụng nên dừng rõ ràng thay vì âm thầm tạo cơ sở dữ liệu rỗng tại thư mục hiện hành.

## 6. Kế hoạch triển khai: thứ tự, cổng kiểm soát và quyền quyết định

### 6.1. Tách build một lần khỏi đưa artifact vào môi trường

Bản được kiểm tra và bản dự kiến đưa vào sử dụng phải là cùng artifact bất biến. Không dựng lại gói dưới cùng tên ngay trước khi chuyển giao rồi coi báo cáo trước đó vẫn còn hiệu lực. Việc ký duyệt và chuyển artifact giữa các giai đoạn phải dựa trên danh tính gói, không chỉ dựa trên số phiên bản hiển thị.

Bảng sau là **runbook trên giấy**. Các bước chưa được thực hiện; không phải lịch chạy tự động:

| Bước | Người chịu trách nhiệm theo vai trò | Điều kiện trước bước | Kết quả cần ghi nhận trong thực tế | Dừng nếu |
|---|---|---|---|---|
| 1. Chốt hồ sơ | Người phụ trách phát hành | Phạm vi thay đổi rõ, có thời gian bảo trì được duyệt | Artifact, manifest, báo cáo cùng định danh | Thiếu checksum thật, lỗi chặn hoặc chưa có phê duyệt |
| 2. Kiểm tra khả năng phục hồi | Người quản lý dữ liệu | Có quyền truy cập bản sao và gói cũ | Bằng chứng phục hồi trước đó còn phù hợp, phương án trước thay đổi | Bản sao không xác minh được hoặc không lấy được gói cũ |
| 3. Ngừng nhận thay đổi | Người vận hành | Có phương án thông báo đã được duyệt riêng | Chặn ghi mới, ngừng nhận việc nền, ghi mốc dữ liệu | Không xác định được tiến trình còn ghi |
| 4. Hoàn tất việc đang chạy | Người vận hành | Có giới hạn chờ và người quyết định khi quá hạn | Không còn tác vụ giữ kết nối ghi; danh sách việc dang dở | Quá giới hạn mà chưa có quyết định |
| 5. Tạo điểm quay lại | Người quản lý dữ liệu | Trạng thái nhất quán được xác nhận | Bản sao trước thay đổi, mốc schema, kiểm kê cấu hình và trạng thái việc | Sao lưu thất bại hoặc thiếu thành phần cần thiết |
| 6. Thay ứng viên và schema | Người vận hành, người quản lý dữ liệu | Bản cũ đã dừng, tương thích đã được chứng minh | Đúng artifact, cấu hình phù hợp, schema mục tiêu | Migration lỗi hoặc khác kế hoạch |
| 7. Kiểm tra trước mở lại | Người kiểm tra | Môi trường còn cô lập người dùng, worker nền chưa nhận việc | Phiên bản đúng; đọc/ghi mẫu được duyệt; CLI, API, dữ liệu và quyền đều đúng | Sai phiên bản, sai dữ liệu hoặc lỗi nghiệp vụ |
| 8. Mở sử dụng có kiểm soát | Người phụ trách phát hành | Các cổng trước đạt, người vận hành sẵn sàng | Mốc mở lại, quan sát lỗi và tiến độ việc nền | Chạm ngưỡng dừng đã thống nhất |
| 9. Kết thúc thay đổi | Người nhận vận hành | Qua khoảng quan sát được duyệt | Quyết định chấp nhận, lỗi còn mở, người sở hữu sau bàn giao | Chưa có người tiếp nhận hoặc còn dấu hiệu mất dữ liệu |

Bước 6 không được chạy migration ở mỗi worker khi khởi động. Hồ sơ phải quy định một người hoặc một tác vụ chuyên trách thực hiện đúng một lần và ghi kết quả. Khi migration lỗi, không tự thử lặp vô hạn trên dữ liệu đang dùng.

### 6.2. Định nghĩa “đạt” trước khi bắt đầu

Trong tình huống giả định, tiêu chí dự kiến là đúng phiên bản, không có lỗi mất hoặc sai dữ liệu, tất cả ca kiểm tra bắt buộc được duyệt đều đạt và không có công việc bị xử lý trùng. Một chỉ báo tiến trình còn sống chưa đủ: nó có thể sống nhưng trỏ nhầm cơ sở dữ liệu hoặc không tìm được template xuất.

Nếu dùng ngưỡng lỗi, độ trễ hoặc thời lượng quan sát, phải ghi đơn vị, cách tính, nguồn số liệu, đường cơ sở và ai quyết định. Không đặt một tỷ lệ phần trăm tùy ý rồi coi đó là chuẩn chung. Với ứng dụng ít yêu cầu, một lỗi dữ liệu đơn lẻ vẫn có thể là điều kiện dừng dù tỷ lệ lỗi toàn bộ nhỏ.

Không có hành động thông báo ra ngoài nào được thực hiện trong bài học. Tài liệu triển khai chỉ nên nêu vai trò phụ trách truyền thông và mẫu nội dung chờ phê duyệt nếu cần.

## 7. Tương thích dữ liệu quyết định cách quay lui

**Rollback ứng dụng** là quay về mã, artifact và cấu hình cũ. **Restore dữ liệu** là đưa dữ liệu về một điểm sao lưu. Hai việc có thể đi cùng nhau nhưng hậu quả khác nhau: restore có thể làm mất những thay đổi được ghi nhận sau điểm sao lưu.

Ma trận sau chỉ là **giả định cần kiểm chứng**, không phải giấy phép chạy bản cũ trên schema mới:

| Cặp ứng dụng/schema | Trạng thái giả định | Bằng chứng thật cần có trước khi dùng |
|---|---|---|
| `1.3.2` / `6` | Mốc ban đầu của kịch bản | Hồ sơ bản cũ và khả năng khởi động tương ứng |
| `1.4.0` / `6` | Không được chấp nhận trong thiết kế này | Bản mới phải nhận biết schema chưa nâng và từ chối an toàn |
| `1.4.0` / `7` | Đích dự kiến | Kiểm tra migration, CLI/API, worker và gói đã đóng |
| `1.3.2` / `7` | Chỉ là giả thuyết tương thích | Ca chứng minh đọc/ghi an toàn, không làm mất trường mới |

Thêm một cột tùy chọn thường ít rủi ro hơn xóa cột, nhưng không tự chứng minh tương thích. Bản cũ có thể dùng phép ghi thay thế cả bản ghi hoặc truy vấn phụ thuộc thứ tự cột. Vì vậy phương án quay lui phải dựa trên hành vi đã kiểm tra.

Cây quyết định trên giấy:

```text
SYNTHETIC DECISION DESIGN / không có thao tác thật
Phát hiện lỗi ở ứng viên
  -> Có dấu hiệu sai hoặc mất dữ liệu?
       Có: ngừng ghi; giữ chứng cứ; người quản lý dữ liệu đánh giá phục hồi.
       Không: schema hiện tại đã được chứng minh dùng được với bản cũ?
           Có: xem xét quay lui artifact + cấu hình, rồi kiểm tra nghiệp vụ.
           Không hoặc chưa rõ: không khởi động tùy tiện bản cũ;
                              giữ trạng thái bảo trì và chọn sửa tiến hoặc phục hồi.
Mọi nhánh -> chỉ mở ghi sau quyết định và kiểm tra phù hợp.
```

### Sơ đồ cổng quay lui và phục hồi

Mermaid dưới đây diễn đạt lại cây quyết định trên giấy, không kích hoạt hành động vận hành. Nhánh “chưa rõ” luôn giữ cổng dừng; chỉ quyết định có thẩm quyền cùng xác nhận phù hợp mới cho phép mở ghi.

```mermaid
flowchart TD
    A["Phát hiện lỗi ở ứng viên"] --> B{"Có dấu hiệu sai hoặc mất dữ liệu?"}
    B -->|Có| C["Ngừng ghi và giữ chứng cứ"]
    C --> D["Vai trò quản lý dữ liệu đánh giá phục hồi"]
    B -->|Không| E{"Bản cũ đã được chứng minh phù hợp schema hiện tại?"}
    E -->|Có| F["Xem xét quay lui artifact và cấu hình"]
    E -->|Không hoặc chưa rõ| G["Không khởi động tùy tiện bản cũ; giữ bảo trì"]
    G --> H["Vai trò có quyền chọn sửa tiến hoặc phục hồi"]
    D --> I["Ghi quyết định và xác nhận dữ liệu, nghiệp vụ, việc nền"]
    F --> I
    H --> I
    I --> J{"Đủ điều kiện mở ghi được duyệt?"}
    J -->|Có| K["Cho phép mở lại theo phạm vi đã duyệt"]
    J -->|Không| L["Tiếp tục giữ cổng dừng và ghi phần còn thiếu"]
```

Không mặc định migration ngược là an toàn. Thao tác xóa trường hoặc đổi biểu diễn dữ liệu có thể không đảo được. Nếu phục hồi bản sao cũ là lựa chọn duy nhất, người có quyền quyết định phải biết rõ khoảng dữ liệu có thể mất và phương án đối soát những thay đổi mới.

## 8. Tài liệu sao lưu và phục hồi có thể kiểm chứng

### 8.1. Sao lưu cần bao phủ trạng thái nào?

Với ứng dụng hư cấu, bảng kiểm kê dự kiến là:

| Thành phần | Có cần phục hồi? | Nội dung phải mô tả |
|---|---|---|
| Ghi chú và quyền sở hữu trong SQLite | Có | Cách tạo bản sao nhất quán, schema, mốc dữ liệu, kiểm tra và lưu giữ |
| Bảng công việc xuất | Có | Trạng thái đang xử lý, khóa chống trùng, quy tắc chạy lại |
| Tệp xuất đã tạo | Có thể tạo lại theo thiết kế | Chi phí và thời gian tạo lại; cách tránh người dùng nhầm tệp cũ |
| Artifact ứng dụng và phụ thuộc | Có để khôi phục runtime | Nguồn tin cậy, checksum, khả năng lấy lại phiên bản |
| Cấu hình và tham chiếu bí mật | Có | Phiên bản cấu hình, người có quyền lấy bí mật, cách thay khóa nếu cần |
| Bộ nhớ đệm | Không trong giả định này | Chứng minh có thể bỏ và tái tạo, tránh coi nhầm dữ liệu gốc là cache |

Lịch sao lưu dự kiến phải hỗ trợ RPO, có giám sát thất bại, chính sách giữ bản và quyền truy cập. Chỉ đặt chu kỳ 15 phút không đảm bảo RPO 15 phút: nếu các lần sao lưu gần nhất đều thất bại, điểm phục hồi hợp lệ sẽ cũ hơn.

SQLite cung cấp Online Backup API để tạo bản sao nhất quán của cơ sở dữ liệu đang được truy cập. Python cung cấp phương thức `Connection.backup()`; nếu dùng cách này trong dự án thật, tài liệu cần ghi cách xử lý lỗi và xác nhận hoàn tất. [SQLite Online Backup API](https://www.sqlite.org/backup.html), [sqlite3.Connection.backup](https://docs.python.org/3/library/sqlite3.html#sqlite3.Connection.backup).

Không coi việc chép riêng tệp cơ sở dữ liệu đang có giao dịch là một bản sao an toàn. Journal hoặc WAL có thể chứa dữ liệu cần thiết để khôi phục; không xóa hoặc ghép tùy tiện các tệp phụ với cơ sở dữ liệu khác. Hồ sơ phải mô tả phương pháp sao lưu đã chọn và điều kiện nhất quán của phương pháp đó. [Cảnh báo sao lưu và phục hồi của SQLite](https://www.sqlite.org/howtocorrupt.html#backup_or_restore_while_a_transaction_is_active).

### 8.2. Trình tự phục hồi trên giấy

| Giai đoạn | Điều kiện và việc cần ghi trong runbook thật | Bằng chứng trước khi chuyển bước |
|---|---|---|
| Khoanh vùng | Ngừng ghi mới và nhận việc nền; ghi mốc phát hiện; xác định phạm vi ảnh hưởng | Ai cho dừng, trạng thái ghi, các tiến trình liên quan |
| Bảo toàn | Giữ bản dữ liệu lỗi và log cần thiết theo quyền hạn; không ghi đè nguồn duy nhất | Nơi lưu có kiểm soát và người được truy cập |
| Chọn điểm | Chọn bản sao hợp lệ trước lỗi, đối chiếu mốc dữ liệu và schema | Danh tính bản sao, checksum thật, phạm vi mất dữ liệu dự kiến |
| Dựng vùng cô lập | Chọn runtime, artifact và cấu hình tương thích; ngăn nhận yêu cầu và gửi tác vụ ngoài | Không có đường ghi tới môi trường đang dùng, worker chưa hoạt động |
| Phục hồi vào vùng mới | Làm theo phương pháp được duyệt, không chồng tệp mới lên kết nối SQLite còn mở | Kết quả công cụ, đường dẫn được kiểm soát, phiên bản schema |
| Xác nhận | Kiểm tra cấu trúc, quan hệ, dữ liệu nghiệp vụ, CLI/API và trạng thái việc nền | Kết quả đối chiếu, mọi chênh lệch và quyết định xử lý |
| Chuyển sử dụng | Chỉ một nguồn dữ liệu được quyền nhận ghi; người phê duyệt biết giới hạn mất dữ liệu | Quyết định mở lại, mốc cắt chuyển, người chịu trách nhiệm |
| Theo dõi | Đối soát việc xử lý lại, quan sát lỗi và ghi thời gian kết thúc phục hồi | RPO/RTO đo được và việc cần sửa sau sự cố |

Đừng chỉ ghi “database mở được”. Với SQLite, `integrity_check` kiểm tra tính toàn vẹn cấu trúc nhưng không phát hiện lỗi khóa ngoại; cần xem thêm `foreign_key_check` khi mô hình có quan hệ đó. Cả hai vẫn không chứng minh nội dung ghi chú đúng về nghiệp vụ. [Các phép kiểm tra PRAGMA của SQLite](https://www.sqlite.org/pragma.html#pragma_integrity_check).

Các truy vấn kiểm tra, lệnh quản trị và cách chuyển quyền ghi phải được người phụ trách cụ thể hóa cho môi trường được duyệt. Bài học không cung cấp hoặc chạy lệnh ghi đè cơ sở dữ liệu.

### 8.3. Đo RPO và RTO, không suy từ cảm giác

Tình huống tính toán sau hoàn toàn tổng hợp, mọi mốc cùng một múi giờ giả định:

- Điểm dữ liệu nhất quán trong bản sao hợp lệ: 09:50.
- Sự cố bắt đầu, theo giả định xác định được: 10:00.
- Dịch vụ được xác nhận khôi phục theo đủ tiêu chí: 10:43.

Khoảng mất dữ liệu tiềm tàng là `10:00 - 09:50 = 10 phút`. Thời gian phục hồi theo định nghĩa của tình huống là `10:43 - 10:00 = 43 phút`. Hai giá trị nằm trong mục tiêu giả định 15 phút và 60 phút. Đây chỉ là phép tính minh họa, không chứng minh hệ thống thật đạt mục tiêu.

Mốc 09:50 là **điểm dữ liệu** của bản sao, không nhất thiết là lúc tệp sao lưu hoàn tất. Nếu một bản sao hoàn tất lúc 09:50 nhưng chỉ bao phủ dữ liệu tới 09:30 thì không được dùng 09:50 để tính mất dữ liệu. Với sự cố phát hiện muộn hoặc dữ liệu sai âm thầm, phải xác định lại điểm sạch và phạm vi ảnh hưởng.

## 9. Nghiệm thu, ngoại lệ và người nhận trách nhiệm

Tách quyết định nhận tài liệu khỏi quyết định cho phép triển khai. Người nhận có thể xác nhận đã đọc hướng dẫn mà chưa chấp nhận rủi ro vận hành. Một chữ ký chung “đã bàn giao” không thay cho bằng chứng còn thiếu.

Mẫu ghi nhận **chưa có phê duyệt thật**:

```text
SYNTHETIC ACCEPTANCE TEMPLATE
Hồ sơ: REL-SYN-0140
Tài liệu nhận: kế hoạch kiểm thử, mô tả gói, kế hoạch triển khai và phục hồi.
Artifact: chưa được tạo hoặc xác minh trong bài học.
Bằng chứng kiểm thử: chỉ là dữ liệu tổng hợp.
Lỗi chặn minh họa: DEF-SYN-07, thiếu template xuất trong wheel.
Tương thích bản cũ với schema mới: chưa có bằng chứng thực.
RPO/RTO: mới là mục tiêu, chưa có kết quả diễn tập thực.
Quyết định: CHƯA ĐỦ ĐIỀU KIỆN PHÁT HÀNH.
Người phê duyệt thật: chưa có.
Việc cần trước lần xem xét tiếp: hoàn thiện artifact, kiểm tra lại,
chứng minh phục hồi và xác nhận quyền vận hành trong môi trường được duyệt.
```

Ngoại lệ cần có mô tả rủi ro, phạm vi ảnh hưởng, biện pháp giảm thiểu, người có quyền chấp nhận, thời hạn và cách đóng ngoại lệ. Không dùng ngoại lệ để bỏ qua lỗi mất dữ liệu chưa hiểu hoặc biến số liệu giả lập thành bằng chứng thật.

Trước khi hoàn tất bàn giao thực, người nhận nên tự tìm được:

- Bản đang dùng, bản ứng viên, manifest tin cậy và báo cáo tương ứng.
- Cách phân biệt tiến trình sống với dịch vụ sẵn sàng phục vụ nghiệp vụ.
- Người quyết định dừng, quay lui, phục hồi và mở ghi trở lại.
- Bản sao hợp lệ, phương pháp phục hồi, giới hạn mất dữ liệu và cách đối soát.
- Lỗi đang mở, quyền truy cập còn thiếu và thời hạn xử lý từng việc.

## 10. Sản phẩm mẫu: bộ kết luận bàn giao đầu-cuối

### Đầu vào và yêu cầu của người nhận

Người nhận vận hành Sổ Tay Nhóm cần một bản kết luận có thể đọc độc lập trước buổi rà soát tài liệu. Đầu vào duy nhất là dữ kiện tổng hợp trong bài: bản cũ `1.3.2`/schema `6`, ứng viên `1.4.0`/schema `7`, 53 ca giả lập với 1 ca thiếu template thất bại, manifest chưa có checksum và bằng chứng tương thích còn thiếu. Không có artifact thật để chuyển giao. Đầu ra hợp lệ là **hồ sơ tài liệu hoàn chỉnh cho quyết định HOLD**, không phải chứng nhận ứng dụng sẵn sàng chạy.

### Sản phẩm đầu ra hoàn chỉnh

Khối sau là toàn bộ phiếu bàn giao minh họa. Các mã báo cáo là nhãn bên trong mẫu, không phải liên kết tới tệp hoặc hệ thống có thật; không có việc tạo các tệp trong cây dự kiến ở mục 2.

```text
SYNTHETIC HANDOVER DOSSIER / DOCUMENT REVIEW ONLY
Tên phiếu: Kết luận rà soát kiểm thử, đóng gói, phát hành và phục hồi
Phiên bản tài liệu: 1.0
Hồ sơ: REL-SYN-0140
Môi trường: một máy Linux x86-64 giả định; CPython 3.12 dự kiến
Ngày lập và thời điểm chạy thật: không có; tình huống học tập phi thời gian
Vai trò lập: người phụ trách phát hành trong kịch bản
Vai trò nhận: người nhận vận hành trong kịch bản
Quyền của phiếu: ghi nhận giới hạn tài liệu; không cấp quyền triển khai

1. Danh tính thay đổi
   Bản cũ: 1.3.2 / schema 6
   Ứng viên: 1.4.0 / schema 7; thêm trường ghi chú tùy chọn
   Phạm vi: CLI sotay, API ASGI, SQLite và worker xuất
   Loại trừ: mọi thao tác thật và mọi thông tin bí mật

2. Hồ sơ kiểm thử TEST-SYN-0140
   Nguồn: khối bằng chứng tổng hợp ở mục 3.2, không phải log chạy
   Tổng hợp: 53 ca = 52 đạt + 1 thất bại + 0 bỏ qua
   Lỗi chặn: TC-PKG-02 / DEF-SYN-07, wheel thiếu template xuất
   Kết luận: không có bằng chứng nghiệm thu thật; giữ nguyên thất bại

3. Hồ sơ gói PKG-SYN-0140
   Tên dự kiến: sotay_nhom_training-1.4.0-py3-none-any.whl
   Artifact tồn tại: không; source revision và sha256: chưa có
   Bản vá Python, SQLite thực tế và phụ thuộc đã phân giải: chưa có
   Bí mật: không ghi giá trị; khi có môi trường thật chỉ ghi tham chiếu
   Kết luận: manifest chỉ là mẫu, chưa có gói đủ điều kiện chuyển giao

4. Quyết định phát hành REL-SYN-0140
   Trạng thái: HOLD; không có phê duyệt thật
   Cổng chặn: thiếu artifact tin cậy, lỗi gói, thiếu báo cáo đúng artifact
   và chưa chứng minh bản 1.3.2 đọc/ghi an toàn trên schema 7
   Mọi bước vận hành ở mục 6 tiếp tục là kế hoạch chưa thực hiện

5. Hồ sơ phục hồi REC-SYN-0140
   Phạm vi cần bảo toàn: SQLite, trạng thái việc xuất, cấu hình và gói cũ
   Khi nghi dữ liệu sai: quyết định trên giấy là giữ trạng thái ngừng ghi,
   giữ chứng cứ và để vai trò quản lý dữ liệu đánh giá điểm sạch
   Không tự suy rằng quay lui mã sẽ đảo được thay đổi dữ liệu
   Mốc giả lập: điểm dữ liệu 09:50, sự cố 10:00, phục hồi đạt 10:43
   Phép tính: khoảng mất dữ liệu tiềm tàng 10 phút; thời gian phục hồi 43 phút
   So mục tiêu: trong 15/60 phút chỉ trong ví dụ; không là kết quả diễn tập

6. Tiêu chí xem xét lại và người tiếp nhận
   Vai trò đóng gói: hoàn thiện gói, nguồn tạo và manifest tin cậy
   Vai trò kiểm tra: cung cấp báo cáo mới đúng artifact sau khi sửa lỗi
   Vai trò quản lý dữ liệu: có bằng chứng tương thích và phục hồi phù hợp
   Vai trò phụ trách phát hành: chỉ xét mở cổng sau khi đủ các bằng chứng
   Vai trò nhận vận hành: ghi nhận phần đã nhận và giới hạn chưa nhận
   Thời hạn xử lý: chưa thống nhất; không tự gán ngày hoặc người thật
   Quyết định cuối phiếu: nhận mẫu tài liệu; KHÔNG chấp thuận phát hành
```

### Phân tích thiết kế và nhánh ngoại lệ

- **Một định danh, nhiều góc nhìn:** `REL-SYN-0140` nối bốn hồ sơ kiểm thử, gói, phát hành, phục hồi để người nhận không ghép kết quả của hai ứng viên khác nhau. Mã con chỉ giúp tìm phần trong phiếu, không tạo bằng chứng mới.
- **Trạng thái nguồn nằm ngay trong từng phần:** khi trích riêng số ca hoặc phép tính RPO/RTO, nhãn tổng hợp vẫn đi kèm. Điều này ngăn người đọc nhầm một ví dụ đầy đủ về mặt tài liệu thành một lần chạy thật.
- **Quyết định đi cùng điều kiện mở lại:** HOLD chỉ rõ phần thiếu và vai trò cung cấp, thay vì câu chung “cần kiểm tra thêm”. Nhận tài liệu không được hiểu là cho phép đưa ứng viên vào sử dụng.
- **Tách dữ liệu khỏi artifact:** phương án quay lui không dựa riêng vào phiên bản gói; schema, trạng thái việc nền và điểm dữ liệu quyết định rủi ro mất dữ liệu hoặc xuất trùng.

**Ngoại lệ cần xử lý:** người giao đổi tên wheel thành một tên mới rồi đề nghị chuyển trạng thái PASS nhưng vẫn không có checksum và báo cáo tương ứng. Phiếu giữ HOLD; chỉ cập nhật tên dự kiến nếu có lý do được ghi nhận, không sửa lịch sử thất bại hoặc tự gán bằng chứng. Nếu có báo cáo thật sau này, đó là một phiên bản hồ sơ mới được rà soát theo artifact mới, không làm cho dữ liệu tổng hợp trong mẫu trở thành dữ liệu thật.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Ghi “53 ca đạt” khi bảng còn 1 ca đóng gói thất bại | Chỉ nhìn kết quả mã nguồn; bỏ qua chức năng xuất bị thiếu tài nguyên trong wheel | Giữ `52 đạt / 1 thất bại`, ghi `DEF-SYN-07` chặn cổng; yêu cầu báo cáo đúng artifact sau sửa, không sửa đè kết quả cũ |
| Xem tên wheel là đủ để nhận dạng gói | Cùng một tên có thể chứa nội dung khác; báo cáo cũ không còn truy xuất được | Gắn tên với checksum, nguồn tạo bất biến và manifest tin cậy; trường chưa có phải ghi thiếu và chặn phát hành |
| Chép cả môi trường ảo rồi ghi “máy khác dùng được” | Môi trường có thể phụ thuộc đường dẫn, interpreter, nền tảng và thư viện cục bộ | Bàn giao hợp đồng runtime, phụ thuộc đã phân giải và artifact phù hợp nền tảng; phân biệt kế hoạch tái tạo với kết quả kiểm tra thật |
| Tự quay về `1.3.2` ngay khi ứng viên lỗi | Chưa chứng minh tương thích schema `7`; bản cũ có thể làm mất trường mới | Dừng tại cổng tương thích; ghi vai trò chọn sửa tiến hoặc phục hồi, không mặc định migration ngược an toàn |
| Lấy giờ hoàn tất sao lưu làm điểm dữ liệu để tính RPO | Bản sao có thể hoàn tất sau điểm dữ liệu mà nó bao phủ; đánh giá mất dữ liệu bị thấp đi | Ghi riêng điểm dữ liệu và giờ hoàn tất; dùng điểm dữ liệu sạch hợp lệ để tính khoảng mất dữ liệu tiềm tàng |
| Bật lại worker ngay khi web còn sống | Chưa đối soát việc dang dở, có thể xử lý trùng hoặc ghi vào nguồn dữ liệu sai | Chỉ ghi điều kiện mở worker khi đã xác nhận nguồn ghi duy nhất, danh sách việc dang dở, cơ chế chống trùng và người có quyền duyệt |

## Bài thực hành

### Đề bài soạn hồ sơ trên giấy

Không cài đặt, build, gọi dịch vụ, chạy kiểm thử, CI, triển khai hoặc phục hồi. Chỉ dựa vào tình huống trong bài để trả lời:

1. **Cơ bản — quyết định kiểm thử.** Đầu vào: báo cáo tổng hợp có 53 ca, 52 đạt và 1 thất bại ở phần đóng gói. Có được ghi “đủ điều kiện phát hành” vì kiểm thử mã nguồn đều đạt không? Viết một quyết định hai câu.
2. **Cơ bản — rà soát gói.** Đầu vào: manifest có tên wheel và phiên bản nhưng `sha256` và bản vá Python đều `null`. Ghi ít nhất ba điều còn thiếu trước khi chuyển giao runtime.
3. **Xử lý biên — tương thích dữ liệu.** Đầu vào: migration đã thêm trường mới; chưa có ca kiểm tra bản `1.3.2` trên schema `7`. Runbook có được tự động quay lui về `1.3.2` không? Chỉ ra cổng phải dừng.
4. **Xử lý biên — đánh giá phục hồi.** Đầu vào: với bản sao có điểm dữ liệu 09:50, sự cố 10:00, xác nhận phục hồi 10:43, tính khoảng mất dữ liệu tiềm tàng và thời gian phục hồi. Nếu điểm dữ liệu thực là 09:30 thì kết luận về RPO thay đổi thế nào?
5. **Tổng hợp — thiết kế cổng mở lại.** Đầu vào độc lập: bản phục hồi còn cô lập, worker chưa nhận việc, danh sách công việc có một việc đang xử lý trước sự cố và chưa xác định đã xuất thành công hay chưa. Viết một mục runbook phục hồi gồm tiền điều kiện, người quyết định, bằng chứng cần giữ và tiêu chí cho phép mở lại worker xuất.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Không: ca thiếu template tác động trực tiếp chức năng của gói phân phối; giữ quyết định HOLD, cần artifact sửa và bằng chứng kiểm tra lại. Các con số vẫn phải ghi là tổng hợp.
2. Thiếu checksum thật từ nguồn tin cậy, phiên bản interpreter đầy đủ và hồ sơ phụ thuộc đã phân giải; còn cần nguồn tạo, nền tảng và báo cáo kiểm tra đúng artifact. Không tự điền giá trị tưởng tượng. Checksum gắn báo cáo với nội dung gói, bản vá interpreter xác định runtime và hồ sơ phụ thuộc giúp đối chiếu môi trường; thiếu chúng thì chưa kiểm chứng được đối tượng bàn giao.
3. Không. Dừng ở cổng tương thích dữ liệu; chưa có bằng chứng thì không khởi động tùy tiện bản cũ trên schema mới. Người có quyền chọn sửa tiến hoặc phục hồi sau khi đánh giá mất dữ liệu.
4. Lần lượt là 10 phút và 43 phút theo định nghĩa đã nêu. Nếu điểm dữ liệu là 09:30 thì khoảng mất dữ liệu tiềm tàng là 30 phút, vượt mục tiêu RPO 15 phút, dù RTO vẫn là 43 phút.
5. Mục hợp lý phải giữ worker chưa nhận việc khi đang xác nhận, nêu người có quyền mở lại, đối chiếu trạng thái việc dang dở và chứng minh cơ chế chống trùng. “Server chạy rồi nên bật worker” không phải tiêu chí đủ. Mẫu trên giấy: **tiền điều kiện** là bản phục hồi cô lập, worker chưa nhận việc và danh sách việc dang dở đã giữ lại; **người quyết định** là vai trò phụ trách phát hành sau xác nhận của vai trò quản lý dữ liệu; **bằng chứng cần giữ** là trạng thái việc trước sự cố, khóa chống trùng và kết quả đối soát bản xuất; **tiêu chí mở lại** là chỉ một nguồn dữ liệu được quyền ghi, việc chưa rõ kết quả vẫn bị giữ để đối soát và mọi việc được phép xử lý lại đều có căn cứ không tạo bản xuất trùng. Cách này tránh coi một việc chưa xác định kết quả là việc chưa từng chạy.

Với bài 2, có thể trình bày bảng ba dòng: checksum tin cậy, interpreter đầy đủ, hồ sơ phụ thuộc; mỗi dòng ghi rõ phần còn thiếu và lý do nó ngăn đối chiếu hoặc tái tạo runtime. Với bài 5, câu trả lời cụ thể cho việc đang xử lý phải giữ trạng thái chờ đối soát, so khớp khóa chống trùng và bản xuất dự kiến trước khi vai trò phụ trách phát hành cho mở worker; không tự đánh dấu việc là chưa chạy rồi xử lý lại.

</details>

## Câu hỏi tự kiểm tra

1. Kế hoạch kiểm thử và báo cáo kiểm thử khác nhau ở loại thông tin nào? Vì sao một kế hoạch chi tiết chưa chứng minh ca đã đạt?
2. Vì sao kiểm thử trong checkout nguồn có thể đạt nhưng wheel vẫn thiếu template?
3. Checksum khớp có xác thực được nguồn gốc artifact nếu manifest cũng đến từ nguồn không tin cậy không?
4. Rollback ứng dụng khác restore dữ liệu như thế nào về hậu quả đối với thay đổi mới của người dùng?
5. Điều gì xảy ra với kết luận về khả năng phục hồi nếu chỉ ghi SQLite mở được hoặc kiểm tra cấu trúc đạt?
6. Vì sao nhận bộ tài liệu bàn giao không đồng nghĩa với phê duyệt phát hành?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Kế hoạch mô tả phạm vi, dữ liệu, thao tác và kỳ vọng; báo cáo ghi quan sát cùng danh tính đối tượng, môi trường và kết quả. Dự định làm không phải quan sát nên dù kế hoạch đầy đủ vẫn cần kết quả tương ứng trước khi kết luận đạt.
2. Checkout có thể cung cấp template ngay từ thư mục nguồn hoặc đường dẫn cục bộ. Gói chuyển giao không có tệp đó vẫn bị che lỗi nếu môi trường kiểm tra vô tình đọc được bản ngoài gói; vì vậy bằng chứng về artifact cần tách khỏi bằng chứng về nguồn.
3. Không. Sự khớp chỉ cho thấy nội dung hợp với giá trị đang đối chiếu; nếu cả hai cùng bị thay thì chưa có cơ sở tin người tạo. Cần nguồn manifest được bảo vệ và quy trình xác thực/phê duyệt phù hợp.
4. Rollback thay mã, artifact và cấu hình; restore đưa dữ liệu về điểm sao lưu nên có thể loại bỏ thay đổi sau điểm đó. Quay lui mã cũng còn phụ thuộc tương thích schema, không tự làm dữ liệu trở lại trạng thái cũ.
5. Chưa thể kết luận phục hồi nghiệp vụ thành công. Cấu trúc hợp lệ không bảo đảm quan hệ khóa ngoại, quyền sở hữu ghi chú, nội dung hoặc trạng thái việc nền đúng; runbook còn cần các đối chiếu và tiêu chí được duyệt.
6. Nhận tài liệu chỉ xác nhận phần đã chuyển và giới hạn người nhận biết. Phê duyệt phát hành cần bằng chứng đúng artifact, xử lý lỗi chặn và quyết định của vai trò được quyền; mẫu tổng hợp này không có các điều kiện đó.

</details>

## Checklist nghiệm thu

- [ ] Định danh phát hành, ứng viên, schema và phạm vi môi trường nhất quán ở bốn phần kiểm thử, gói, phát hành, phục hồi.
- [ ] Mỗi khối số liệu phân biệt được kế hoạch, quan sát thật và minh họa; số liệu tổng hợp không xuất hiện như bằng chứng nghiệm thu.
- [ ] Báo cáo giữ đủ đạt, thất bại, bỏ qua; tổng khớp và mỗi lỗi chặn có quyết định dừng rõ ràng.
- [ ] Manifest nêu nguồn tạo bất biến, artifact, checksum và nguồn tin cậy; phần chưa có được ghi thiếu, không được tự điền.
- [ ] Hợp đồng runtime nêu interpreter, nền tảng, phụ thuộc, ASGI hoặc WSGI phù hợp và tham chiếu cấu hình không chứa giá trị bí mật.
- [ ] Kế hoạch phát hành xác định người quyết định, cổng trước/sau thay đổi, giới hạn chờ và điều kiện không được mở sử dụng.
- [ ] Phương án quay lui có ma trận ứng dụng/schema; ô chưa kiểm chứng không được coi là tương thích hoặc tự động chạy bản cũ.
- [ ] Kế hoạch phục hồi giữ nguồn dữ liệu lỗi, chọn bản sao nhất quán và kiểm kê dữ liệu, trạng thái việc, cấu hình, gói cần phục hồi.
- [ ] Phép tính phục hồi dùng điểm dữ liệu thay vì giờ hoàn tất tệp; khoảng mất dữ liệu và thời gian phục hồi được đối chiếu riêng với RPO/RTO.
- [ ] Tiêu chí mở lại yêu cầu một nguồn ghi, đối soát việc nền và quyền phê duyệt; biên bản nhận tài liệu không bị diễn giải thành cho phép phát hành.

Trong lớp học, “đạt checklist” nghĩa là tài liệu mô tả đầy đủ và trung thực, kể cả kết luận HOLD; không có nghĩa ứng viên đã đạt cổng vận hành. Với hồ sơ thật, các điều kiện bằng chứng và quyền phê duyệt phải được xác nhận riêng.

## Kết luận

Bộ bàn giao tốt nối được **yêu cầu → ca kiểm thử → artifact → môi trường → quyết định triển khai → phương án phục hồi**. Mọi mắt xích đều cần đúng phiên bản, người chịu trách nhiệm và điều kiện dừng. Khi chưa có kết quả thật, ghi rõ chưa có; một hồ sơ trung thực về giới hạn còn hữu ích hơn báo cáo thành công không thể kiểm chứng.

## Tài liệu tham khảo

1. [pytest — Exit codes](https://docs.pytest.org/en/stable/reference/exit-codes.html): tra ý nghĩa mã thoát để phân biệt đạt, thất bại và không thu thập ca khi ghi báo cáo bàn giao.
2. [PyPA — Packaging Python Projects](https://packaging.python.org/en/latest/tutorials/packaging-projects/): tra vai trò khai báo dự án, backend và các dạng phân phối khi mô tả hồ sơ đóng gói.
3. [pip — Repeatable Installs](https://pip.pypa.io/en/stable/topics/repeatable-installs/): tra ghim phiên bản, hash và wheelhouse để xác định những gì cần ghi về phụ thuộc và môi trường tái tạo.
4. [Uvicorn — Settings](https://uvicorn.dev/settings/): tra hợp đồng đối tượng ASGI và các tùy chọn máy chủ để bàn giao đúng cấu hình dự kiến, không lẫn cấu hình phát triển.
5. [SQLite — Online Backup API](https://www.sqlite.org/backup.html): tra điều kiện và cơ chế bản sao nhất quán khi mô tả phương pháp sao lưu được chọn cho dự án thật.
6. [SQLite — PRAGMA integrity_check](https://www.sqlite.org/pragma.html#pragma_integrity_check): tra phạm vi kiểm tra toàn vẹn và phân biệt với kiểm tra khóa ngoại, tránh dùng một kiểm tra cấu trúc để thay toàn bộ xác nhận phục hồi.
