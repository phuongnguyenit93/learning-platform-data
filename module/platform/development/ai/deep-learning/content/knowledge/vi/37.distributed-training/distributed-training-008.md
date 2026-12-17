# Checkpoint phân tán và tiếp tục tác vụ sau lỗi

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao checkpoint trong huấn luyện phân tán phải lưu toàn bộ trạng thái training, không chỉ model weights.
2. Phân biệt checkpoint ở ranh giới epoch, optimizer step và giữa gradient accumulation.
3. Xác định trạng thái cần lưu cho model, optimizer, scheduler, mixed-precision scaler, RNG, sampler và tiến độ dữ liệu.
4. Thiết kế quy trình checkpoint an toàn cho DistributedDataParallel (DDP).
5. Hiểu khác biệt checkpoint giữa DDP, FSDP và các cơ chế sharded/distributed checkpoint.
6. Lưu checkpoint nguyên tử, kiểm tra tính toàn vẹn và khôi phục sau preemption hoặc process failure.
7. Phân biệt resume gần đúng với resume có tính tái lập cao khi DataLoader workers và world size thay đổi.
8. Triển khai các hàm save/load checkpoint bằng PyTorch và torch.distributed.
9. Xây dựng protocol kiểm thử recovery, đo checkpoint overhead và báo cáo giới hạn.

Bài thuộc chương **Huấn luyện phân tán** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Khi huấn luyện trên nhiều GPU hoặc nhiều node, một lỗi tiến trình, node bị preempt hoặc mất kết nối có thể làm gián đoạn toàn bộ job. Checkpoint giúp khôi phục trạng thái huấn luyện từ một điểm đã lưu, giảm lượng compute phải làm lại và hỗ trợ tiếp tục thí nghiệm có thể kiểm tra được.

> **Ý chính:** Một checkpoint để tiếp tục training cần lưu model, optimizer, scheduler, scaler, global step, tiến độ sampler/data và RNG state. Trong DDP, tất cả rank phải đồng thuận về điểm checkpoint; rank-specific RNG/data state cần được giữ riêng. Ghi file qua temporary path rồi atomic replace trên filesystem hỗ trợ rename nguyên tử. DDP replicated state khác với FSDP sharded state; khi world size hoặc data order thay đổi, resume có thể không còn tái lập từng bước dù vẫn tiếp tục được về mặt kỹ thuật.

## 1. Vì sao chỉ lưu model weights là chưa đủ?

Model weights mô tả tham số hiện tại của mạng:

\[
\theta_t.
\]

Nhưng trạng thái training còn gồm nhiều thành phần khác:

- Optimizer state: momentum, moving averages, step counters và các buffers.
- Learning-rate scheduler state: epoch/step hiện tại và lịch learning rate.
- Mixed-precision scaler state: scale hiện tại và trạng thái overflow.
- Progress: epoch, global optimizer step, micro-step và batch position.
- Data state: sampler epoch, cursor, dataset/shard position và data order.
- Random state: Python, NumPy, CPU Torch, CUDA và augmentation randomness.
- Distributed context: world size, rank mapping, shard layout và training configuration.

Ví dụ, Adam duy trì hai moment estimates:

\[
m_t=\beta_1m_{t-1}+(1-\beta_1)g_t,
\]

\[
v_t=\beta_2v_{t-1}+(1-\beta_2)g_t^2.
\]

Nếu chỉ nạp \(\theta_t\) nhưng khởi tạo lại \(m_t,v_t\), optimizer không tiếp tục cùng quỹ đạo cập nhật. Training vẫn chạy được, nhưng đó là khởi động lại optimizer từ weights cũ, không phải resume đầy đủ.

### 1.1. Inference checkpoint và training-resume checkpoint

| Loại | Thành phần thường lưu | Mục tiêu |
|---|---|---|
| Inference/export | Model weights, architecture/config, preprocessing metadata | Nạp model để dự đoán |
| Fine-tuning start point | Model weights, tokenizer/transform metadata, config | Bắt đầu một run mới |
| Training-resume | Model, optimizer, scheduler, scaler, progress, RNG/data state | Tiếp tục run hiện tại |
| Distributed/sharded | Shards của model/optimizer và metadata về topology/layout | Khôi phục training phân tán quy mô lớn |

Một file weights có thể đủ để inference nhưng không đủ để tái lập training. Hãy đặt tên và ghi manifest để tránh nhầm hai mục đích.

## 2. Chọn ranh giới checkpoint

Checkpoint nên được tạo tại một điểm mà trạng thái training nhất quán và có thể tiếp tục:

- **Epoch boundary:** đơn giản, dễ khôi phục data order khi sampler deterministic theo epoch.
- **Optimizer-step boundary:** giảm lượng công việc phải làm lại khi epoch dài.
- **Gradient-accumulation boundary:** checkpoint sau khi optimizer step hoàn tất thường đơn giản hơn.
- **Mid-accumulation:** cần lưu cả accumulated gradients, micro-step và scaler/optimizer semantics; thường phức tạp hơn và dễ khôi phục sai.

### 2.1. Vì sao ưu tiên optimizer-step boundary?

Trong gradient accumulation với K micro-batches:

\[
g=\frac{1}{K}\sum_{i=1}^{K}g_i.
\]

Optimizer chỉ cập nhật sau khi đủ K micro-batches. Nếu checkpoint giữa chu kỳ mà không lưu gradient buffers và số micro-batches đã tích lũy, sau resume sẽ mất một phần gradient hoặc chia loss sai. Vì vậy, baseline an toàn là chỉ checkpoint sau optimizer step, sau khi scaler và scheduler được cập nhật theo đúng quy ước.

Nếu cần checkpoint giữa accumulation, phải lưu gradients cho mọi parameter, micro-step count, gradient scaling state và dữ liệu đã tiêu thụ; đồng thời kiểm tra việc khôi phục bằng interrupted-vs-continuous experiment.

### 2.2. Xác định tiến độ trong checkpoint

Nên lưu rõ:

- **next_epoch:** epoch sẽ chạy tiếp theo.
- **global_step:** số optimizer updates đã hoàn thành.
- **batch_in_epoch:** batch kế tiếp nếu hỗ trợ resume giữa epoch.
- **sampler_epoch:** epoch seed dùng để tạo distributed sample order.
- **micro_step:** số micro-batches trong accumulation hiện tại; bằng 0 nếu chỉ lưu tại optimizer boundary.

Tên trường phải thể hiện trạng thái là bước đã hoàn tất hay bước tiếp theo. Không dùng một biến step mơ hồ cho cả hai.

## 3. Trạng thái cần lưu

| Thành phần | Nội dung | Lý do |
|---|---|---|
| Model | state_dict() | Khôi phục tham số và buffers |
| Optimizer | optimizer.state_dict() | Khôi phục momentum, moments, step counters |
| Scheduler | scheduler.state_dict() | Tiếp tục lịch learning rate |
| AMP scaler | scaler.state_dict() | Tiếp tục dynamic loss scaling |
| Progress | epoch, global_step, batch cursor | Tiếp tục đúng vị trí |
| RNG | Python, NumPy, Torch CPU/CUDA | Giảm sai khác do random sampling |
| Sampler | epoch, seed, cursor hoặc sampler state | Tái tạo data order |
| Data/config | dataset fingerprint, transforms, batch size, accumulation | Phát hiện cấu hình không tương thích |
| Distributed | world size, backend, sharding metadata | Hiểu topology khi restore |
| Provenance | code revision, checkpoint version, timestamp | Truy vết thí nghiệm |

Không phải mọi trường đều cần cho mọi use case. Tuy nhiên, nếu thiếu một trạng thái có ảnh hưởng đến update sequence, phải ghi rõ resume không exact.

## 4. RNG state và tính tái lập

Training có nhiều nguồn ngẫu nhiên:

- Python random.
- NumPy random generator.
- PyTorch CPU generator.
- CUDA generator trên từng device.
- DataLoader worker seeds.
- Random augmentation, masking, sampling và dropout.

Trong distributed training, mỗi rank thường có RNG stream riêng. Không nên lưu một RNG state duy nhất rồi áp dụng giống nhau cho tất cả ranks; điều đó có thể làm các rank sinh cùng random sequence và thay đổi training behavior.

Các torch.Generator được tạo riêng cho DataLoader, sampler hoặc augmentation không tự động nằm trong global Torch RNG state. Nếu dùng chúng, lưu get_state() và khôi phục bằng set_state() như phần code bên dưới. Generator của mỗi rank cần được ghi cùng rank-specific RNG record.

### 4.1. Lưu RNG theo rank

Với DDP, mỗi rank chụp local RNG state. Có thể gather các state về rank 0 rồi đưa vào checkpoint chung, hoặc ghi sidecar file riêng cho từng rank. Ví dụ dưới đây dùng object collective cho dễ hiểu; ở quy mô lớn, serialization object có thể tốn thời gian và bộ nhớ.

~~~python
import random
import numpy as np
import torch
import torch.distributed as dist


def capture_rng_state(device, generators=None):
    state = {
        "python": random.getstate(),
        "numpy": np.random.get_state(),
        "torch_cpu": torch.get_rng_state(),
    }
    if device.type == "cuda":
        state["torch_cuda"] = torch.cuda.get_rng_state(device)
    if generators is not None:
        state["generators"] = {
            name: generator.get_state()
            for name, generator in generators.items()
        }
    return state


def restore_rng_state(state, device, generators=None):
    random.setstate(state["python"])
    np.random.set_state(state["numpy"])
    torch.set_rng_state(state["torch_cpu"])
    if device.type == "cuda" and "torch_cuda" in state:
        torch.cuda.set_rng_state(state["torch_cuda"], device=device)
    if generators is not None:
        saved_generators = state.get("generators", {})
        for name, generator in generators.items():
            if name not in saved_generators:
                raise ValueError("checkpoint thiếu generator state: " + name)
            generator.set_state(saved_generators[name])


def gather_rng_states(local_state):
    if dist.is_available() and dist.is_initialized():
        states = [None for _ in range(dist.get_world_size())]
        dist.all_gather_object(states, local_state)
        return states
    return [local_state]
~~~

Với NCCL, object collectives dùng tensor nội bộ trên current CUDA device. Hãy gọi torch.cuda.set_device(local_rank) trước khi khởi tạo model và distributed process group. Với nhiều GPU trên mỗi process, cần lưu/khôi phục RNG state cho mọi device mà process sử dụng.

### 4.2. DataLoader workers và augmentation randomness

Khôi phục RNG của process chính chưa chắc tái tạo chính xác trạng thái của DataLoader workers. Workers có thể đã prefetch batches và tiêu thụ random numbers cho augmentation trước thời điểm checkpoint. Muốn resume chính xác giữa epoch cần sampler có cursor/state rõ ràng, worker seeding xác định theo sample/epoch hoặc cơ chế stateful worker phù hợp. Resume ở epoch boundary thường đơn giản hơn.

## 5. DistributedSampler và data progress

Với DDP, mỗi rank thường dùng DistributedSampler để nhận một phần dữ liệu. Nếu shuffle, gọi:

~~~python
sampler.set_epoch(epoch)
~~~

để các epoch có thứ tự shuffle khác nhau nhưng có thể tái tạo khi seed, epoch và dataset không đổi.

### 5.1. Resume ở epoch boundary

Lưu next_epoch sau khi epoch hiện tại hoàn tất. Khi khôi phục, gọi sampler.set_epoch(next_epoch) trước khi tạo iterator. Đây là cách đơn giản nhất để tái tạo sample order ở mức epoch, với điều kiện dataset, sampler, world size và seed không đổi.

### 5.2. Resume giữa epoch

Để tiếp tục từ batch b, cần biết:

- Sampler order chính xác cho epoch.
- Batch size, drop_last, world size và rank partition.
- Số batches đã hoàn tất, không phải số batches đã prefetch.
- Trạng thái augmentation/random transforms nếu chúng dùng worker RNG.

Một cách đơn giản là tái tạo iterator từ đầu và bỏ qua các batches đã xử lý. Cách này tốn thời gian và không đảm bảo augmentation random giống hệt khi DataLoader workers prefetch. Với yêu cầu exact resume, nên dùng stateful sampler/loader được thiết kế có cursor và randomness xác định theo sample.

## 6. Checkpoint an toàn trong DDP

DDP giữ một bản sao model trên mỗi rank; gradient được đồng bộ trong backward. Với replicated model/optimizer state, thường chỉ rank 0 ghi checkpoint chung để tránh nhiều process ghi đè cùng file.

Quy trình:

1. Tất cả ranks kết thúc cùng optimizer step.
2. Mỗi rank chụp RNG state cục bộ.
3. Gather rank-specific state hoặc ghi sidecar.
4. Đồng bộ trước khi rank 0 bắt đầu commit.
5. Rank 0 ghi temporary file.
6. Atomic replace temporary file thành checkpoint chính.
7. Đồng bộ sau khi commit để các ranks tiếp tục.

Nếu một rank đã chết trước collective, các ranks còn lại có thể treo cho đến khi process group timeout. Checkpoint không thay thế cơ chế launcher/elastic restart; toàn bộ process group thường cần được khởi động lại.

### 6.1. Atomic write

Không ghi trực tiếp lên checkpoint cuối cùng. Nếu job bị kill giữa torch.save, file đích có thể dở dang. Ghi sang file tạm trên cùng filesystem rồi dùng os.replace để commit:

\[
\text{checkpoint.tmp}\rightarrow\text{checkpoint.pt}.
\]

Atomic rename thường bảo đảm người đọc thấy file cũ hoặc file mới, không thấy file nửa chừng, nếu filesystem hỗ trợ semantics đó. Object storage hoặc network filesystems có thể có semantics khác; cần dùng versioned objects/manifest/commit marker phù hợp.

## 7. PyTorch: lưu checkpoint DDP có RNG theo rank

Ví dụ này giả định checkpoint được gọi tại optimizer-step boundary và tất cả ranks tham gia hàm. Model DDP được unwrap để lưu state dict không có tiền tố module. Optimizer state của DDP replicated nên rank 0 lưu một bản. Với model không bọc DDP, hàm vẫn dùng được.

~~~python
import os
import torch
import torch.distributed as dist


def unwrap_model(model):
    return model.module if hasattr(model, "module") else model


def save_ddp_checkpoint(
    path,
    model,
    optimizer,
    scheduler,
    scaler,
    next_epoch,
    global_step,
    sampler_epoch,
    device,
    run_config,
    generators=None,
):
    distributed = dist.is_available() and dist.is_initialized()
    rank = dist.get_rank() if distributed else 0
    world_size = dist.get_world_size() if distributed else 1

    local_rng = capture_rng_state(device, generators)
    rng_by_rank = gather_rng_states(local_rng)

    if distributed:
        dist.barrier()

    if rank == 0:
        state = {
            "format_version": 1,
            "model": unwrap_model(model).state_dict(),
            "optimizer": optimizer.state_dict(),
            "scheduler": (
                scheduler.state_dict() if scheduler is not None else None
            ),
            "scaler": scaler.state_dict() if scaler is not None else None,
            "next_epoch": int(next_epoch),
            "global_step": int(global_step),
            "sampler_epoch": int(sampler_epoch),
            "world_size": int(world_size),
            "rng_by_rank": rng_by_rank,
            "run_config": run_config,
        }

        path = os.fspath(path)
        temp_path = path + ".tmp"
        torch.save(state, temp_path)
        os.replace(temp_path, path)

    if distributed:
        dist.barrier()
~~~

Đường dẫn path phải trỏ tới filesystem mà rank 0 có quyền ghi. Nếu ranks chạy trên nhiều nodes, các ranks cần truy cập được checkpoint sau khi job restart; local disk của node có thể mất khi node bị thu hồi. Có thể dùng shared filesystem hoặc object storage với commit protocol phù hợp.

Object collective trong ví dụ dễ đọc nhưng không tối ưu cho checkpoint lớn. Với hàng nghìn ranks, ưu tiên rank-local sidecars hoặc distributed checkpoint API thay vì gather các Python objects lớn về rank 0.

## 8. PyTorch: khôi phục checkpoint DDP

Tạo model, DDP wrapper, optimizer, scheduler và scaler theo đúng cấu hình trước khi load. Khôi phục optimizer state sau khi scheduler đã được khởi tạo. Sau khi load RNG, hãy restore trước khi tạo DataLoader iterator tiếp theo.

~~~python
import torch
import torch.distributed as dist


def load_ddp_checkpoint(
    path,
    model,
    optimizer,
    scheduler,
    scaler,
    device,
    strict_config=True,
    expected_config=None,
    generators=None,
):
    distributed = dist.is_available() and dist.is_initialized()
    rank = dist.get_rank() if distributed else 0

    # Chỉ load checkpoint đáng tin cậy do pipeline của bạn tạo.
    checkpoint = torch.load(
        path, map_location="cpu", weights_only=False
    )
    if checkpoint.get("format_version") != 1:
        raise ValueError("checkpoint format_version không được hỗ trợ")

    if strict_config and expected_config is not None:
        saved_config = checkpoint.get("run_config", {})
        if saved_config != expected_config:
            raise ValueError("run_config không khớp checkpoint")

    unwrap_model(model).load_state_dict(
        checkpoint["model"], strict=True
    )
    optimizer.load_state_dict(checkpoint["optimizer"])

    if scheduler is not None and checkpoint["scheduler"] is not None:
        scheduler.load_state_dict(checkpoint["scheduler"])
    if scaler is not None and checkpoint["scaler"] is not None:
        scaler.load_state_dict(checkpoint["scaler"])

    rng_states = checkpoint["rng_by_rank"]
    saved_world_size = checkpoint["world_size"]
    current_world_size = dist.get_world_size() if distributed else 1
    if current_world_size != saved_world_size:
        raise ValueError(
            "world size thay đổi; không thể exact-resume RNG theo rank"
        )
    if rank >= len(rng_states):
        raise ValueError("checkpoint thiếu RNG state cho rank hiện tại")
    restore_rng_state(rng_states[rank], device, generators)

    return {
        "next_epoch": checkpoint["next_epoch"],
        "global_step": checkpoint["global_step"],
        "sampler_epoch": checkpoint["sampler_epoch"],
        "saved_world_size": saved_world_size,
    }
~~~

weights_only=False cho phép nạp các đối tượng RNG Python/NumPy trong checkpoint kiểu này. Chỉ dùng với checkpoint đáng tin cậy vì pickle-based loading có thể thực thi code. Nếu cần load checkpoint không tin cậy, thiết kế serialization an toàn chỉ chứa tensor và primitive types hoặc dùng cơ chế an toàn phù hợp.

Ví dụ trên yêu cầu world size không đổi để ánh xạ RNG state theo rank. Có thể cho phép world size mới, nhưng phải định nghĩa cách tạo RNG mới, repartition data và ghi rõ resume không còn exact.

## 9. FSDP và distributed/sharded checkpoint

DDP giữ model replica trên mỗi rank; FSDP phân mảnh parameters, gradients và optimizer states để giảm memory footprint. Vì vậy, checkpoint strategy cũng khác:

- **Full state dict:** gom state về một rank (hoặc CPU) trước khi ghi; thuận tiện cho export/portability nhưng có thể tốn memory và communication.
- **Sharded state dict:** mỗi rank lưu shard của mình; phù hợp checkpoint lớn và tránh tập trung toàn bộ state ở một process.
- **Distributed Checkpoint (DCP):** quản lý lưu/nạp state phân tán, hỗ trợ nhiều shards và có thể hỗ trợ load với topology khác tùy state format và planner.

Không nên lấy model.state_dict() theo cách của DDP rồi giả định FSDP có cùng semantics. Cần dùng FSDP state-dict configuration/API tương ứng phiên bản PyTorch hoặc torch.distributed.checkpoint để serialize model và optimizer state đúng cách.

### 9.1. Full checkpoint và sharded checkpoint

| Tiêu chí | Full state dict | Sharded/distributed |
|---|---|---|
| Dễ export/inference | Thường thuận tiện | Có thể cần consolidate/convert |
| Peak memory khi save | Có thể cao | Thấp hơn trên mỗi rank |
| I/O song song | Thường tập trung | Có thể tận dụng nhiều ranks |
| Portability | Dễ chuyển nếu format chuẩn | Phụ thuộc metadata/planner/layout |
| Failure handling | Một file có thể là bottleneck | Cần kiểm tra đầy đủ shards và manifest |

Với FSDP/DTensor hoặc mô hình lớn, checkpoint phải giữ metadata để ánh xạ logical tensors với shards. Nếu thiếu shard hoặc layout metadata, file còn lại có thể không đủ khôi phục.

## 10. Tiếp tục training loop

Ví dụ logic epoch-boundary:

~~~python
start_epoch = resume_state["next_epoch"]
global_step = resume_state["global_step"]

for epoch in range(start_epoch, num_epochs):
    if hasattr(train_sampler, "set_epoch"):
        train_sampler.set_epoch(epoch)

    model.train()
    for batch in train_loader:
        optimizer.zero_grad(set_to_none=True)
        # forward, loss, backward và optimizer/scaler step
        # Ví dụ giả định mỗi batch tạo một optimizer update hoàn tất.
        # Với gradient accumulation, chỉ tăng sau micro-batch cuối và optimizer step.
        global_step += 1

    if scheduler is not None:
        scheduler.step()

    save_ddp_checkpoint(
        checkpoint_path,
        model,
        optimizer,
        scheduler,
        scaler,
        next_epoch=epoch + 1,
        global_step=global_step,
        sampler_epoch=epoch + 1,
        device=device,
        run_config=run_config,
    )
~~~

Đoạn trên là skeleton; chèn training step thực tế của bạn và bảo đảm scheduler step theo đúng semantics (per-epoch hay per-update). Nếu scheduler step theo optimizer update, hãy gọi tại vị trí update tương ứng thay vì cuối epoch. Khi resume, next_epoch phải trỏ tới epoch chưa chạy.

Nếu cần save giữa epoch, lưu batch_in_epoch và dùng sampler có state/cursor. Khi load, restore RNG và sampler trước khi tạo iterator; bỏ qua các batches đã hoàn tất nếu sampler không hỗ trợ seek. Ghi rõ đây có thể chỉ là approximate resume nếu worker prefetch hoặc random transforms không được phục hồi.

## 11. Checkpoint khi có preemption hoặc lỗi

Trong cluster, job có thể nhận tín hiệu preemption hoặc thời gian chạy bị giới hạn. Một chiến lược thường dùng:

1. Đăng ký handler chỉ đặt cờ checkpoint_requested.
2. Training loop kiểm tra cờ tại optimizer-step boundary.
3. Tất cả ranks hoàn tất step và tham gia checkpoint collective.
4. Rank 0 commit file và ghi manifest/checkpoint metadata.
5. Job thoát có kiểm soát hoặc chờ launcher restart.

Không thực hiện torch.save tùy ý từ signal handler; handler có thể chạy giữa backward/collective và làm trạng thái không nhất quán. Tín hiệu nên yêu cầu checkpoint ở safe point.

Nếu một rank crash đột ngột, các rank khác có thể không đến được safe point. Khi đó launcher cần terminate/restart toàn bộ distributed job từ checkpoint cuối đã commit.

### 11.1. Checkpoint frequency

Checkpoint quá thường xuyên làm tăng I/O và giảm training throughput. Checkpoint quá thưa làm tăng lượng compute phải làm lại sau lỗi.

Nếu:

- C: thời gian ghi một checkpoint.
- I: khoảng thời gian giữa hai checkpoints.
- M: thời gian trung bình giữa các failures.

Thì chi phí checkpoint xấp xỉ tăng khi C/I lớn; lượng work bị mất trung bình do failure tăng khi I lớn. Chọn interval dựa trên checkpoint latency, failure/preemption rate và giá trị compute bị mất. Có thể tăng tần suất khi gần deadline hoặc khi model/dataset đắt đỏ.

## 12. Kiểm tra tính toàn vẹn checkpoint

Sau khi save:

- Kiểm tra file tồn tại và kích thước hợp lý.
- Ghi checksum/hash và manifest.
- Đảm bảo temp file không bị coi là checkpoint đã commit.
- Thử load checkpoint trong một process kiểm tra riêng.
- So sánh model/optimizer progress với metadata.
- Với sharded checkpoint, xác nhận tất cả shards và metadata tồn tại.

Một manifest tối thiểu:

| Trường | Ví dụ |
|---|---|
| format_version | 1 |
| checkpoint_id | run42-step12000 |
| global_step | 12000 |
| next_epoch | 4 |
| world_size | 8 |
| model/config hash | architecture và hyperparameters |
| dataset fingerprint | version/split manifest |
| code revision | commit identifier |
| file/shard list | relative paths và sizes |
| checksum | SHA-256 hoặc checksum tương đương |
| created_at | UTC timestamp |

Không ghi đè checkpoint cuối cùng trước khi checkpoint mới được xác nhận hoàn tất. Có thể giữ một số checkpoints gần nhất và một checkpoint tốt nhất theo validation metric, theo chính sách retention đã định.

## 13. Resume exact, deterministic và approximate

Các mức khôi phục:

| Mức | Điều kiện | Kỳ vọng |
|---|---|---|
| Weights-only restart | Chỉ nạp model weights | Tiếp tục từ tham số cũ nhưng optimizer/data/randomness khởi tạo lại |
| Training-state resume | Nạp model, optimizer, scheduler, scaler và progress | Tiếp tục hợp lý, nhưng có thể khác trajectory |
| Deterministic resume | Thêm RNG, sampler, data order và deterministic kernels | Có thể tái lập gần/từng bước trong cùng môi trường hỗ trợ |
| Elastic resume | Cho phép world size/topology thay đổi | Tiếp tục được nhưng sample order và optimization semantics có thể đổi |

Exact bitwise replay không phải lúc nào cũng khả thi. Kernel nondeterminism, collective reduction order, GPU model, driver, CUDA/PyTorch versions, world size và data workers có thể làm kết quả khác nhau.

### 13.1. Khi world size thay đổi

Nếu DDP world size đổi:

- Số samples mỗi global step có thể đổi.
- DistributedSampler tạo partition/order mới.
- Gradient averaging và effective batch size thay đổi.
- Learning-rate scaling hoặc accumulation có thể cần điều chỉnh.
- RNG rank mapping không còn tương ứng checkpoint cũ.

Do đó, elastic resume thường là tiếp tục training từ state đã lưu với topology mới, không phải replay đúng cùng chuỗi updates.

## 14. Kiểm thử recovery

Không nên chỉ xác nhận torch.load chạy thành công. Một protocol kiểm thử nên:

1. Chạy baseline liên tục N optimizer steps với seed cố định.
2. Chạy một nhánh khác M steps rồi lưu checkpoint.
3. Dừng process group hoàn toàn.
4. Khởi động process group mới với cùng topology/config.
5. Load checkpoint và chạy tiếp N-M steps.
6. So sánh global step, model tensors, optimizer state, scheduler, scaler, RNG progression và sample IDs.
7. Nếu yêu cầu deterministic, so sánh loss/weights theo tolerance hoặc bitwise tùy backend.
8. Lặp lại với failure injection trong lúc save để xác nhận file cũ vẫn dùng được.

Với mid-epoch resume, cần kiểm tra batch/sample IDs và augmentation outputs sau recovery, không chỉ model weights.

## 15. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ lưu model weights | Optimizer momentum/moments bị mất | Lưu optimizer state |
| Quên scheduler/scaler | LR hoặc AMP behavior thay đổi | Lưu và restore state dict |
| Mọi rank ghi cùng file | Race condition/corruption | Chỉ rank 0 ghi checkpoint chung |
| Chỉ lưu RNG rank 0 | Random streams của rank khác không khôi phục | Lưu RNG riêng từng rank |
| Ghi trực tiếp lên checkpoint cuối | File có thể dở dang khi bị kill | Temp file + atomic replace |
| Không lưu sampler epoch | Shuffle order thay đổi | Lưu next_epoch và gọi set_epoch |
| Nhầm batch đã prefetch với batch đã train | Bỏ hoặc lặp dữ liệu | Cursor dựa trên batches đã hoàn tất |
| Load checkpoint trên world size mới nhưng giả định exact | Sai RNG mapping và data partition | Báo elastic/approximate resume |
| FSDP dùng state dict sai mode | Thiếu shard hoặc memory spike | Dùng FSDP/DCP checkpoint API phù hợp |
| Checkpoint giữa gradient accumulation thiếu grads | Update tiếp theo sai | Save ở optimizer boundary hoặc lưu đủ gradient state |
| Không kiểm tra checksum/loadability | Phát hiện hỏng quá muộn | Verify sau commit |
| Signal handler ghi file trực tiếp | Snapshot không nhất quán | Chỉ đặt cờ, save tại safe point |

## 16. Bài tập tự kiểm tra

### Bài 1 — Thành phần checkpoint

Một run dùng AdamW, cosine learning-rate scheduler, AMP GradScaler và DDP 8 ranks.

1. Ngoài model weights, cần lưu những state nào?
2. Vì sao phải lưu RNG state theo rank?
3. Cần lưu thông tin nào để phát hiện checkpoint không tương thích config?

### Bài 2 — Optimizer state

Bạn chỉ lưu model weights sau 20.000 optimizer steps rồi khởi tạo AdamW mới.

1. Run mới có phải exact resume không?
2. Những optimizer buffers nào bị mất?
3. Khi nào weights-only restart vẫn có thể là lựa chọn hợp lý?

### Bài 3 — Checkpoint frequency

Checkpoint mất 90 giây để ghi. Bạn định lưu mỗi 30 phút.

1. Tỷ lệ thời gian dành cho checkpoint xấp xỉ bao nhiêu, bỏ qua overlap?
2. Nếu failure xảy ra đều theo thời gian, lượng training work mất trung bình do checkpoint interval xấp xỉ bao lâu?
3. Những yếu tố nào khác cần cân nhắc khi chọn interval?

### Bài 4 — DDP save protocol

Một node có 4 ranks và tất cả cùng gọi torch.save vào cùng path.

1. Vì sao cách này không an toàn?
2. Mỗi rank nên đóng góp thông tin nào?
3. Rank nào ghi file checkpoint chung và tại sao cần barrier?

### Bài 5 — Mid-epoch resume

DataLoader dùng 8 workers, prefetch_factor mặc định và random image augmentations.

1. Lưu batch index có đủ để tái lập chính xác không?
2. Vì sao worker RNG và prefetched batches làm phức tạp recovery?
3. Nêu một thiết kế giúp augmentation deterministic theo sample.

### Bài 6 — FSDP

Model không vừa GPU memory khi gom full state dict vào rank 0.

1. Nên cân nhắc full hay sharded checkpoint?
2. Cần lưu metadata nào để load shards?
3. Vì sao không thể giả định DDP save code dùng nguyên xi cho FSDP?

### Bài 7 — World size thay đổi

Checkpoint được tạo với 8 ranks nhưng recovery chỉ còn 4 ranks.

1. Điều gì thay đổi với data partition và global batch size?
2. Có thể ánh xạ RNG states cũ sang ranks mới như thế nào?
3. Vì sao phải gọi kết quả là elastic/approximate resume nếu không tái tạo topology?

### Bài 8 — Recovery test

Thiết kế một thí nghiệm chứng minh checkpoint có thể khôi phục run:

1. Định nghĩa continuous baseline và interrupted run.
2. Những tensors/states nào cần so sánh?
3. Cách kiểm tra failure trong lúc ghi file?
4. Tiêu chí nào chứng minh resume exact trong môi trường deterministic?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Lưu model, AdamW optimizer, scheduler, GradScaler, epoch/global step, sampler/data progress, rank-specific Python/NumPy/Torch CPU/CUDA RNG, world size, config/dataset fingerprint và code revision. RNG riêng giúp mỗi rank tiếp tục đúng random stream của nó. Config fingerprint giúp phát hiện thay đổi model, batch, accumulation, data hoặc optimizer.

**Bài 2.** Không phải exact resume vì AdamW mất first/second moments và step counters. Weights-only restart hợp lý khi bắt đầu fine-tuning run mới hoặc khi chủ đích reset optimizer.

**Bài 3.** \(90/1800=5\%\). Với failure xảy ra ngẫu nhiên đều trong interval 30 phút, work mất trung bình xấp xỉ 15 phút. Còn cần cân nhắc failure rate, checkpoint bandwidth, storage cost, job deadline và compute cost.

**Bài 4.** Các ranks có thể ghi đè lẫn nhau và làm hỏng file. Mỗi rank cung cấp RNG/data state riêng; rank 0 ghi checkpoint chung. Barrier bảo đảm các ranks đã tới safe point và đợi commit trước khi tiếp tục.

**Bài 5.** Batch index chưa đủ vì workers có thể đã prefetch và tiêu thụ RNG. Augmentation có thể seed từ hash(sample_id, epoch, transform_id) để cùng sample/epoch sinh cùng transform randomness.

**Bài 6.** Sharded checkpoint phù hợp khi full state vượt memory. Lưu logical tensor metadata, shard layout, rank/world-size và planner/format metadata. FSDP phân mảnh state nên semantics state_dict khác DDP replicated model.

**Bài 7.** Data partition và samples/rank thay đổi; global batch có thể đổi. Có thể khởi tạo RNG mới từ seed gốc cộng rank mới, nhưng không khôi phục chính xác stream cũ. Gọi là elastic/approximate resume.

**Bài 8.** Chạy N steps liên tục và một nhánh M steps + save + restart + N-M steps. So sánh model/optimizer/scheduler/scaler/RNG/sample IDs/loss. Kill trong lúc ghi temp file để xác nhận checkpoint committed trước đó vẫn load được. Exact resume yêu cầu cùng topology, deterministic kernels/data order và state progression khớp theo tolerance hoặc bitwise đã định.

</details>

## 17. Checklist trước khi dùng checkpoint để tiếp tục training

- [ ] Checkpoint format/version và model configuration được ghi rõ.
- [ ] Model, optimizer, scheduler và scaler states được lưu.
- [ ] Global step, next epoch và sampler progress không mơ hồ.
- [ ] RNG state được lưu theo rank và restore trước khi tạo iterator.
- [ ] DataLoader worker/prefetch limitations được hiểu và ghi nhận.
- [ ] DDP ranks tới cùng optimizer-step boundary trước khi save.
- [ ] Chỉ một writer commit checkpoint chung.
- [ ] Ghi temp file rồi atomic replace trên storage hỗ trợ semantics đó.
- [ ] Có checksum/manifest và thử load sau commit.
- [ ] FSDP/sharded state dùng checkpoint API phù hợp.
- [ ] World-size changes được coi là elastic resume, không tuyên bố exact replay.
- [ ] Có interrupted-vs-continuous recovery test.
- [ ] Checkpoint frequency cân bằng overhead và lượng compute có thể mất.
- [ ] Failure/preemption được xử lý tại safe point.

**Kết luận:** Checkpoint phân tán đáng tin cậy phải nắm được trạng thái của toàn bộ quá trình huấn luyện: model, optimizer, scheduler, scaler, progress, data order và RNG theo rank. DDP thường dùng một writer cho checkpoint replicated; FSDP và mô hình sharded cần cơ chế lưu/nạp phân tán tương ứng. Atomic commit, manifest, checksum và recovery tests giúp tránh checkpoint hỏng hoặc resume sai. Khi topology, world size hay DataLoader execution thay đổi, cần mô tả chính xác mức độ tái lập thay vì mặc định rằng mọi lần resume đều khôi phục cùng training trajectory.
