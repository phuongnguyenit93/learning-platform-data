# Phục vụ static file, media file và tệp tải xuống

> **Trọng tâm bài học:** Phân biệt vòng đời của static, media và tệp tải xuống để chọn đúng nơi lưu, thành phần gửi byte và chính sách cache. **Nguyên tắc cốt lõi:** Với tài liệu riêng, xác thực và kiểm tra quyền trên metadata phải diễn ra trước khi mở tệp, còn việc đóng tài nguyên và dọn dữ liệu phải được thiết kế xuyên suốt vòng đời máy chủ.

## Mục tiêu học tập

- Tách static, media công khai và tài liệu riêng theo nguồn gốc lẫn chính sách truy cập.
- Thiết kế luồng tải bằng định danh do máy chủ sinh, không nhận đường dẫn lưu trữ từ trình duyệt.
- Chọn header và cache theo tính chất tài nguyên.
- Giải thích ai giữ file handle, khi nào tệp sẵn sàng, và điều gì xảy ra khi worker được thay thế.
- Lập ca kiểm chứng với vài tệp văn bản nhỏ trong môi trường cục bộ do mình quản lý.

Một ứng dụng Python không chỉ trả JSON hoặc HTML. Trình duyệt còn cần CSS, ảnh và các tệp người dùng muốn tải về. Các byte có thể giống nhau, nhưng cách xuất bản, kiểm soát quyền và giữ chúng qua một lần khởi động lại máy chủ lại khác nhau.

Trong chương **Vòng đời máy chủ**, bài này đi từ phân loại tài nguyên đến tổ chức lưu trữ, phân phối và thu hồi. Mục tiêu là chọn đúng thành phần gửi tệp, không biến tiến trình WSGI/ASGI thành nơi giữ dữ liệu tạm bợ hoặc mở công khai tài liệu riêng. Ví dụ dùng Django 5.2; nguyên tắc áp dụng được khi xây dựng và phát hành dịch vụ Python bằng framework khác.

## 1. Phân loại theo nguồn gốc, quyền và mục đích sử dụng

| Nhóm | Nguồn tạo | Có thay đổi ngoài lần phát hành không? | Cách phân phối thường dùng |
|---|---|---|---|
| Static | Nhóm phát triển, bước build | Thường không trong cùng phiên bản | Web server hoặc CDN từ artifact đã duyệt |
| Media công khai | Người dùng hoặc tác vụ xử lý nội dung | Có | Kho lưu trữ và máy chủ nội dung công khai |
| Media riêng | Người dùng, nghiệp vụ | Có | Kiểm tra quyền trước khi gửi byte hoặc cấp quyền tải ngắn hạn |
| Tệp xuất báo cáo | Tác vụ đồng bộ hoặc nền | Có, thường có hạn sử dụng | API trạng thái rồi endpoint tải có phân quyền |

**Static** thường gồm stylesheet, JavaScript, phông chữ và hình minh họa đi cùng mã nguồn. **Media** nói về nội dung được tạo hoặc đưa vào trong lúc hệ thống hoạt động. **Download** nói về cách trả nội dung cho người nhận, không phải một loại lưu trữ thứ ba loại trừ hai nhóm kia. Một ảnh có thể là media và cũng được tải dưới dạng attachment.

Ví dụ, một cổng quản lý công việc có:

- Biểu tượng sản phẩm: static công khai, phát hành cùng giao diện.
- Ảnh đại diện đã được duyệt công khai: media công khai, có phiên bản riêng.
- Bản ghi chú của từng thành viên: tài liệu riêng, chỉ chủ sở hữu được tải.

Không suy quyền từ phần mở rộng. Hai tệp `.txt` có thể có chính sách hoàn toàn khác nhau. Cũng không suy rằng một URL dài hoặc khó đoán thì đã có phân quyền.

## 2. Tách đường đi của byte khỏi quyết định nghiệp vụ

### 2.1. Sơ đồ trách nhiệm

```mermaid
flowchart TD
    B["Trình duyệt"] --> C{"Tài nguyên công khai?"}
    C -->|Có| P["Web server hoặc CDN"]
    P --> S["Kho static hoặc media công khai"]
    C -->|Không| A["Ứng dụng Python xác thực"]
    A --> M["Tra metadata và kiểm tra quyền"]
    M -->|Không được đọc| D["Từ chối, không gửi byte tài liệu"]
    M -->|Được đọc| F{"Chọn thành phần gửi byte"}
    F --> R["FileResponse cho tệp nhỏ"]
    F --> H["Chuyển giao được bảo vệ"]
    R --> K["Đọc kho tệp riêng"]
    H --> K
```

Ứng dụng trả lời câu hỏi **ai được đọc gì**. Thành phần phân phối trả lời câu hỏi **gửi byte như thế nào**. Không nhất thiết mọi byte đều phải đi qua Python, nhưng không được bỏ mất quyết định quyền khi tối ưu đường đi.

Một thiết kế đơn giản, tải thấp có thể để ứng dụng gửi các tài liệu nhỏ. Khi cần nhiều lượt tải đồng thời, web server hoặc object storage thường thích hợp hơn cho phần truyền dữ liệu. Chỉ chuyển sang mô hình đó sau khi xác định được cơ chế bảo vệ tương đương, cách quan sát lỗi và chính sách hết hạn.

### 2.2. Ba vùng lưu trữ khác nhau

```text
artifact của ứng dụng       mã Python, template, dependency
artifact static            chỉ tài nguyên đã duyệt để công khai
kho dữ liệu bền vững        media và tài liệu riêng, tách khu vực theo quyền
```

Không dùng cả thư mục dự án làm thư mục public. Không đặt cơ sở dữ liệu, cấu hình bí mật, bản sao lưu hoặc tài liệu riêng cạnh CSS để tiện triển khai. Vùng public phải chứa **chỉ những gì đã chủ động cho phép công khai**, kể cả khi người đọc biết trước tên tệp.

Với kho riêng, cấu hình thư mục gốc ở phía vận hành. Client chỉ gửi định danh nghiệp vụ; ứng dụng lấy metadata rồi suy ra tên lưu trữ theo quy tắc nội bộ. Tên gợi ý khi tải về không phải tên vật lý và không có quyền quyết định nơi đọc.

Filesystem cũng là một ranh giới tin cậy: tài khoản phục vụ tệp chỉ cần quyền đọc; chỉ quy trình ghi được kiểm soát mới có quyền tạo dữ liệu. Các ví dụ dưới đây giả định kho không có liên kết tượng trưng và không có tiến trình không tin cậy được thay thế tệp bên trong. Định danh an toàn không thay thế việc quản lý quyền hệ điều hành.

## 3. Static file: build một lần, xuất bản có phiên bản

### 3.1. Từ mã nguồn đến artifact

Trong Django, `STATIC_URL` là tiền tố URL, còn `STATIC_ROOT` là nơi thu gom kết quả phục vụ khi triển khai. Chúng không phải cùng một loại giá trị. Quy trình production gồm thu gom bằng `collectstatic`, rồi đưa kết quả đến thành phần phục vụ static; không dùng cơ chế tiện lợi của máy chủ phát triển làm phương án production. Xem [hướng dẫn triển khai static chính thức của Django](https://docs.djangoproject.com/en/5.2/howto/static-files/deployment/).

Một cấu hình minh họa cho **một phiên bản phát hành**:

```python
# settings.py: các đường dẫn do bên triển khai kiểm soát
from pathlib import Path

STATIC_URL = "/static/"
STATIC_ROOT = Path("/srv/example/assets/release-42")
```

Đây là thư mục kết quả, không phải nơi người dùng tải tệp lên. Trong dự án có nhiều ứng dụng, nên đặt tên tài nguyên theo namespace như `tasks/css/site.css` để tránh trùng tên giữa các thành phần.

Khi cần tên gắn với nội dung, cấu hình backend của alias `staticfiles` trong `STORAGES` thành `django.contrib.staticfiles.storage.ManifestStaticFilesStorage`, đồng thời giữ nguyên cấu hình storage mặc định phù hợp với dự án. Backend này tạo tên có hash và manifest ánh xạ. Template nên dùng thẻ `{% static %}` thay vì viết cứng tên có hash. Chi tiết nằm trong [tham chiếu staticfiles](https://docs.djangoproject.com/en/5.2/ref/contrib/staticfiles/).

```django
{% load static %}
<link rel="stylesheet" href="{% static 'tasks/css/site.css' %}">
```

Hash trong tên ở đây phục vụ việc định danh phiên bản nội dung, không phải chữ ký cấp quyền.

### 3.2. Web server chỉ nhìn thấy artifact công khai

Nếu dùng Nginx, một đoạn cấu hình trong `server` hiện có có thể ánh xạ tiền tố static vào artifact đã duyệt:

```nginx
location /static/ {
    alias /srv/example/assets/release-42/;
    autoindex off;
    add_header X-Content-Type-Options nosniff always;
}
```

Hai dấu `/` cuối tiền tố và đường dẫn đích thể hiện ánh xạ thư mục trong ví dụ. Cấu hình đầy đủ còn phải nạp bảng MIME phù hợp và giữ các thiết lập HTTPS, logging, proxy của hệ thống. Đây không phải cấu hình máy chủ hoàn chỉnh. Tham khảo ngữ nghĩa [`alias` trong tài liệu Nginx](https://nginx.org/en/docs/http/ngx_http_core_module.html#alias).

`autoindex off` không biến tệp trong thư mục đó thành riêng tư. Nó chỉ không hiển thị danh sách thư mục. Phân quyền tài liệu không được dựa vào việc giấu danh sách.

### 3.3. Thứ tự phát hành có ảnh hưởng trực tiếp đến người dùng

Một thứ tự triển khai hợp lý:

1. Build và kiểm tra artifact static trong vùng staging tin cậy.
2. Xuất bản các tài nguyên mới trước khi HTML mới tham chiếu tới chúng.
3. Triển khai ứng dụng cùng manifest tương ứng.
4. Giữ tài nguyên của phiên bản trước trong khoảng còn có client hoặc trang đã cache sử dụng.
5. Chỉ dọn phiên bản cũ theo chính sách giữ lại đã định.

Nếu dùng đường dẫn theo release, ứng dụng và máy chủ static phải thống nhất cách chọn release. Không để HTML cũ trỏ vào những tên đã bị xóa ngay khi đổi release. Khả năng rollback phải bao gồm mã ứng dụng, manifest và các byte static tương ứng.

Chỉ dùng cache dài với `immutable` cho URL thực sự không đổi nội dung trong thời gian còn mới. Khi nội dung thay đổi, xuất bản URL mới. Đây là ý nghĩa của [immutable trong RFC 8246](https://www.rfc-editor.org/rfc/rfc8246.html), không phải lời hứa rằng mọi tệp `.css` đều bất biến.

## 4. Media: xuất bản là một trạng thái, không chỉ là ghi xong một tệp

Media có vòng đời khác static. Một tác vụ nền có thể tạo ảnh thu nhỏ trong khi nhiều worker đang xử lý request. Nếu bản ghi được đánh dấu sẵn sàng quá sớm, người nhận gặp tệp thiếu hoặc chưa hoàn thiện.

Một mô hình trạng thái đơn giản:

```mermaid
flowchart LR
    A["Đang tiếp nhận hoặc tạo"] --> B{"Nội dung và giới hạn đạt?"}
    B -->|Có| C["Lưu byte hoàn chỉnh"]
    C --> D["Sẵn sàng phân phối"]
    D --> E["Hết hạn hoặc thu hồi"]
    E --> F["Dọn byte theo chính sách"]
    B -->|Không| G["Không công bố, ghi nhận lỗi"]
    G --> F
```

Thiết kế nên quy định rõ:

- **Đầu vào:** loại nội dung cho phép, kích thước tối đa, số lượng và hạn mức của chủ sở hữu.
- **Metadata:** định danh máy chủ sinh, chủ sở hữu, trạng thái, loại nội dung đã xác định, kích thước, vị trí hoặc khóa storage nội bộ, thời hạn lưu nếu có.
- **Ghi dữ liệu:** hoàn tất việc ghi trước khi cho phép đọc; không sửa tại chỗ một đối tượng đã xuất bản dưới URL bất biến.
- **Lỗi một phần:** database và filesystem/object storage không tự tạo thành một giao dịch chung. Cần xử lý bản ghi chưa sẵn sàng, byte mồ côi và retry có kiểm soát.
- **Thu hồi:** chặn các lần cấp quyền đọc mới trước, rồi dọn dữ liệu theo chính sách. Không hứa thu hồi được những bản người nhận đã tải về.

Tên tệp gốc và MIME do client khai báo chỉ là đầu vào, không phải chứng nhận nội dung. Kho chứa media không được có cơ chế thực thi nội dung như mã ứng dụng. Với nội dung người dùng không tin cậy cần hiển thị công khai, cân nhắc miền chuyên biệt không dùng cookie đăng nhập của ứng dụng; tài liệu Django còn phân tích vì sao chỉ tách sang subdomain có thể chưa đủ. Không có một phép kiểm tra framework duy nhất bảo đảm mọi nội dung tải lên đều an toàn. Xem [khuyến cáo về nội dung do người dùng cung cấp](https://docs.djangoproject.com/en/5.2/topics/security/#user-uploaded-content).

Bài này không xây endpoint upload. Phần minh họa chỉ dùng văn bản nhỏ do chính ứng dụng tạo, để tập trung vào phân phối và vòng đời tài nguyên.

## 5. Sản phẩm mẫu: Django tải tài liệu riêng theo định danh

**Kịch bản đầu-cuối:** Trong cổng công việc thuộc quyền quản lý của nhóm, tài khoản thử nghiệm A cần tải một ghi chú do ứng dụng tạo. Đầu vào là tài khoản A đã có trong database thử nghiệm, kho fixture riêng đã cấu hình và payload cố định `b"A tiny local note.\n"` gồm 19 byte. Không có đường dẫn hoặc tên lưu trữ do trình duyệt lựa chọn.

Sản phẩm gồm model, hàm chọn đường dẫn nội bộ, hàm tạo fixture, view và URLconf dưới đây. Sau khi tích hợp vào dự án Django có xác thực, bên chuẩn bị tạo đúng một fixture cho A và nhận `asset.id`; giao diện dùng định danh đó cho route `download-asset`. Với A đã đăng nhập và bản ghi sẵn sàng, kết quả mong đợi là `200`, đúng 19 byte đã tạo, kiểu `text/plain; charset=utf-8`, attachment `note.txt` và chính sách không lưu cache của endpoint riêng. Đây là hợp đồng đầu ra để đối chiếu, không phải kết quả đã chạy thử.

**Nhánh ngoại lệ:** Khi bản ghi chưa sẵn sàng hoặc không thuộc chủ sở hữu, truy vấn kết thúc bằng `404` trước khi mở tệp. Khi metadata còn nhưng fixture không còn trong kho, view cũng trả `404` thay vì gửi một nội dung khác. Lỗi hạ tầng ngoài các tình huống đã xử lý cần được ghi nhận để vận hành khắc phục, không tự chuyển thành tải thành công.

### 5.1. Phạm vi và điều kiện tích hợp

Tính năng minh họa có các ràng buộc cố ý:

- Chỉ phục vụ `.txt` do ứng dụng tạo, tối đa **64 KiB mỗi tệp**.
- Tên lưu trữ là UUID do máy chủ sinh, không dùng tên do client cung cấp.
- Người dùng đăng nhập chỉ được tải tài liệu mình sở hữu, có trạng thái `ready`.
- Kho riêng không có URL public và không thuộc thư mục static.
- Ví dụ ưu tiên đường đi **Django 5.2 qua WSGI** cho tệp nhỏ. Không mặc định suy ra hiệu năng tương tự trên ASGI.

Các đoạn mã thuộc một ứng dụng Django tên `downloads` trong dự án đã có database, session, middleware xác thực và luồng đăng nhập. Ứng dụng phải được đăng ký trong `INSTALLED_APPS`, model phải có migration tương ứng. Đây là mã của tính năng tích hợp, không phải toàn bộ dự án hoặc hướng dẫn mở máy chủ.

Trong môi trường cục bộ, cấu hình kho bằng một thư mục rỗng dành riêng cho fixture do bạn kiểm soát, tách khỏi thư mục public:

```python
# settings.py: chỉ là cấu hình kho của ví dụ cục bộ
PRIVATE_DOWNLOAD_ROOT = BASE_DIR / "local-fixtures" / "private-downloads"
```

Bên chuẩn bị môi trường tạo thư mục này với quyền thích hợp trước khi dùng tính năng. Trong production, thay bằng volume bền vững hoặc storage phù hợp; không đặt dữ liệu cần giữ lại trong thư mục release sẽ bị thay thế.

### 5.2. Metadata và quy tắc tên lưu trữ

```python
# downloads/models.py
import uuid

from django.conf import settings
from django.db import models


class DownloadAsset(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    ready = models.BooleanField(default=False)
    byte_size = models.PositiveIntegerField(default=0)
```

`default=uuid.uuid4` truyền hàm để sinh giá trị cho từng đối tượng, không gọi hàm một lần khi nạp module. [Django UUIDField](https://docs.djangoproject.com/en/5.2/ref/models/fields/#uuidfield) và [module uuid của Python](https://docs.python.org/3/library/uuid.html) mô tả các API này.

Dùng chung một hàm nội bộ cho cả bên ghi lẫn bên đọc:

```python
# downloads/storage_paths.py
from pathlib import Path
from uuid import UUID

from django.conf import settings

MAX_FIXTURE_BYTES = 64 * 1024


def local_asset_path(asset_id: UUID) -> Path:
    root = Path(settings.PRIVATE_DOWNLOAD_ROOT).resolve(strict=True)
    return root / f"{asset_id.hex}.txt"
```

`root` đến từ cấu hình được tin cậy. Phần tên chỉ gồm dạng hex của UUID và hậu tố cố định. Client không có tham số để thay thư mục gốc, đường dẫn con hay phần mở rộng. Việc `resolve()` ở đây chuẩn hóa root do vận hành cung cấp; nó không phải phép kiểm tra quyền sở hữu tài liệu.

### 5.3. Fixture nhỏ do máy chủ tạo

Hàm sau chỉ dùng để chuẩn bị **một fixture văn bản cục bộ** cho một tài khoản thử nghiệm đã tồn tại. Không đưa hàm này thành endpoint công khai và không dùng tài liệu thật.

```python
# downloads/fixtures.py
from .models import DownloadAsset
from .storage_paths import MAX_FIXTURE_BYTES, local_asset_path


def make_local_fixture(owner):
    payload = b"A tiny local note.\n"
    if len(payload) > MAX_FIXTURE_BYTES:
        raise ValueError("Fixture exceeds the local size limit")

    asset = DownloadAsset.objects.create(owner=owner)
    destination = local_asset_path(asset.id)

    # Chế độ xb tránh ghi đè một đối tượng đã có cùng tên.
    with destination.open("xb") as output:
        output.write(payload)

    # Chỉ công bố sau khi luồng ghi đã đóng.
    asset.byte_size = len(payload)
    asset.ready = True
    asset.save(update_fields=["byte_size", "ready"])
    return asset
```

Mỗi lần chuẩn bị chỉ cần một hoặc hai fixture cho các tài khoản thử nghiệm. Nếu ghi file hoặc lưu database thất bại, không chuyển tùy tiện bản ghi sang `ready`. Ví dụ cố ý giữ rõ ranh giới lỗi: một bản ghi chưa sẵn sàng hoặc một tệp chưa được liên kết hoàn chỉnh cần được quy trình dọn fixture xử lý. Không coi `transaction.atomic()` là cách rollback byte trên đĩa.

### 5.4. Xác thực, kiểm tra quyền rồi mới mở tệp

```python
# downloads/views.py
import os
import stat

from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from .models import DownloadAsset
from .storage_paths import MAX_FIXTURE_BYTES, local_asset_path


@never_cache
@login_required
@require_safe
def download_asset(request, asset_id):
    asset = get_object_or_404(
        DownloadAsset,
        id=asset_id,
        owner=request.user,
        ready=True,
    )

    try:
        opened = local_asset_path(asset.id).open("rb")
    except FileNotFoundError:
        raise Http404("File unavailable") from None

    try:
        info = os.fstat(opened.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_size > MAX_FIXTURE_BYTES
            or info.st_size != asset.byte_size
        ):
            raise Http404("File unavailable")

        response = FileResponse(
            opened,
            as_attachment=True,
            filename="note.txt",
            content_type="text/plain; charset=utf-8",
        )
        response["X-Content-Type-Options"] = "nosniff"
        return response
    except Exception:
        # Nếu chưa bàn giao thành công, bên mở tệp chịu trách nhiệm đóng.
        opened.close()
        raise
```

```python
# downloads/urls.py
from django.urls import path

from .views import download_asset

urlpatterns = [
    path("downloads/<uuid:asset_id>/", download_asset, name="download-asset"),
]
```

URLconf của dự án tích hợp bằng `path("", include("downloads.urls"))` với `include` từ `django.urls`.

Phân tích thiết kế và luồng xử lý đáng chú ý:

1. `login_required` lấy danh tính đã xác thực qua cơ chế của dự án. Mặc định, khách chưa đăng nhập được chuyển tới trang đăng nhập, không nhận byte tài liệu. Cơ chế này được mô tả trong [hướng dẫn xác thực Django](https://docs.djangoproject.com/en/5.2/topics/auth/default/#the-login-required-decorator).
2. Truy vấn metadata có điều kiện `owner=request.user`. Tài liệu của tài khoản khác, không tồn tại hoặc chưa sẵn sàng cùng nhận kết quả không khả dụng. Không mở tệp trước rồi mới xét quyền.
3. UUID lấy từ bản ghi đã tìm được quyết định tên lưu trữ. Tên tải xuống là hằng số do máy chủ chọn.
4. Kiểm tra kích thước trên file handle vừa mở và đối chiếu metadata trước khi tạo phản hồi. Giới hạn này dành cho fixture, không phải hạn mức tổng băng thông hoặc số lượt tải đồng thời.
5. Sau khi trả `FileResponse`, framework tiếp tục gửi byte và đóng tệp khi vòng đời phản hồi kết thúc. Không bao `return FileResponse(...)` trong một khối `with open(...)` làm tệp bị đóng quá sớm. Xem [hợp đồng FileResponse của Django](https://docs.djangoproject.com/en/5.2/ref/request-response/#fileresponse-objects).

`require_safe` cho phép GET và HEAD. HEAD vẫn cần cùng quyền truy cập nhưng không có thân phản hồi trên đường truyền. `never_cache` thêm chính sách có `private` và `no-store` cho phản hồi được decorator xử lý. Các hành vi này nằm trong [tài liệu view decorator](https://docs.djangoproject.com/en/5.2/topics/http/decorators/). Phản hồi lỗi do cơ chế xử lý exception tạo ở ngoài view cần có chính sách cache riêng; không để proxy/CDN cache endpoint riêng hoặc negative-cache lỗi của nó.

Ví dụ không xử lý riêng byte range và không tự thêm `Accept-Ranges`. Nó cũng không tạo `ETag` hay triển khai conditional download. Không suy rằng dùng tên lớp `FileResponse` thì mọi framework có cùng bộ tính năng HTTP.

### 5.5. Khi dùng Flask hoặc Starlette

Với Flask, `send_file()` dành cho vị trí tệp tin cậy. `send_from_directory()` hỗ trợ giới hạn việc chọn tệp trong một thư mục, nhưng thư mục gốc phải do ứng dụng kiểm soát; vẫn cần kiểm tra quyền nghiệp vụ trước khi gửi. Tên tải về dùng tham số `download_name`, và `as_attachment=True` chọn cách tải xuống. Đây là API của [Flask hiện hành trong nhánh tài liệu stable](https://flask.palletsprojects.com/en/stable/api/#flask.send_from_directory), không nên trộn với tên tham số của các phiên bản cũ.

Với Starlette, tài liệu `FileResponse` mô tả các header tệp và hỗ trợ range. Tuy nhiên, lớp này không tự biết ai là chủ sở hữu tài liệu. Cần tra metadata và xét quyền trước khi chọn đường dẫn tin cậy. Xem [Starlette Responses](https://starlette.dev/responses/#fileresponse) và đối chiếu đúng phiên bản đã khóa trong dự án.

## 6. HTTP: tên tệp, cache và tải một phần là các quyết định riêng

### 6.1. Hợp đồng phản hồi

| Thành phần | Quyết định cần làm rõ |
|---|---|
| `Content-Type` | Kiểu dữ liệu thực sự được ứng dụng chấp nhận hoặc tạo ra |
| `Content-Disposition` | Cho phép hiển thị theo kiểu nội dung hay gợi ý tải attachment; tên gợi ý do máy chủ quản lý |
| `Content-Length` | Độ dài byte của biểu diễn được gửi, nếu xác định được |
| `Cache-Control` | Ai được lưu phản hồi và khi nào được dùng lại |
| `ETag`, `Last-Modified` | Bộ kiểm tra phiên bản nếu triển khai conditional request |
| `Accept-Ranges`, `Content-Range` | Khả năng và kết quả tải một phần nếu stack có hỗ trợ |

`attachment` gợi ý trình duyệt xử lý dưới dạng tệp tải về, không mã hóa nội dung và không thay kiểm tra quyền. Với tên tiếng Việt, dùng API framework có hỗ trợ mã hóa header thay vì tự nối chuỗi. Ngữ nghĩa tên tệp và cách trình bày được định nghĩa trong [RFC 6266](https://www.rfc-editor.org/rfc/rfc6266.html).

Không lấy độ dài chuỗi ký tự để điền `Content-Length`: văn bản Unicode khi mã hóa có thể dùng nhiều byte cho một ký tự. Nếu tầng sau nén hoặc biến đổi biểu diễn, độ dài và bộ kiểm tra phiên bản phải nhất quán với biểu diễn cuối cùng. Ưu tiên để thành phần thực sự phục vụ tệp sinh những header nó quản lý.

### 6.2. Ba chính sách cache không thể hoán đổi

- **Static có URL phiên bản bất biến:** có thể dùng `public, max-age=31536000, immutable` nếu quy trình phát hành bảo đảm URL đó không đổi nội dung trong thời gian hiệu lực.
- **Tài nguyên công khai có URL ổn định nhưng được cập nhật:** chọn thời gian mới ngắn hoặc yêu cầu xác nhận lại bằng validator thích hợp.
- **Tài liệu riêng của ví dụ:** không dùng shared cache; `private, no-store` là lựa chọn bảo thủ.

`no-cache` cho phép lưu nhưng yêu cầu xác nhận lại trước khi dùng; `no-store` yêu cầu không lưu. `private` ngăn shared cache lưu phản hồi nhưng không tự cấm cache riêng của trình duyệt. Đây là những chỉ thị khác nhau trong [RFC 9111](https://www.rfc-editor.org/rfc/rfc9111.html#section-5.2.2). Không coi các chỉ thị này là phương thức thu hồi những bản đã được tải hoặc lưu trước đó.

### 6.3. Conditional request và range

Với tài nguyên công khai có validator, client có thể kiểm tra phiên bản và nhận `304 Not Modified` không kèm nội dung khi phù hợp. Với tài liệu riêng, việc đưa ra kết quả xác nhận lại cũng phải nằm sau quyết định quyền truy cập.

Range phục vụ nhu cầu đọc một phần hoặc tiếp tục tải. Khi được hỗ trợ, một phần hợp lệ có thể nhận `206 Partial Content`; phần không thỏa mãn có thể nhận `416`. Máy chủ không hỗ trợ có thể bỏ qua yêu cầu range và trả toàn bộ biểu diễn. `HEAD` không có thân phản hồi, dù có thể mang thông tin về độ dài của GET. Xem [HTTP Semantics, RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html).

Không tự viết cơ chế chia byte nếu framework hoặc web server đã giải quyết đúng. Khi áp dụng, mọi lần tải tiếp vẫn phải giữ chính sách quyền và đối tượng bất biến tương ứng, đồng thời có giới hạn tài nguyên phù hợp.

## 7. Vận hành trong suốt vòng đời máy chủ

### 7.1. Khởi động và kiểm tra sẵn sàng

Trước khi nhận traffic, xác nhận cấu hình trỏ đúng kho, quyền đọc phù hợp và artifact static của release đã có. Health check có thể đọc metadata hoặc một fixture kiểm tra nhỏ đã định danh sẵn; không quét toàn bộ cây tệp mỗi lần kiểm tra.

Với nhiều replica, một worker tạo tệp trên đĩa cục bộ không có nghĩa các worker khác nhìn thấy tệp đó. Chọn volume dùng chung hoặc object storage phù hợp. Không dùng dictionary trong RAM của một process làm nguồn dữ liệu duy nhất cho quyền sở hữu hay trạng thái tệp.

Giữ database metadata và dữ liệu tệp trong kế hoạch backup/restore chung. Khôi phục chỉ database có thể tạo các bản ghi trỏ đến byte đã mất; khôi phục chỉ tệp có thể để lại byte không còn chủ sở hữu.

### 7.2. Trong lúc phục vụ

Truyền từng phần giúp tránh tạo một đối tượng bytes lớn bằng toàn bộ tệp, nhưng không có nghĩa lượt tải không tốn worker, file descriptor hoặc băng thông. Trong WSGI, một phản hồi kéo dài có thể giữ worker bận suốt thời gian gửi. Lập giới hạn đồng thời, timeout và hạn mức phù hợp thay vì chỉ tăng số worker.

Django 5.2 lưu ý API tệp của Python là đồng bộ; phục vụ `FileResponse` qua ASGI phải tiêu thụ hết nội dung để gửi. Không coi đổi view sang `async def` là đủ để biến I/O tệp thành bất đồng bộ. Với tệp lớn hoặc nhiều kết nối, đánh giá thành phần phân phối chuyên dụng hoặc cơ chế I/O phù hợp trước khi triển khai; xem [ghi chú ASGI của FileResponse](https://docs.djangoproject.com/en/5.2/ref/request-response/#fileresponse-objects).

Theo dõi ít nhất:

- Số lượt tải thành công, không khả dụng, bị từ chối và lỗi storage.
- Thời gian trước khi bắt đầu gửi và thời gian truyền toàn bộ khi tầng phục vụ đo được.
- Byte thực tế gửi, kết nối bị ngắt, số file handle và dung lượng kho.
- Số bản ghi chưa sẵn sàng quá hạn, byte mồ côi và tác vụ dọn thất bại.

Log nên dùng mã request và định danh tài liệu cần thiết. Không ghi nội dung riêng, cookie, token hoặc URL có quyền tải vào log thông thường. Nếu chuyển byte sang proxy/storage, cần quan sát tại tầng đó; thời điểm view trả về chưa chứng minh client đã nhận đủ tệp.

### 7.3. Graceful shutdown và dọn dữ liệu

Khi thay worker, ngừng nhận request mới rồi cho phản hồi đang gửi có cơ hội hoàn tất trong ngân sách graceful shutdown. Hết ngân sách vẫn có thể bị ngắt; không hứa rằng mọi lượt tải sẽ sống qua việc dừng process. Mỗi framework/server có hợp đồng đóng tài nguyên riêng cần đối chiếu trong phiên bản được dùng.

Tệp báo cáo hết hạn nên được dọn bởi tác vụ có thể retry, không phụ thuộc duy nhất vào một callback trong worker web. Callback có thể không chạy nếu process bị dừng đột ngột. Có thể tách hai bước: đánh dấu không được cấp lượt tải mới, rồi dọn byte theo chính sách có tính đến các lượt đọc đang diễn ra. Không giả định hành vi xóa tệp đang mở giống nhau trên mọi hệ điều hành và storage.

### 7.4. Chuyển giao byte mà vẫn giữ quyền

Hai hướng mở rộng phổ biến:

- **Web server gửi sau kiểm tra quyền:** ứng dụng chọn một tham chiếu nội bộ từ metadata tin cậy; khu vực lưu trữ không truy cập trực tiếp từ bên ngoài. Nginx có khái niệm location `internal`, được mô tả trong [tài liệu core module](https://nginx.org/en/docs/http/ngx_http_core_module.html#internal). Cần kiểm chứng toàn bộ cấu hình trước khi dùng cho tài liệu riêng.
- **Object storage gửi bằng quyền tải ngắn hạn:** ứng dụng xét quyền rồi cấp một quyền chỉ đọc cho đúng đối tượng, có thời hạn phù hợp. Liên kết đó là một khả năng truy cập cần bảo vệ, không phải định danh vô hại. Việc thu hồi quyền của người dùng có thể không vô hiệu ngay một liên kết đã cấp; phải xét cơ chế của nhà cung cấp.

Không triển khai chuyển giao bằng một URL công khai cố định đến kho riêng. Mô hình mới chỉ đúng khi không có đường phân phối khác bỏ qua quyết định quyền.

## 8. Kiểm chứng bằng fixture cục bộ có giới hạn

### 8.1. Dữ kiện kiểm chứng

Chỉ dùng dự án thử nghiệm thuộc quyền quản lý của bạn, database thử nghiệm và thư mục fixture riêng. Chuẩn bị hai tài khoản A, B; tạo tối đa một fixture bằng `make_local_fixture` cho mỗi tài khoản. Nội dung cố định trong ví dụ là văn bản vô hại; từng tệp nhỏ hơn 64 KiB. Không dùng tệp cá nhân, không chọn đường dẫn bên ngoài kho fixture và không gửi request tới dịch vụ thật.

Ghi lại UUID được máy chủ trả về cho A và B. Các ca dưới đây chỉ sử dụng hai định danh đó và một UUID mới do bộ tạo của môi trường thử nghiệm sinh nhưng chưa có bản ghi. Không cần dữ liệu đầu vào đặc biệt hoặc thử các đường dẫn tùy ý.

| Ca | Điều kiện | Kết quả mong đợi |
|---|---|---|
| Chủ sở hữu tải | A đăng nhập, yêu cầu fixture A đã sẵn sàng | `200`, nội dung khớp fixture, attachment `note.txt` |
| Chưa đăng nhập | Khách yêu cầu fixture A | Chuyển tới đăng nhập theo cấu hình, không có byte tài liệu |
| Quyền sở hữu tách biệt | B đăng nhập, yêu cầu fixture A trong kiểm thử quyền được phép | `404`, không có byte tài liệu |
| Chưa công bố | Fixture A tạm được đánh dấu `ready=False` trong database thử nghiệm | `404` |
| Chưa có metadata | A yêu cầu UUID thử nghiệm chưa có bản ghi | `404` |
| Kho thiếu byte | Bên chuẩn bị fixture tạm chuyển đúng fixture A khỏi kho thử nghiệm | `404`; phục hồi fixture sau ca kiểm tra |
| HEAD hợp lệ | A gửi HEAD cho fixture A sẵn sàng | `200`, có header phù hợp, không có thân trên đường truyền |
| Cache riêng | A tải fixture A | Có chỉ thị `private` và `no-store`; proxy không cache endpoint |
| Đóng tài nguyên | Hoàn tất hoặc đóng phản hồi trong test harness | File handle được giải phóng |

Khi dùng Django test client để kiểm tra nội dung streaming, thu thập `response.streaming_content` chỉ cho fixture nhỏ này và đóng `response` trong khối `finally`. Đọc thuộc tính `.content` như phản hồi thông thường không phù hợp với phản hồi streaming. Không mở rộng thử nghiệm này thành đo tải lớn.

Các kiểm chứng ở cấp view không chứng minh được MIME, cache, HEAD và đóng kết nối của toàn bộ proxy/server. Với static, dùng một stylesheet nhỏ đã duyệt và một trang thử nghiệm để kiểm tra thêm đường đi triển khai. Khi có tầng chuyển giao, kiểm tra tại ranh giới đó trong môi trường được phép, không chỉ ở mock của ứng dụng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| CSS và ghi chú riêng cùng nằm trong vùng public | Quyền truy cập bị suy theo nơi triển khai; máy chủ static không xét chủ sở hữu | Chỉ xuất bản artifact đã duyệt; chuyển ghi chú sang kho riêng và route có điều kiện `owner` |
| Truy vấn bản ghi chỉ bằng UUID | Định danh bị nhầm là quyền đọc; người đã đăng nhập vẫn có thể không phải chủ sở hữu | Sai: chỉ lọc `id`; đúng: lọc đồng thời `id`, `owner=request.user`, `ready=True` trước khi mở tệp |
| Trả `FileResponse` từ bên trong `with open(...)` | View kết thúc khối `with` trước lúc framework gửi xong, khiến file handle đóng sớm | Bàn giao file handle còn mở cho `FileResponse`; nếu tạo response thất bại thì bên mở phải đóng như mục 5.4 |
| Tài liệu riêng dùng chính sách cache của CSS bất biến | Shared cache có thể giữ byte ngoài quyết định quyền của ứng dụng | Tách chính sách endpoint riêng, dùng `private, no-store` và cấu hình proxy không cache cả phản hồi lỗi |
| Đánh dấu `ready=True` trước khi đóng luồng ghi | Request nhìn thấy metadata sẵn sàng trong khi byte còn thiếu | Ghi hoàn chỉnh và đóng luồng trước, sau đó lưu kích thước và trạng thái; theo dõi lỗi một phần để dọn hoặc retry |
| Nâng từ một lên nhiều replica nhưng giữ media trong ổ tạm từng worker | Request sau restart hoặc đổi replica không nhìn thấy byte tương ứng với metadata | Chọn kho bền vững được chia sẻ phù hợp, giữ metadata ngoài process và đưa cả hai vào kế hoạch backup/restore |

## Bài thực hành

Chỉ lập thiết kế và đối chiếu mã trong bài; các dữ kiện dưới đây đều thuộc ứng dụng thử nghiệm do bạn quản lý. Không cần chạy máy chủ, gửi request hoặc tìm đường dẫn nào khác.

### Bài 1. Lập bản đồ ba loại tài nguyên

Đầu vào: một trang công việc có CSS đi cùng release, ảnh đại diện đã xử lý và được duyệt công khai, cùng ghi chú riêng do hệ thống tạo. Đầu ra: bảng ba dòng với nguồn tạo, nơi lưu, URL hoặc định danh, thành phần gửi byte, chính sách cache và thời điểm dọn. Thêm hai câu giải thích vì sao không đặt cả ba vào chung một thư mục public. Với ảnh đại diện, được chọn chính sách URL ổn định hoặc có phiên bản nhưng phải nêu rõ lựa chọn.

### Bài 2. Chọn hợp đồng cache

Đầu vào độc lập: stylesheet có URL gắn hash bất biến, ảnh công khai có URL ổn định cần kiểm tra lại trước mỗi lần dùng, và ghi chú riêng không được lưu cache. Đầu ra: ba giá trị `Cache-Control` phù hợp và một câu giải thích cho từng loại; với ảnh, nêu thêm một validator có thể dùng. Không cần tự tạo giá trị hash hoặc giá trị validator.

### Bài 3. Đọc nhánh quyền và vòng đời file handle

Đầu vào: fixture nhỏ của A với UUID do máy chủ sinh; xét độc lập bốn trạng thái: A đăng nhập và fixture sẵn sàng; B đăng nhập với cùng fixture trong kiểm thử quyền được phép; A đăng nhập nhưng `ready=False`; A đăng nhập, metadata sẵn sàng nhưng byte fixture đã thiếu. Đầu ra: bảng bốn dòng gồm kết quả HTTP, có mở file hay không, có gửi byte tài liệu hay không. Nêu ai đóng file handle khi tạo response thành công và khi có exception sau khi mở. Chỉ truy vết mã, không thực thi các ca này.

### Bài 4. Thiết kế phát hành, restart và thu hồi

Đầu vào: dịch vụ có ba replica, static release 42 vẫn được HTML cũ tham chiếu; chuẩn bị release 43, có khả năng rollback, còn ghi chú riêng cần tồn tại qua restart. Đầu ra: kế hoạch tối đa sáu bước bao gồm nơi giữ metadata và byte dùng chung, thứ tự xuất bản static/HTML, điều kiện giữ và dọn static cũ, thu hồi quyền ghi chú và xử lý lượt tải đang diễn ra. Giải thích giới hạn thu hồi với bản sao đã tải và lý do không đặt việc dọn duy nhất trong callback của worker web.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Một phương án nhất quán:

| Tài nguyên | Nguồn và nơi lưu | URL hoặc định danh | Thành phần gửi byte | Cache | Dọn |
|---|---|---|---|---|---|
| CSS | Bước build; artifact static theo release | URL gắn phiên bản nội dung | Web server hoặc CDN | Dài, `immutable` nếu URL thật sự bất biến | Khi hết thời gian giữ release và không còn tham chiếu cần hỗ trợ |
| Ảnh đại diện công khai | Tác vụ xử lý; vùng media đã duyệt | Chọn URL có phiên bản cho mỗi bản ảnh | Máy chủ media hoặc storage công khai | Có thể cache dài cho từng URL bất biến đã chọn | Theo vòng đời dữ liệu ảnh, có tính đến cache còn hiệu lực |
| Ghi chú riêng | Ứng dụng tạo; kho riêng bền vững | UUID trong metadata có chủ sở hữu | View đã xét quyền hoặc cơ chế chuyển giao được bảo vệ | `private, no-store` | Sau thu hồi/hết hạn và theo chính sách lượt đọc đang diễn ra |

CSS theo vòng đời phát hành; media theo vòng đời dữ liệu, nên không dọn chúng bằng cùng một quy tắc. Ghi chú không thể ở public vì đường phân phối đó không có quyết định quyền theo người đọc; `attachment` không thay đổi điều này.

**Bài 2.** Stylesheet: `public, max-age=31536000, immutable` vì URL đã gắn với byte bất biến. Ảnh URL ổn định: `public, no-cache`, kèm `ETag` hoặc `Last-Modified` do tầng phục vụ quản lý, vì cache được lưu nhưng phải xác nhận lại trước khi dùng. Ghi chú: `private, no-store`, vì không muốn shared cache hoặc cache trình duyệt lưu phản hồi riêng. `no-cache` không thay được `no-store`; các chỉ thị cache cũng không thu hồi bản sao đã lưu trước đó.

**Bài 3.** Đối chiếu theo thứ tự truy vấn rồi mới mở tệp:

| Trạng thái | HTTP | Mở file | Gửi byte tài liệu |
|---|---|---|---|
| A, sẵn sàng, byte hợp lệ | `200` | Có, thành công | Có với GET hoàn tất |
| B với fixture thuộc A | `404` | Không | Không |
| A, `ready=False` | `404` | Không | Không |
| A, metadata hợp lệ nhưng thiếu byte | `404` | Có thử mở, không nhận được handle | Không |

Sau khi bàn giao thành công, `FileResponse` chịu trách nhiệm đóng khi response kết thúc. Nếu exception xảy ra sau khi đã mở nhưng trước khi bàn giao, khối `except` đóng handle. Ranh giới này tránh cả đóng sớm lẫn bỏ quên tài nguyên.

**Bài 4.** Có thể dùng sáu bước:

1. Đặt metadata/quyền trong database dùng chung; giữ ghi chú trong volume bền vững dùng chung hoặc object storage phù hợp. RAM và ổ tạm từng replica không đáp ứng việc đổi worker.
2. Build và duyệt artifact static 43, xuất bản byte mới trước HTML mới; không thay nội dung tại URL được cam kết bất biến.
3. Triển khai HTML/mã cùng manifest 43, giữ artifact 42 để HTML cũ và rollback vẫn hoạt động.
4. Khi rollback, dùng mã, manifest và static tương ứng; chỉ dọn 42 khi hết điều kiện giữ lại đã định, không chỉ vì đã có 43. Nếu dọn sớm, CSS hoặc ảnh mà HTML cũ tham chiếu có thể không tải được.
5. Thu hồi bằng metadata để ngừng cấp lượt đọc mới; tính riêng hiệu lực của quyền tải ngắn hạn đã cấp. Không thể lấy lại bản sao người nhận đã tải.
6. Cho lượt tải đang phục vụ ngân sách graceful shutdown; dùng tác vụ dọn retry được và quan sát kết quả. Callback trong worker có thể không chạy khi process dừng đột ngột, nên không phải cơ chế dọn duy nhất.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một ảnh vừa có thể là media vừa được trả dưới dạng download?
2. UUID do máy chủ sinh giải quyết việc chọn tên lưu trữ nhưng còn thiếu quyết định gì để bảo vệ tài liệu?
3. Tại sao thời điểm view trả về chưa phải thời điểm có thể tùy tiện đóng file handle?
4. Với HEAD cho tài liệu riêng, phần nào phải giống kiểm tra GET và phần nào không được có trên đường truyền?
5. `private`, `no-cache` và `no-store` khác nhau ở quyết định lưu và dùng lại như thế nào?
6. Đổi một view sang `async def` có tự biến API tệp đồng bộ thành bất đồng bộ không? Hệ quả cần lưu ý với Django 5.2 là gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Media** mô tả nguồn và vòng đời dữ liệu; **download** mô tả cách trả nội dung. Vì hai trục phân loại khác nhau, một ảnh do người dùng tạo vẫn có thể được tải bằng attachment.
2. Còn thiếu **xác thực và kiểm tra quyền theo metadata**. UUID không biết người đang yêu cầu có sở hữu tài liệu hay tài liệu đã sẵn sàng hay chưa; view phải xét các điều kiện đó trước khi đọc.
3. Response streaming được tầng phục vụ tiêu thụ sau khi view trả về. File phải còn mở cho giai đoạn này; chỉ đóng theo hợp đồng response hoặc trong nhánh chưa bàn giao thành công.
4. HEAD vẫn phải xác thực, xét chủ sở hữu và trạng thái như GET, vì header cũng thuộc hợp đồng tài nguyên riêng. Trên đường truyền không có thân phản hồi, dù header có thể mô tả độ dài biểu diễn GET.
5. `private` cấm shared cache lưu nhưng không tự cấm cache riêng; `no-cache` cho phép lưu nhưng yêu cầu xác nhận lại; `no-store` yêu cầu không lưu. Do đó chọn chỉ thị dựa vào mục tiêu, không coi ba tên là đồng nghĩa.
6. **Không.** API tệp của Python vẫn đồng bộ; Django 5.2 lưu ý tệp phải được tiêu thụ hết để phục vụ qua ASGI. Cần đánh giá I/O và thành phần gửi byte phù hợp thay vì suy rằng chữ `async` tự giải quyết tải lớn.

</details>

## 9. Những quyết định cần chốt trước khi phát hành

| Câu hỏi | Điều cần có trong thiết kế |
|---|---|
| Tài nguyên nào thực sự công khai? | Phân loại rõ, không suy theo đuôi tệp hoặc độ khó đoán URL |
| Ai được phép chọn vị trí lưu trữ? | Cấu hình và metadata tin cậy; client chỉ dùng định danh |
| Khi nào được coi là sẵn sàng? | Byte hoàn chỉnh trước khi công bố metadata cho đọc |
| Cache có lưu tài liệu riêng không? | Chính sách cả ứng dụng, proxy và CDN phải nhất quán |
| Sau restart còn dữ liệu không? | Kho bền vững và metadata dùng chung phù hợp |
| Khi tải lỗi ai đóng tệp? | Hợp đồng rõ giữa view, response và tầng phục vụ |
| Hết hạn thì ai dọn? | Tác vụ retry được, có xử lý dữ liệu mồ côi và lượt đọc đang diễn ra |

Một tính năng phục vụ tệp đáng tin cậy giữ được ba điều cùng lúc: **đúng byte, đúng người, đúng vòng đời**. Static gắn với phát hành; media gắn với dữ liệu vận hành; tải xuống gắn với hợp đồng HTTP và quyền của người nhận. Tối ưu phần truyền chỉ có ý nghĩa khi ba điều đó vẫn được bảo toàn.

## Checklist trước khi xuất bản

- [ ] Phân loại từng tài nguyên theo nguồn gốc, tính công khai và vòng đời; kho public chỉ chứa nội dung đã duyệt.
- [ ] Xác nhận root lưu trữ do vận hành kiểm soát, tách khỏi public; client chỉ dùng định danh máy chủ sinh.
- [ ] Rà truy vấn tải riêng có cả chủ sở hữu và trạng thái sẵn sàng trước mọi thao tác mở tệp.
- [ ] Đối chiếu luồng ghi: byte hoàn chỉnh và luồng đã đóng trước khi công bố `ready`; có xử lý lỗi một phần.
- [ ] Đối chiếu hợp đồng tên tải, MIME, kích thước byte và GET/HEAD; không tự hứa hỗ trợ range khi stack chưa cung cấp.
- [ ] Kiểm tra đặc tả ca chủ sở hữu tải thành công và các ca từ chối thông thường, chưa sẵn sàng, thiếu fixture đều không gửi nhầm byte.
- [ ] Xác định bên đóng file handle ở nhánh thành công và exception; không đóng sớm trước khi response tiêu thụ xong.
- [ ] Chốt cache riêng cả tại ứng dụng và proxy/CDN, gồm phản hồi lỗi; chỉ dùng cache bất biến với URL bất biến.
- [ ] Giữ mã, manifest và static tương ứng cho rollback; metadata và media cần tồn tại qua restart và được backup/restore nhất quán.
- [ ] Có ngân sách graceful shutdown, giới hạn tài nguyên, chỉ số quan sát và tác vụ dọn retry được; log không chứa nội dung riêng hay quyền tải.

## Tài liệu tham khảo

- [Django 5.2: How to deploy static files](https://docs.djangoproject.com/en/5.2/howto/static-files/deployment/): Tra quy trình thu gom static, `STATIC_ROOT` và chuyển artifact tới máy chủ static hoặc storage/CDN.
- [Django 5.2: FileResponse objects](https://docs.djangoproject.com/en/5.2/ref/request-response/#fileresponse-objects): Tra hợp đồng file handle, header do response thiết lập và giới hạn khi phục vụ qua ASGI.
- [Django 5.2: View decorators](https://docs.djangoproject.com/en/5.2/topics/http/decorators/): Tra `require_safe`, hành vi HEAD và chính sách header của `never_cache`.
- [RFC 9111: HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Tra các chỉ thị cache, nhất là sự khác biệt giữa `private`, `no-cache` và `no-store`.
- [RFC 6266: Content-Disposition in HTTP](https://www.rfc-editor.org/rfc/rfc6266.html): Tra `attachment`, tên tải xuống và cách biểu diễn tên quốc tế trong header.
