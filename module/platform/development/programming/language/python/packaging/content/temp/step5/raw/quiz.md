Trong pyproject.toml, tên và phiên bản phân phối chuẩn nên đặt ở bảng nào?
A. Bảng [project] của metadata phân phối.
B. Bảng [build-system] của metadata build.
C. Bảng [tool.pip] của cấu hình installer.
D. Bảng [dependency-groups] của toolchain.
Đáp án đúng: A

Frontend build đọc tên backend build từ trường nào trong pyproject.toml?
A. Trường project.build-backend.
B. Trường project.scripts.build-backend.
C. Trường project.urls.build-backend.
D. Trường build-system.build-backend.
Đáp án đúng: D

Một backend cần công cụ khi tạo wheel, nhóm requirement nào dùng cho build?
A. Nhóm project.dependencies cho runtime.
B. Nhóm project.optional-dependencies cho extras.
C. Nhóm project.scripts cho CLI commands.
D. Nhóm build-system.requires cho backend.
Đáp án đúng: D

Dự án muốn ràng buộc phiên bản Python tối thiểu để pip kiểm tra, trường nào?
A. Trường project.requires-python.
B. Trường project.readme của metadata.
C. Trường project.keywords của metadata.
D. Trường project.urls của metadata.
Đáp án đúng: A

Một backend tự tính version từ Git tag; metadata cần thể hiện trường nào là động?
A. Đánh dấu version trong project.keywords.
B. Đánh dấu version trong project.urls.
C. Đánh dấu version trong project.scripts.
D. Đánh dấu version trong project.dynamic.
Đáp án đúng: D

Một project muốn chỉ định README.md làm mô tả dài cho index, trường nào?
A. Dùng project.scripts với tên file README.md.
B. Dùng project.readme với tên file README.md.
C. Dùng project.urls với tên file README.md.
D. Dùng project.keywords với file README.md.
Đáp án đúng: B

Bảng tool.setuptools trong pyproject.toml có vai trò nào?
A. Cấu hình dành riêng cho backend setuptools.
B. Metadata bắt buộc của mọi backend theo PEP 621.
C. Cấu hình cú pháp import của Python runtime.
D. Metadata của bộ giải dependency trong pip.
Đáp án đúng: A

Một dự án ghi hỗ trợ Python 3.10 trên README nhưng quên metadata; cần thêm gì?
A. Ràng buộc requires-python cho installer.
B. Một URL chứa chuỗi version tối thiểu.
C. Một console script tên python-version.
D. Một dependency bắt buộc là interpreter.
Đáp án đúng: A

Một maintainer khai báo version tĩnh và muốn chuyển sang dynamic, nên làm gì?
A. Giữ cả hai trường version để dự phòng.
B. Thống nhất một nguồn version trong backend.
C. Chỉ thêm classifier cho mọi phiên bản.
D. Chỉ đổi homepage URL trong metadata.
Đáp án đúng: B

Dependency chỉ cần trên Python thấp hơn một mốc, marker nào thích hợp?
A. Dùng project.urls làm điều kiện interpreter.
B. Dùng marker python_version của requirement.
C. Dùng project.readme làm điều kiện interpreter.
D. Dùng project.scripts làm điều kiện interpreter.
Đáp án đúng: B

Một library pin mọi transitive dependency vào exact version, khó khăn gì cho consumer?
A. Luôn làm mọi ứng dụng cài dễ dàng hơn.
B. Luôn bảo đảm phiên bản không bị thay đổi.
C. Luôn cho phép cài offline mà không tải.
D. Dễ gây xung đột giải phụ thuộc với ứng dụng.
Đáp án đúng: D

Nên phân biệt yêu cầu khóa phụ thuộc của ứng dụng và của thư viện ra sao?
A. Ứng dụng lock; thư viện nêu khoảng tương thích.
B. Thư viện lock; ứng dụng bỏ mọi requirements.
C. Cả hai bỏ toàn bộ metadata dependencies.
D. Chỉ lưu constraints trong file README.
Đáp án đúng: A

Khi cài package thường không chọn extra docs, các deps docs được xử lý ra sao?
A. Luôn cài vì metadata có khai báo extra.
B. Luôn thay deps runtime bằng deps docs.
C. Luôn trở thành build dependencies của gói.
D. Không cài trừ khi extra docs được yêu cầu.
Đáp án đúng: D

Một requirement extra có marker platform, installer quyết định ra sao?
A. Bỏ qua marker khi có một extra được chọn.
B. Chỉ xét tên wheel mà bỏ metadata extra.
C. Luôn cài toàn bộ requirements của mọi extra.
D. Xét extra được chọn và điều kiện marker.
Đáp án đúng: D

Một package lỡ đưa pytest vào runtime deps, bất tiện nào?
A. Consumer phải tải một gói chỉ dùng để test.
B. Pip sẽ từ chối mọi wheel chứa pytest.
C. Backend tự đổi pytest thành package data.
D. Installer tự xóa pytest sau khi cài.
Đáp án đúng: A

Một app có A yêu cầu B<2 còn C yêu cầu B>=3, kết luận nào đúng?
A. Resolver luôn chọn B mới nhất và tiếp tục.
B. Resolver luôn chọn B cũ nhất và tiếp tục.
C. Không có version B đồng thời đáp ứng cả hai.
D. Pip chạy hai bản B trong một interpreter.
Đáp án đúng: C

Một package quên khai dependency nhưng dev tests pass vì venv đã có sẵn, nên thử gì?
A. Cài artifact vào venv sạch rồi chạy smoke test.
B. Chạy linter lại trong chính môi trường dev.
C. Chạy unit test thêm một lần trên source.
D. Chỉ xem setup.py trong source package.
Đáp án đúng: A

Một package dùng dependency từ Git URL làm runtime requirement, kiểm tra gì trước public release?
A. Màu của terminal khi pip clone Git source.
B. Khả năng cài và chính sách index của consumers.
C. Số nhánh local của maintainer đang có.
D. Ngày tạo tag đầu tiên của repository.
Đáp án đúng: B

Muốn giảm tình trạng import code chưa được cài khi chạy test ở repo, cách layout nào?
A. Đặt package dưới dist và cấu hình discovery.
B. Đặt package dưới build và cấu hình discovery.
C. Đặt package dưới .venv và cấu hình discovery.
D. Đặt package dưới src và cấu hình discovery.
Đáp án đúng: D

Một package thiếu submodule trong wheel dù source có đủ, điều gì cần kiểm?
A. Tên maintainers được ghi trên index.
B. Chiều dài project.description của gói.
C. Package discovery và file inclusion ở build.
D. Số lượng dependencies trong docs environment.
Đáp án đúng: C

Một thư viện dùng file cấu hình JSON bên trong package, điều gì quan trọng sau build?
A. Resource chỉ cần có trong Git working tree.
B. Resource được đóng vào wheel cho runtime.
C. Resource chỉ cần có trên docs hosting.
D. Resource chỉ cần xuất hiện trong unit tests.
Đáp án đúng: B

Một test import từ repository chạy ổn nhưng wheel cài mới ImportError, thử nghiệm nào?
A. Chỉ gọi pip install -e . trong repo.
B. Chỉ chạy pytest tại working directory cũ.
C. Chỉ đổi PYTHONPATH về root của source.
D. Cài wheel trong môi trường mới ngoài repo.
Đáp án đúng: D

Để biết Python đang import module từ source hay site-packages, xem gì?
A. Giá trị __doc__ của module trong interpreter.
B. Giá trị __file__ của module trong interpreter.
C. Giá trị __name__ của module trong interpreter.
D. Giá trị __all__ của module trong interpreter.
Đáp án đúng: B

Một template loader dựa vào đường dẫn tuyệt đối lúc build, consumer có nguy cơ gì?
A. Wheel sẽ tự tạo lại mọi folder trong repo.
B. Pip sẽ giữ nguyên working directory của CI.
C. Đường dẫn đó không còn tồn tại khi cài.
D. Interpreter tự nhận đường dẫn source qua PyPI.
Đáp án đúng: C

Một sdist chứa dữ liệu đầy đủ nhưng wheel tạo từ đó thiếu file, bước điều tra nào?
A. So file lists giữa sdist và wheel artifacts.
B. Chỉ so số test chạy trước và sau git pull.
C. Chỉ so author-email của hai metadata files.
D. Chỉ so tên Python interpreter với pip phiên bản.
Đáp án đúng: A

Một package có thư mục test bên trong wheel mà không mong muốn, cách khắc phục gì?
A. Đổi tên package trên PyPI mà không build.
B. Sửa discovery và kiểm tra nội dung wheel.
C. Chỉ thay hình logo trong README.
D. Chỉ ẩn tests khỏi giao diện GitHub.
Đáp án đúng: B

Lệnh nào tạo wheel dùng frontend python-build trên dự án pyproject.toml?
A. Chạy python -m twine check --wheel.
B. Chạy python -m build --wheel.
C. Chạy python -m pytest --wheel.
D. Chạy python -m pip check --wheel.
Đáp án đúng: B

Lệnh nào tạo sdist qua frontend python-build khi cần kiểm tra source artifact?
A. Chạy python -m pytest --sdist.
B. Chạy python -m pip list --sdist.
C. Chạy python -m twine check --sdist.
D. Chạy python -m build --sdist.
Đáp án đúng: D

Editable install theo PEP 660 cần backend hỗ trợ điều gì?
A. Tự động loại tất cả metadata runtime.
B. Các hook cần cho bản dựng editable.
C. Luôn copy toàn bộ source như wheel thường.
D. Tự sinh mọi data files bị thiếu.
Đáp án đúng: B

Một editable install pass nhưng wheel import thiếu module, cần kiểm tra gì?
A. Khác biệt màu log của bộ test ở hai lần.
B. Khác biệt ngày phát hành của branch CI.
C. Khác biệt tên author trong README file.
D. Khác biệt package discovery và packaged files.
Đáp án đúng: D

Muốn kiểm thử tính hoàn chỉnh của sdist, thao tác nào thích hợp?
A. Chạy editable install ở source repo.
B. Dựng wheel từ sdist ở môi trường sạch.
C. Chỉ chạy lint khi build xong từ repo.
D. Chỉ nhìn danh sách files trong .gitignore.
Đáp án đúng: B

Một backend mới không hiểu tool-specific config của backend cũ, kết luận nào?
A. Pip tự chuyển mọi tool setting khi build.
B. Python runtime tự bổ sung backend cũ.
C. Cần chuyển cấu hình theo backend đích.
D. Chỉ project.name quyết định build process.
Đáp án đúng: C

Một wheel binary xây cho Linux cần phục vụ Windows; cách nào hợp lệ?
A. Chỉ đổi tên filename tag từ Linux.
B. Chỉ sửa classifier Windows trong README.
C. Build artifact tương thích platform Windows.
D. Chỉ đổi extension .whl sang .zip.
Đáp án đúng: C

Muốn xuất wheel pure Python nhiều platform, kiểm tra nội dung gì?
A. Không phụ thuộc native ABI hay platform.
B. Chỉ cần một file README trong package.
C. Chỉ cần một author trong project metadata.
D. Chỉ cần một phiên bản pip ở máy build.
Đáp án đúng: A

Backend lấy version từ Git nhưng CI checkout thiếu tags, cần kiểm tra gì?
A. Màu theme của terminal trong pipeline CI.
B. Số file test tại checkout của source tree.
C. Nguồn SCM data mà backend dùng để định version.
D. Mô tả URL của site tài liệu project.
Đáp án đúng: C

Phân biệt vai trò wheel và sdist theo cách nào là đúng?
A. Wheel để cài; sdist để build từ nguồn.
B. Wheel để build nguồn; sdist để cài binary.
C. Wheel chỉ cho test; sdist chỉ cho docs.
D. Wheel là cache pip; sdist là môi trường.
Đáp án đúng: A

Thư mục .dist-info của wheel thường mang loại thông tin nào?
A. Source của tất cả transitive dependencies.
B. Cache HTTP tải từ package index.
C. Metadata gói và thông tin phân phối.
D. Access token của người đóng gói.
Đáp án đúng: C

Để đọc Requires-Dist trong wheel, nên kiểm tra file nào?
A. File RECORD trong thư mục .dist-info.
B. File WHEEL để đọc Requires-Dist.
C. File METADATA trong thư mục .dist-info.
D. File entry_points.txt để đọc Requires-Dist.
Đáp án đúng: C

File nào lưu bản kê các file cùng hash trong wheel format?
A. File METADATA trong thư mục .dist-info.
B. File RECORD trong thư mục .dist-info.
C. File top_level.txt trong thư mục .dist-info.
D. File pyproject.toml nằm trong wheel.
Đáp án đúng: B

Một wheel tag không tương thích với môi trường máy đích, pip nên quyết định gì?
A. Cài wheel như pure Python bất kể tag.
B. Tự đổi filename tag rồi chạy binary.
C. Không chọn wheel đó làm bản cài hợp lệ.
D. Tự dịch binary sang instruction set mới.
Đáp án đúng: C

Một wheel native cho Linux và ABI cụ thể có thể cài thẳng trên macOS không?
A. Không, cần wheel compatible với macOS.
B. Có, pip tự chuyển Linux ABI sang macOS.
C. Có, nếu cùng một Python minor version.
D. Có, vì wheel luôn platform independent.
Đáp án đúng: A

Vì sao sdist không nhất thiết giống nguyên một Git checkout?
A. Sdist tự động chứa mọi file trong .git.
B. Sdist luôn sao nguyên repo lên PyPI.
C. Sdist luôn là bản wheel chưa giải nén.
D. Backend có quy tắc chọn file archive nguồn.
Đáp án đúng: D

Sdist và wheel cùng version nhưng metadata khác nhau, cần làm gì?
A. Chỉ sửa README trên trang dự án.
B. Đối chiếu metadata và quy trình build.
C. Chỉ tăng timeout khi tải wheel.
D. Chỉ đổi tên các test cases trong CI.
Đáp án đúng: B

Tại sao cần cài thử wheel sau build thay vì chỉ chạy tests tại repo?
A. Nội dung cài có thể khác cây source.
B. Wheel luôn bao gồm tất cả file ở repo.
C. Test chạy tại repo luôn thử wheel trước.
D. Pip tự sửa mọi import thiếu sau khi cài.
Đáp án đúng: A

Một entry point chỉ đến pkg.cli:main, điều kiện nào cần được kiểm thử?
A. README chứa đúng tên pkg.cli:main.
B. Git checkout có tên branch main.
C. pkg.cli import được và main là callable.
D. Metadata package dùng classifier Python.
Đáp án đúng: C

API nào liệt kê entry points của các distribution đã cài?
A. Dùng importlib.resources.open_binary.
B. Dùng importlib.util.find_spec theo group.
C. Dùng importlib.import_module cho group.
D. Dùng importlib.metadata.entry_points.
Đáp án đúng: D

Host chỉ muốn đọc tên plugin trước, hành động nào có thể trì hoãn?
A. Trì hoãn ep.name cho đến khi plugin chạy.
B. Trì hoãn metadata version đến khi import.
C. Trì hoãn ep.load để chưa import plugin.
D. Trì hoãn lọc theo group cho đến lúc load.
Đáp án đúng: C

Hai distributions đăng ký tên entry point trùng nhau, host cần có gì?
A. Chính sách resolve trùng tên rõ ràng.
B. Chọn plugin đầu tiên theo thứ tự bất kỳ.
C. Tin index cấm mọi entry point trùng.
D. Tự sửa metadata plugin ngay ở runtime.
Đáp án đúng: A

Một plugin load thất bại do ImportError, host muốn tiếp tục khám phá plugin khác; nên làm gì?
A. Bắt mọi exception rồi luôn đánh dấu thành công.
B. Import tất cả plugin ngay khi import host.
C. Xóa entry point khỏi wheel của bên thứ ba.
D. Tách discovery metadata khỏi việc load code.
Đáp án đúng: D

Đổi tên group entry point của API plugin public là thay đổi loại nào?
A. Chỉ là thay đổi project author email.
B. Chỉ là đổi tên file dữ liệu source.
C. Chỉ là đổi tên script trong CI pipeline.
D. Có thể là breaking change cho tích hợp.
Đáp án đúng: D

Vì sao không nên tự động load mọi entry point chưa tin cậy ngay khi startup?
A. Việc import plugin có thể thực thi code.
B. Entry points luôn chạy trong sandbox pip.
C. Entry points luôn có chữ ký cryptographic.
D. Metadata luôn chặn mọi import side effects.
Đáp án đúng: A

Gói khai báo CLI trong pyproject nhưng wheel không tạo command, việc đầu tiên nào?
A. Chỉ kiểm tra README trên source repo.
B. Kiểm tra metadata của wheel đã build.
C. Chỉ kiểm tra số download của package.
D. Chỉ kiểm tra tên branch tạo bản phát hành.
Đáp án đúng: B

Một package có inline type hints và muốn type checker nhận diện là typed, đóng gói gì?
A. Marker pyproject.typed tại repository root.
B. Marker types.lock ở distribution root.
C. Marker py.typed trong package được cài.
D. Marker typing.pth ở thư mục scripts.
Đáp án đúng: C

Một stub-only distribution thường cung cấp chữ ký bằng tệp nào?
A. Dùng file .pyi mô tả giao diện hàm.
B. Dùng file .pyc mô tả giao diện hàm.
C. Dùng file .whl mô tả giao diện hàm.
D. Dùng file .lock mô tả giao diện hàm.
Đáp án đúng: A

Một thư viện đổi parameter typing từ Iterable sang Sequence; client nào có thể fail static check?
A. Client chỉ import thư viện mà không gọi.
B. Client truyền generator dùng một lần.
C. Client chỉ tải wheel nhưng không cài.
D. Client chỉ đọc trang package metadata.
Đáp án đúng: B

Khi một package public dùng typing.Protocol, thứ gì cần được phân phối đầy đủ?
A. Annotations và các tên kiểu import được.
B. Console scripts cho từng protocol method.
C. README tạo type checker khi import.
D. Metadata author của từng runtime class.
Đáp án đúng: A

Một thư viện thu hẹp generic bound ở bản mới, test compatibility nào phù hợp?
A. Kiểm tra các consumer calls có type hints.
B. Chỉ kiểm tra tên tác giả trong wheel METADATA.
C. Chỉ kiểm tra kích thước file sdist trên PyPI.
D. Chỉ kiểm tra ngày upload artifact vào index.
Đáp án đúng: A

Đã thêm py.typed ở source nhưng muốn xác minh đóng gói đúng, nên xem gì?
A. Marker nằm trong folder .git của repo.
B. Marker nằm trong venv của người build.
C. Marker nằm trong cache download của pip.
D. Marker nằm trong package của wheel đã cài.
Đáp án đúng: D

Annotations tồn tại trong thư viện nhưng tham số sai kiểu vẫn chạy, vì sao?
A. Python tự disable exceptions khi có hints.
B. Wheel build tự bỏ qua validation script.
C. Pip cài kiểu mà không nạp module runtime.
D. Type hints không tự validate ở runtime.
Đáp án đúng: D

Để phát hiện dependencies đã khai mâu thuẫn sau khi pip install, lệnh nào?
A. Chạy twine check trong môi trường cài.
B. Chạy python -m build trong môi trường.
C. Chạy pip check trong môi trường cài.
D. Chạy git status trong môi trường cài.
Đáp án đúng: C

Thư viện công bố hỗ trợ nhiều Python versions, CI nên test theo gì?
A. Chỉ Python mới nhất trên laptop build.
B. Chỉ phiên bản pip ở máy maintainer.
C. Ma trận interpreters được hỗ trợ công khai.
D. Chỉ phiên bản Git của default branch.
Đáp án đúng: C

Thư viện có native extensions cho Windows và Linux, test cần mở rộng gì?
A. Chỉ tạo một wheel trên Linux rồi đổi tên.
B. Cài và chạy wheel trên mỗi platform.
C. Chỉ gắn Windows classifier trong docs.
D. Chỉ chạy pure Python tests ở Linux.
Đáp án đúng: B

Một public import path đổi trong bản mới, consumer cần kiểm tra gì?
A. Chỉ metadata project.authors của wheel.
B. Tính tương thích và alias import cũ.
C. Chỉ thời gian build của backend hiện tại.
D. Chỉ số file package data không sử dụng.
Đáp án đúng: B

Pip đã cài bản mới nhưng app import code cũ, nên xác minh điểm nào?
A. Interpreter, venv và module.__file__.
B. Chỉ tên branch đang checkout trong Git.
C. Chỉ README chứa ngày release mới.
D. Chỉ logo trên trang thông tin thư viện.
Đáp án đúng: A

Một optional extra có driver DB nhưng test CI chỉ cài core, cần gì?
A. Bỏ extra ra khỏi metadata runtime.
B. Đưa extra vào build-system.requires.
C. Cài extra và chạy integration tương ứng.
D. Chỉ thử import package core nhiều lần.
Đáp án đúng: C

API typing thay đổi nhưng runtime unit tests vẫn pass, cần kiểm tra gì?
A. Chỉ README rendering của package index.
B. Chỉ thông tin tên tác giả trong METADATA.
C. Chỉ kích thước wheel mới trong folder dist.
D. Static checker trên representative consumers.
Đáp án đúng: D

Một maintainer muốn kiểm chứng sdist đủ build, test nào thích hợp?
A. Build wheel từ sdist trong môi trường sạch.
B. Chỉ chạy editable install trong repo.
C. Chỉ kiểm tra số commits trong Git.
D. Chỉ đọc file .gitignore trước publish.
Đáp án đúng: A

Release candidate cần test trên ứng dụng thực đang dùng API, phương án nào?
A. Chỉ tăng version của build backend.
B. Chỉ kiểm tra project.keywords ở metadata.
C. Chạy consumer regression với bản nâng cấp.
D. Chỉ xem changelog mà không chạy code.
Đáp án đúng: C

Muốn thử upload artifacts trước khi phát hành trên PyPI chính, kho nào?
A. Pip cache là kho thử quy trình phát hành.
B. Site-packages là kho thử quy trình upload.
C. TestPyPI là kho thử quy trình phát hành.
D. __pycache__ là kho thử quy trình upload.
Đáp án đúng: C

Muốn kiểm tra README metadata trong wheel/sdist trước upload, công cụ nào?
A. Dùng pip check với các artifacts.
B. Dùng twine check với các artifacts.
C. Dùng pytest check với các artifacts.
D. Dùng compileall check với artifacts.
Đáp án đúng: B

Nếu phải dùng upload token cho project, nguyên tắc nào an toàn?
A. Scope hẹp và lưu qua secret manager.
B. Scope tài khoản rộng và ghi trong source.
C. Dùng token chung đăng trên issue public.
D. Gắn token vào wheel package data.
Đáp án đúng: A

Một maintainer phát hiện bug sau upload và muốn thay wheel cùng filename, nên làm gì?
A. Tăng phiên bản để tạo artifact mới.
B. Ghi đè wheel cũ trên PyPI bằng bytes khác.
C. Sửa trực tiếp wheel trên máy consumer.
D. Xóa trường version khỏi wheel METADATA.
Đáp án đúng: A

Muốn chắc rằng artifact QA là artifact upload, biện pháp nào?
A. Rebuild sau QA mà không cần kiểm hash.
B. Giữ filename nhưng có thể đổi nội dung.
C. Promote đúng file và xác minh hash.
D. Chỉ kiểm tra jobs CI đã kết thúc.
Đáp án đúng: C

Khi trộn index TestPyPI và PyPI để giải dependency, rủi ro nào nổi bật?
A. Pip luôn biết nguồn package tin cậy nhất.
B. TestPyPI luôn chứa mọi dependency PyPI.
C. Có thể chọn nhầm distribution từ index.
D. Wheel luôn ghi rõ index đáng tin nhất.
Đáp án đúng: C

Một version bị yanked trên PyPI, cơ chế này giúp gì?
A. Tự gỡ bản đã cài trên mọi máy.
B. Tự chuyển mọi client sang bản mới.
C. Tự ghi đè file wheel cũ trên index.
D. Hạn chế việc chọn bản đó trong resolver.
Đáp án đúng: D

Một release muốn có cả sdist và wheel, đường kiểm tra nào hợp lý?
A. Upload trước rồi chỉ chờ user báo lỗi.
B. Chỉ kiểm tra source chứ không build wheel.
C. Build, inspect, install-test rồi upload.
D. Chỉ kiểm tra tên file mà không cài.
Đáp án đúng: C

Một doanh nghiệp cần trace nguồn artifacts phát hành, thông tin gì có ích?
A. Chỉ screenshot của pipeline ở bước cuối.
B. Chỉ timestamp viết trong README file.
C. Liên kết hash artifact với CI build được duyệt.
D. Chỉ tên repository của tác giả thư viện.
Đáp án đúng: C

Một thư viện chỉ dùng trong tổ chức cần phân phối kín, nên chọn gì?
A. Đăng lên PyPI công khai với tên khó đoán.
B. Kho Python nội bộ có quyền truy cập rõ.
C. Đăng lên TestPyPI rồi chia token chung.
D. Lưu trong pip cache toàn hệ thống.
Đáp án đúng: B

Token upload index riêng còn trên laptop đã bị bàn giao, bước nào?
A. Giữ token cũ cho tất cả maintainers.
B. Đưa token vào source để dễ tìm lại.
C. Thu hồi token cũ và cấp quyền mới tối thiểu.
D. Gắn token vào metadata của wheel.
Đáp án đúng: C

Một mirror nội bộ có fallback ra public index không chủ đích, điểm cần audit nào?
A. Chỉ thông tin project.authors metadata.
B. Cấu hình index, extra-index và policy.
C. Chỉ nội dung file .gitignore của source.
D. Chỉ tên branch của pipeline release.
Đáp án đúng: B

Một hệ thống deploy offline chỉ dùng wheelhouse, test nào đúng?
A. Cài offline với đủ wheels và dependencies.
B. Chỉ cài editable trong source repository.
C. Chỉ import trên máy dev đã có venv.
D. Chỉ xem project.classifiers trên index.
Đáp án đúng: A

Kho riêng cho phép quá nhiều tài khoản upload, rủi ro chính nào?
A. Pip luôn bảo đảm package không bị thay.
B. Có thể đưa artifact không tin cậy vào kho.
C. Python tự chứng thực mỗi bản cài.
D. Wheel luôn có signature từ maintainer.
Đáp án đúng: B

Một package cần cả dependencies private và public, chính sách nào cần xác định?
A. Luôn bật extra-index mà không kiểm soát tên.
B. Luôn cho phép mọi URL trong metadata.
C. Chỉ dựa vào bản cài từ venv dev.
D. Nguồn cung ứng được phép cho từng dependency.
Đáp án đúng: D

Một release private không cài được ở Python cũ, metadata nào cần kiểm tra?
A. Requires-Python và ma trận interpreter hỗ trợ.
B. Project.urls và email người bảo trì thư viện.
C. Số lượng file trong package __pycache__.
D. Tên branch tạo artifact trên hệ CI.
Đáp án đúng: A

Đổi nhóm entry point plugin công khai có thể ảnh hưởng ai?
A. Chỉ tác giả đọc README sau cài package.
B. Chỉ hệ điều hành của máy build wheel.
C. Chỉ công cụ formatter chạy trước release.
D. Các plugin bên ngoài phụ thuộc tên group cũ.
Đáp án đúng: D

Typing thay đổi gây lỗi CI ở consumer dù runtime vẫn hoạt động, đánh giá nào đúng?
A. Type hints luôn là metadata không quan trọng.
B. Typed API cũng thuộc bề mặt tương thích.
C. Chỉ cần chạy twine check là phát hiện.
D. Chỉ cần tăng build backend version.
Đáp án đúng: B

Thư viện chỉ chạy tests ở một Python version, muốn chuẩn bị phát hành nên làm gì?
A. Chỉ kiểm tra số commit ở default branch.
B. Chỉ kiểm tra README formatting ở PyPI.
C. Chỉ kiểm tra tên file wheel sau build.
D. Kiểm thử ma trận môi trường được công bố.
Đáp án đúng: D

CLI được khai báo trong project.scripts nhưng chỉ test API Python, cần thêm gì?
A. Chỉ chạy linter trên package source files.
B. Smoke test command trong venv cài artifact.
C. Chỉ đổi tên command trong README file.
D. Chỉ xem project.name trong metadata.
Đáp án đúng: B

Chuyển thư viện sang src layout nhưng muốn không phá API public, cần kiểm gì?
A. Số source files bên dưới Git repository.
B. Màu thông báo logs của frontend build.
C. Các import paths của installed distribution.
D. Số lượng dev dependencies trong venv.
Đáp án đúng: C

Một host muốn đổi entry point group mà vẫn hỗ trợ plugin cũ, cách nào?
A. Chỉ sửa package author trên kho nội bộ.
B. Có giai đoạn hỗ trợ group cũ và group mới.
C. Chỉ đổi file sdist mà giữ nguyên API plugin.
D. Xóa group cũ không cảnh báo cho consumers.
Đáp án đúng: B

Khi thay build backend nhưng code runtime không đổi, test nào vẫn quan trọng?
A. Chỉ kiểm tra số source lines thay đổi.
B. Chỉ thay project.description của gói.
C. Chỉ chạy formatter source trong IDE.
D. So artifacts và thử cài qua consumer sạch.
Đáp án đúng: D
